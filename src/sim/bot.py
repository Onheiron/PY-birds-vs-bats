"""A bot that plays BVB through the real input path, with tunable skill.

Every frame the bot looks at the game state and may press one key, exactly
like a player: LEFT/RIGHT move the cursor one lane, UP bounces the falling
birds under the cursor (or fires the power of the rising ones).

How it plays:

1. Survival first. For every bird that needs a press it estimates the frames
   left before the bird is lost (floor, poison) and the frames needed to get
   there (cursor travel plus the presses the bird needs: Dinosaur, frozen and
   poisoned birds need several). The bird with the least slack goes first.
2. Height second. With no emergency it bounces the reachable falling bird
   nearest to the cursor, as early as possible: a flock that stays high
   builds momentum, gears and score.
3. Powers when they count. Bouncing a bird and pressing UP again fires its
   power at once, so the question is when a power counts: a Blue or Red with an
   enemy above (a Red once its shooter neighbours rise too), a Yellow or White
   with falling neighbours. Powers under the cursor go before bounces that can
   wait; powers that need travel only when nothing needs bouncing. A rising
   White is a hub: one UP on it bounces every falling bird within two lanes,
   so the bot goes to it when it is closer than the falling bird.
4. Anticipation. Otherwise it waits under the bird that will start falling
   next, and tends to dormant Orange eggs and fading Rainbow birds.

Skill is a ``Skill`` profile: keys per second, reaction time, the chance of a
wasted press. The bot uses its own random generator, so it never disturbs the
game's seeded randomness.
"""

import random
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

from src.core import constants, state
from src.engine import bird_kinds, clock, cursors, enemy_stats, hazards, stats, winter
from src.engine.birds import get_affected_lanes, is_orange_egg_state
from src.engine.logic.helpers import get_obstacle_lanes
from src.engine.timing import frames_per_update
from src.entities.bird_types import BirdType, get_bird_type_by_color
from src.entities.sprites import OBSTACLE_SPRITE_T1, OBSTACLE_SPRITES
from src.sim import strategy


@dataclass(frozen=True)
class Skill:
    """How well the bot plays."""

    key_interval: int = 1  # frames between two key presses (1 = 60 keys/s)
    # Two hands: LEFT/RIGHT with one, UP with the other, each at key_interval, so an
    # UP right after a move costs no extra time. False: one stream of keys
    two_hands: bool = True
    # Cursor assist of the CONTROLS menu the bot plays with: 'none', 'bounce'
    # (entering a lane bounces its falling birds) or 'trigger' (entering a lane acts as UP)
    assist: str = 'none'
    reaction_frames: int = 0  # frames before it notices that a bird started falling
    miss_rate: float = 0.0  # chance that a press does nothing
    use_powers: bool = True
    anticipate: bool = True  # wait under the next bird to fall
    safety_frames: int = 6  # margin kept when judging whether a bird can wait
    # How far a bird must fall (0 = ceiling, 1 = floor) before an early bounce is
    # worth a press. Bouncing near the ceiling is wasted: the bird hits it again.
    bounce_from: float = 0.35
    # Birds only collide while rising: hold a bounce while an enemy sits above
    # the bird in its lane, unless the bird cannot wait any longer. Off by
    # default: tools/analyze.py factors found it costs ~1.8 levels (holding
    # bounces lets birds fall too far; hitting enemies is how they die anyway)
    dodge: bool = False
    dodge_margin: int = 60  # frames of slack below which a blocked bird is bounced anyway
    # Egg cards: 'smart' (rarity, then kind), 'adaptive' (what the flock needs now), 'builder'
    # (a player's build: see the build_* fields), 'learned', 'first', 'random'
    card_policy: str = 'smart'
    # 'builder' cards: lasting card types (those with levels) are taken only from build_rarity up,
    # the types in build_stats first (any other lasting type: only to open a free type slot, from
    # one rarity higher); a rare-or-better egg with nothing of the kind is rerolled; else a wanted
    # bird, else a timed card (boost, power-up, training), else a skip
    build_stats: tuple = ('sharp_beaks', 'piercing_talons', 'keen_eyes', 'heavy_blows', 'hollow_bones', 'lucky_feather')
    build_rarity: str = 'rare'
    # Boss pacts: 'smart' (the one with the fewest drawbacks), 'adaptive', 'refuse', 'random'
    pact_policy: str = 'smart'

    # Strategy (see src/sim/strategy.py)
    max_gear: int = 0  # swap to shed momentum above this gear (0 = never)
    brake_when_falling: int = 0  # ...or when this many birds fall at once (0 = never)
    formation: str = (
        'none'  # 'auto' (every synergy), 'red_battery', 'yellow_guard', 'white_center', 'yellow_sides' or 'none'
    )
    formation_every: int = 600  # frames between two formation swaps
    keep_birds: int = 9  # look after at most this many birds, let the others fall
    favorites: tuple = ()  # bird kinds to protect first and to hatch
    cull_others: bool = False  # let non-favourite birds fall to free lanes for eggs
    min_lives_to_cull: int = 3  # never let birds go on purpose with this many lives or fewer
    swap_slack: int = 45  # frames of slack a strategic swap needs before the next bird is due
    # Powers
    purple_charge: float = 2.0  # seconds a Purple charges before release (0 = fire at once)
    cookie_xp: int = 1500  # a Cookie's n-th crumb (75% of its XP) once it has n × this much XP
    # Hold a Red shot until its shooter neighbours rise (unless the enemy is close): no longer
    # needed since 2.7.1, when neighbours count whichever way they fly
    red_battery: bool = False
    power_travel: bool = True  # move the cursor just to fire a power (False: only powers under the cursor)
    collect_loot: bool = True  # let a falling bird pass through loot in its lane before bouncing it
    # Seconds it keeps track of a bird it cannot see any more (dark, fog), guessing
    # where it is from where it last saw it going; then it forgets it until it sees it again
    memory: float = 2.0
    # Sweep: UP on every falling bird under the cursor, at any height. With two hands it
    # costs the moving hand nothing (arrow + UP is one decision); with one hand it is
    # done only when there is time for it
    sweep: bool = False
    # Keys of a combo played without looking (the SPACE, arrows, SPACE of a swap): frames apart
    combo_interval: int = 4
    # Intents: a player decides an intent ("to lane 5 and bounce", "UP UP UP on the Rock") and
    # plays its keys as one gesture. With burst_move > 0 a new intent (a new target lane) costs
    # key_interval frames of thinking, while the keys of the same intent come every burst_move
    # frames (arrows: a held key) and burst_up frames (UPs: fast tapping). 0: every key costs
    # key_interval, the old model
    burst_move: int = 0
    burst_up: int = 0
    # UP presses per second the free UP hand adds out of habit, whatever is under the
    # cursor (they fire the power of a rising bird, or do nothing). Players do this a lot
    idle_up_rate: float = 0.0
    # Learned choices ('learned' card or pact policy, see tools/fit_bot.py): how much
    # the player likes each card / pact (id -> weight; 'refuse' for refusing a pact),
    # and how much a rarer card weighs on top of that
    card_prefs: tuple = ()
    rarity_pull: float = 0.5
    # 'learned' formation: (kind, lanes from the middle lane the player keeps it at)
    lane_prefs: tuple = ()


PROFILES = {
    # Frame-perfect, 60 keys per second: an upper bound on what the rules allow
    'perfect': Skill(memory=99.0),
    # Key rates are what a human keeps up for a whole game, not bursts.
    # A very good player: a new intent every 200 ms, 200 ms reactions, rare slips. It arranges the
    # flock for its synergies and swaps to brake above gear 7
    # Intents calibrated on real games (2026-12): UP after UP ~150 ms at the quickest, a held
    # arrow repeats every ~83 ms, a new direction ~200 ms, arrow + UP together
    'expert': Skill(
        key_interval=12,
        burst_move=5,
        burst_up=9,
        reaction_frames=12,
        miss_rate=0.02,
        safety_frames=12,
        formation='auto',
        max_gear=7,
        sweep=True,
        memory=3.0,
    ),
    # A decent player: a new intent every 270 ms, 300 ms reactions; formation and brake as the expert
    'average': Skill(
        key_interval=16,
        burst_move=7,
        burst_up=12,
        reaction_frames=18,
        miss_rate=0.05,
        safety_frames=16,
        formation='auto',
        max_gear=7,
        sweep=True,
        memory=1.5,
    ),
    # Someone learning: a new intent every 330 ms, 450 ms reactions, no powers, no anticipation
    'novice': Skill(
        key_interval=20,
        burst_move=9,
        burst_up=15,
        reaction_frames=27,
        miss_rate=0.1,
        use_powers=False,
        anticipate=False,
        safety_frames=20,
        memory=0.5,
    ),
}


# The 'me' profile shipped with the game (fitted from the author's games), used
# until tools/fit_bot.py writes yours to ~/.bvb/bot_profile.json
SHIPPED_PLAYER_PROFILE = 'player_profile.json'


def load_player_profile(path=None):
    """The 'me' profile: yours (tools/fit_bot.py), else the shipped one; None if neither reads."""
    import json
    from pathlib import Path

    from src.services.save_manager import SAVE_DIR_NAME

    paths = (
        [Path(path)]
        if path
        else [Path.home() / SAVE_DIR_NAME / 'bot_profile.json', Path(__file__).with_name(SHIPPED_PLAYER_PROFILE)]
    )
    fields = None
    for candidate in paths:
        try:
            fields = json.loads(candidate.read_text())['skill']
            break
        except (OSError, ValueError, KeyError):
            continue
    if fields is None:
        return None
    known = Skill.__dataclass_fields__
    fields = {k: v for k, v in fields.items() if k in known}
    for key in ('card_prefs', 'lane_prefs'):
        if key in fields:
            fields[key] = tuple((k, float(v)) for k, v in dict(fields[key]).items())
    for key in ('favorites',):
        if key in fields:
            fields[key] = tuple(fields[key])
    return Skill(**fields)


_me = load_player_profile()
if _me is not None:
    PROFILES['me'] = _me  # plays like you (tools/fit_bot.py)

# 'top': plays like the best of the online leaderboards (tools/fit_community.py, every week)
_top = load_player_profile(Path(__file__).with_name('top_profile.json'))
if _top is not None:
    PROFILES['top'] = _top


def profile(name, **changes):
    """A named skill profile, optionally with some fields changed."""
    return replace(PROFILES[name], **changes)


# Who a Cookie's crumb is worth most to: birds it makes evolve (grade S), strong birds it makes A1
_EVOLVING = {BirdType.YELLOW, BirdType.RED, BirdType.BLUE}
_STRONG = {
    BirdType.BLUE,
    BirdType.RED,
    BirdType.PURPLE,
    BirdType.ROCK,
    BirdType.BERSERK,
    BirdType.FROSTY,
    BirdType.POISON,
    BirdType.PATCHWORK,
    BirdType.TWISTER,
}
_GRADE_A1, _GRADE_S = 3450, 11231  # XP (progression.xp_base 500, grade_exp_factor 1.07)

# Powers the UP hand fires on the way, when the cursor passes a rising bird with its power
# unused (right after the sweep bounced it: UP-UP, one intent), never a move of their own
_FREE_POWERS = {BirdType.TWISTER, BirdType.STEALTH}
# Powers worth firing when an enemy is in the bird's lane, above it
_ATTACK_POWERS = {
    BirdType.RED,
    BirdType.BLUE,
    BirdType.PURPLE,
    BirdType.FROSTY,
    BirdType.POISON,
    BirdType.BERSERK,
    BirdType.ROCK,
}
# Powers that help falling neighbours (bounce or slow them)
_SUPPORT_POWERS = {BirdType.WHITE: 2, BirdType.YELLOW: 1}


class Bot:
    """Decides the key to press each frame."""

    def __init__(self, skill=None, seed=0):
        self.skill = skill or PROFILES['expert']
        self.rng = random.Random(seed)
        self.cooldown = 0
        self.up_cooldown = 0  # the UP hand, when playing with two hands
        self.target_lane = None  # the lane of the intent the key being decided belongs to
        self.intent_lane = None  # the intent under way
        self.next_intent = 0  # frame from which a new intent can start
        self.served_crumbs = []  # Cookie crumbs a bird was already swapped in for (the loot itself)
        self.chasing = None  # the bird the cursor is running for
        self.view = {}  # bird -> (y, vy) it sees or remembers this frame
        self.waiting_for_loot = set()  # falling birds it lets fall through loot first
        self.memory = {}  # bird -> where it last saw it
        self.lit = None  # darkness this frame: (lane, row) -> level (None: no darkness)
        self.fall_seen = {}  # bird -> frame it was first seen falling
        self.press_cost = {}  # bird -> frames of presses it needs
        self.frame = 0
        self.keys_pressed = 0
        self.plan = None  # (lane_a, lane_b, reason) of a swap in progress
        self.last_formation = -(10**9)
        self.abandon = set()  # birds let go on purpose
        self.counts = Counter()  # strategy actions: brakes, formation swaps, birds let go
        self.egg_pass = None  # (lane, UPs left): passing over a dormant Phoenix egg

    # ------------------------------------------------------------------ helpers

    def _bindings(self):
        bindings = state.settings.key_bindings
        return bindings.get('MOVE_LEFT', 'LEFT'), bindings.get('MOVE_RIGHT', 'RIGHT'), bindings.get('BOUNCE', 'UP')

    def _frames_per_cell(self, i):
        """Frames the bird needs to move one cell, from its current speed."""
        speed = state.birds.speeds[i]
        falling = state.birds.vy[i] == 1
        special = state.special
        if falling and get_bird_type_by_color(state.birds.colors[i]) == BirdType.ROCK:
            from src.engine.logic import rock

            stepped = rock.fall_speed(i)
            if stepped is not None:
                speed = max(stepped, 1)  # hanging there: it will soon fall slowly
        if falling:
            if i in special.scared_birds:
                speed += 1
            if i in special.dive_fall_boosts:
                speed += special.dive_fall_boosts[i].get('speed', 1)
            speed += 1  # winds and spells can push a fall: assume the worst
        speed = max(1, min(6, speed))
        move_interval = max(1, 6 - speed)
        return move_interval * frames_per_update(state.game.speed)

    def _presses_needed(self, i):
        special = state.special
        if i in special.frozen_birds:
            info = special.frozen_birds[i]
            return max(1, info.get('thaw_attempts_needed', 3) - info.get('thaw_attempts_done', 0))
        if get_bird_type_by_color(state.birds.colors[i]) == BirdType.DINOSAUR:
            return max(1, int(stats.bird(i, 'presses_to_bounce')) - special.dinosaur_up_presses.get(i, 0))
        if get_bird_type_by_color(state.birds.colors[i]) == BirdType.ROCK:
            from src.engine.logic import rock

            return rock.presses_needed(i)  # a step of its fall a press
        return 1

    @staticmethod
    def _covering(pos):
        """The lanes a cursor on ``pos`` would cover (wide cursor power-up, special cursors)."""
        if state.powerups.wide_cursor_active:
            half = state.powerups.wide_cursor_lanes // 2
            return range(pos - half, pos + half + 1)
        return cursors.lanes(pos) or (pos,)

    def _spot(self, lane, power=False):
        """Where the cursor should go to act on ``lane``: the nearest position covering it.
        ``power``: on the WIDE cursor only its middle lane fires a power."""
        if power and cursors.is_on('WIDE'):
            return lane
        cursor = state.player.lane
        spots = [p for p in range(constants.layout.num_lanes) if lane in self._covering(p)]
        return min(spots or [lane], key=lambda p: abs(p - cursor))

    def _travel_frames(self, lane, power=False):
        """Frames to bring the cursor over ``lane`` (wide and special cursors included)."""
        return abs(self._spot(lane, power) - state.player.lane) * self.skill.key_interval

    def _bleeding_presses_left(self, i):
        info = state.special.bleeding_birds.get(i)
        if info is None:
            return None
        return info.get('lives_needed', 3) - info.get('lives_lost', 0)

    def _harmful_press(self):
        """Would UP right now hurt a bird under the cursor?"""
        for lane in get_affected_lanes():
            for i, bird_lane in enumerate(state.birds.random_lanes):
                if bird_lane != lane or state.birds.lost[i]:
                    continue
                left = self._bleeding_presses_left(i)
                if left is not None and left <= 1:
                    return True  # this press would bleed it out
                bird_type = get_bird_type_by_color(state.birds.colors[i])
                rising = state.birds.vy[i] == -1
                if bird_type == BirdType.COOKIE and rising and not state.birds.power_used[i]:
                    # its crumb only once it is loaded with XP, and one at a time (the swaps hand them out)
                    if state.birds.per_bird_xp[i] < self._cookie_due(i) or self._crumb_waiting() is not None:
                        return True
        return False

    # ------------------------------------------------------------------ targets

    def _urgent_targets(self):
        """(slack frames, lane, bird) for every bird that needs a press."""
        targets = []
        self.press_cost = {}  # bird -> frames of presses it needs (see _team_slack)
        floor = constants.layout.height - 1
        special = state.special
        now = clock.now()
        frames_per_second = 60
        spans = self._enemy_spans() if self.skill.dodge else {}
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i] or i in self.abandon or i not in self.view:
                continue  # lost, let go, or out of sight and forgotten
            bird_type = get_bird_type_by_color(state.birds.colors[i])
            if is_orange_egg_state(i):
                egg = self._orange_egg_target(i)
                if egg is not None:
                    targets.append(egg)
                continue
            # A frozen bird always falls: a power that bounces it flips vy for one tick only
            falling = self._vy(i) == 1 or i in special.frozen_birds
            poisoned = i in special.poisoned_birds

            if not falling and not poisoned:
                self.fall_seen.pop(i, None)
                continue
            if self._y(i) >= 999:
                continue  # dormant Orange egg: handled when idle
            if bird_type == BirdType.CLOCKWORK and falling and special.clockwork_charge.get(i, 1) > 0:
                continue  # bounces by itself at the starting line
            if bird_type == BirdType.RAINBOW and special.rainbow_charge.get(i, 100) > 0:
                continue  # warps instead of dying
            if (i in special.scared_birds and bird_type != BirdType.PURPLE) or i in special.stunned_birds:
                continue  # cannot be bounced right now

            if falling:
                seen = self.fall_seen.setdefault(i, self.frame)
                if self.frame - seen < self.skill.reaction_frames:
                    continue
            if not falling and poisoned:
                # A rising poisoned bird only needs presses to be cured
                pass

            presses = self._presses_needed(i)
            if poisoned:
                info = special.poisoned_birds[i]
                presses = max(presses, info.get('cure_attempts_needed', 3) - info.get('cure_attempts_done', 0))

            deadline = float('inf')
            below, above = (None, False)
            if falling:
                # (the snow of the Christmas challenge raises the floor of a lane)
                lane_floor = min(floor, winter.floor_row(state.birds.random_lanes[i]))
                deadline = (lane_floor - self._y(i)) * self._frames_per_cell(i)
                if self.skill.dodge:
                    below, above = self._hazards(i, spans)
                    if below is not None:
                        deadline = min(deadline, below * self._frames_per_cell(i))
            if poisoned:
                deadline = min(deadline, (special.poisoned_birds[i].get('death_time', now) - now) * frames_per_second)

            left = self._bleeding_presses_left(i)
            if left is not None:
                if left <= 1:
                    continue  # one more press kills it: let it ride
                if deadline > self.skill.safety_frames * 4:
                    continue  # bleeding: save presses for the last moment

            lane = state.birds.random_lanes[i]
            needed = self._travel_frames(lane) + presses * self.skill.key_interval
            # Worth bouncing early once it has fallen far enough or is about to pass an
            # enemy; not while an enemy above would stop it, unless time runs out
            ready = not falling or poisoned or self._y(i) >= self._bounce_line() or below is not None
            # Loot further down its lane: let it fall through the loot first, while there is time
            if falling and ready and self._loot_below(i) and deadline - needed > self.skill.safety_frames * 3:
                ready = False
                self.waiting_for_loot.add(i)
            else:
                self.waiting_for_loot.discard(i)
            if ready and above:
                ready = deadline - needed < self.skill.dodge_margin
            self.press_cost[i] = presses * self.skill.key_interval
            targets.append((deadline - needed, lane, i, ready))
        return targets

    def _orange_egg_target(self, i):
        """A dormant Orange egg as a target: it must be woken (UPs in its lane, each one wakes it
        with the Phoenix chance) before its egg expires and the bird with it."""
        from src.engine import synergies

        lane = state.birds.random_lanes[i]
        x = constants.layout.lane_positions[lane]
        egg = next(
            (loot for loot in state.items.loot_items if loot.get('type') == 'orange_egg' and loot.get('x_pos') == x),
            None,
        )
        if egg is None:
            return None
        lasts = getattr(constants.loot, 'loot_despawn_time', 30)
        deadline = (egg.get('spawn_ts', clock.now()) + lasts - clock.now()) * 60
        # Enough UPs to wake it nine times in ten
        chance = max(0.01, synergies.phoenix_wake_chance(i))
        presses = 1
        while (1 - chance) ** presses > 0.1:
            presses += 1
        needed = self._travel_frames(lane) + presses * self.skill.key_interval
        self.press_cost[i] = presses * self.skill.key_interval
        slack = deadline - needed
        # Woken on the way when there is time; a trip of its own once time runs short
        return (slack, lane, i, slack < self.skill.safety_frames * 6)

    def _enemy_spans(self):
        """lane -> [(top, bottom)] of the enemies a rising bird would hit there."""
        spans = {}
        positions = constants.layout.lane_positions
        num_lanes = constants.layout.num_lanes
        for bat in state.enemies.bats:
            for lane in range(num_lanes):
                if not (bat['x_pos'] + 8 < positions[lane] - 2 or bat['x_pos'] > positions[lane] + 2):
                    spans.setdefault(lane, []).append((bat['y_pos'], bat['y_pos'] + 1))
        for obs in state.enemies.obstacles:
            height = len(OBSTACLE_SPRITES.get(obs.get('tier', 1), OBSTACLE_SPRITE_T1))
            for lane in get_obstacle_lanes(obs):
                spans.setdefault(lane, []).append((obs['y_pos'] - 1, obs['y_pos'] + height))
        return spans

    def _hazards(self, i, spans):
        """(cells until the falling bird passes an enemy below it, enemy above it?)

        Birds only collide while rising. A bird that falls past an enemy and is
        bounced under it flies straight into it, so the bounce must come first.
        """
        if bird_kinds.is_intangible(i):
            return None, False
        y = state.birds.y[i]
        bottom_of_bird = y + bird_kinds.height(i)
        below = None
        above = False
        for top, bottom in spans.get(state.birds.random_lanes[i], ()):
            if top > bottom_of_bird:
                gap = top - bottom_of_bird
                below = gap if below is None else min(below, gap)
            elif bottom < y:
                above = True
        return below, above

    def _bounce_line(self):
        """The row a falling bird is worth bouncing from (BOUNCY too: waiting for the start
        line piles the birds up at the bottom, measured worse than the launches it gives)."""
        floor = constants.layout.height - 1
        return 1 + self.skill.bounce_from * (floor - 1)

    def _power_useful(self, i, enemy_lanes):
        """Would firing rising bird ``i``'s power count right now?"""
        if state.birds.lost[i] or self._vy(i) != -1:
            return False
        # A1 grades and above (or cards) give more than one use per ascent
        if state.birds.power_uses[i] >= int(stats.bird(i, 'power_uses')):
            return False
        lane = state.birds.random_lanes[i]
        if lane in state.spells.silenced_lanes or i in state.special.poisoned_birds:
            return False
        bird_type = get_bird_type_by_color(state.birds.colors[i])
        if bird_type == BirdType.COOKIE:  # a crumb once it is loaded with XP (the 5th one ends it: fine)
            return state.birds.per_bird_xp[i] >= self._cookie_due(i) and self._crumb_waiting() is None
        if bird_type == BirdType.ROCK:  # gathers inertia (up to 3) before it rams an enemy above
            from src.engine.logic import rock

            return rock.inertia(i) < int(getattr(constants.rock, 'inertia_max', 3)) and lane in enemy_lanes.get(i, ())
        if bird_type in _FREE_POWERS:  # fired by the UP hand on the way (_free_power_here), never decided
            return False
        if bird_type in _ATTACK_POWERS:
            # Blue sprints and Red shoots only into an enemy; a Red waits for its battery
            useful = lane in enemy_lanes.get(i, ())
            if useful and bird_type == BirdType.RED and self.skill.red_battery:
                useful = self._red_ready(i, lane)
            return useful
        if bird_type in _SUPPORT_POWERS:
            return self._falling_neighbour(lane, _SUPPORT_POWERS[bird_type])
        if bird_type == BirdType.CLOCKWORK:
            return state.special.clockwork_charge.get(i, 3) < getattr(constants.clockwork, 'max_charge', 3)
        return False

    def _power_target(self, lanes=None):
        """Lane of a rising bird whose power is worth firing now (only in ``lanes`` if given), or None."""
        if not self.skill.use_powers:
            return None
        best = None
        enemy_lanes = self._enemy_lanes()
        for i in range(constants.layout.num_balls):
            lane = state.birds.random_lanes[i]
            if lanes is not None and (lane not in lanes or not cursors.fires_power(lane)):
                continue
            if self._power_useful(i, enemy_lanes):
                cost = self._travel_frames(lane, power=True)
                if lane in self._priority_lanes():
                    cost -= 60  # a healer or a necromancer above: shoot it first
                if best is None or cost < best[0]:
                    best = (cost, lane)
        return best[1] if best else None

    def _hub_lane(self, lane):
        """A rising White whose power would bounce the bird in ``lane`` from closer by, or ``lane``.

        One UP on the White bounces every falling bird within two lanes, so the
        cursor need not travel to each of them.
        """
        if not self.skill.use_powers:
            return lane
        best, best_cost = lane, self._travel_frames(lane)
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i] or state.birds.vy[i] != -1:
                continue
            if get_bird_type_by_color(state.birds.colors[i]) != BirdType.WHITE:
                continue
            white_lane = state.birds.random_lanes[i]
            if abs(white_lane - lane) > 2 or white_lane == lane:
                continue
            if state.birds.power_uses[i] >= int(stats.bird(i, 'power_uses')):
                continue
            if white_lane in state.spells.silenced_lanes or i in state.special.poisoned_birds:
                continue
            cost = self._travel_frames(white_lane, power=True)
            if cost < best_cost:
                best, best_cost = white_lane, cost
        if best != lane:
            self.counts['white hub'] += 1
        return best

    def _to_hub(self, lane):
        """Key to bounce the bird in ``lane``: from it, or from a White's power nearby."""
        hub = self._hub_lane(lane)
        return self._key_towards(hub, True, power=hub != lane)

    def _red_ready(self, i, lane):
        """Fire a Red now? Yes if its shooter neighbours are rising, there are none, or the enemy is near."""
        shooters = (BirdType.RED, BirdType.PURPLE, BirdType.PATCHWORK)
        neighbours = [
            j
            for j in range(constants.layout.num_balls)
            if not state.birds.lost[j]
            and abs(state.birds.random_lanes[j] - lane) == 1
            and get_bird_type_by_color(state.birds.colors[j]) in shooters
        ]
        if not neighbours or any(state.birds.vy[j] == -1 for j in neighbours):
            return True
        x = constants.layout.lane_positions[lane]
        near = [
            e for e in state.enemies.bats if abs(e['x_pos'] + 4 - x) <= 3 and 0 <= state.birds.y[i] - e['y_pos'] <= 6
        ]
        return bool(near)

    def _purple_charge_key(self, slack):
        """Keep a charging Purple charging (UP on its lane within 0.6 s) until it reaches purple_charge seconds."""
        if self.skill.purple_charge <= 0:
            return None
        now = clock.now()
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i] or state.special.purple_state[i] != 2:
                continue
            charged = now - state.special.purple_charge_started_frame[i]
            if charged >= self.skill.purple_charge:
                return None  # let it go: no more UP, it fires on release
            if now - state.special.purple_hold_time[i] < 0.35 or slack < self.skill.safety_frames * 3:
                return None
            lane = state.birds.random_lanes[i]
            if lane in get_affected_lanes():
                return self._bindings()[2]
            return self._key_towards(lane, False)
        return None

    def _enemy_lanes(self):
        """For each bird, the lanes where an enemy sits above it."""
        lanes_by_bird = {}
        positions = constants.layout.lane_positions
        enemies = [(e['x_pos'] + 4, e['y_pos']) for e in state.enemies.bats]
        enemies += [(e['x_pos'], e['y_pos']) for e in state.enemies.mini_bats]
        enemies += [(positions[o['lane']], o['y_pos']) for o in state.enemies.obstacles if 'lane' in o]
        if state.enemies.boss is not None:
            boss = state.enemies.boss
            enemies.append((boss.get('x_pos', 0) + 8, boss.get('y_pos', 0)))
        # Only the enemies it can see
        enemies = [
            (ex, ey)
            for ex, ey in enemies
            if self._sees(min(range(len(positions)), key=lambda lane: abs(positions[lane] - ex)), ey)
        ]
        for i in range(constants.layout.num_balls):
            if i not in self.view:
                continue
            lane = state.birds.random_lanes[i]
            x = positions[lane]
            if any(abs(ex - x) <= 3 and ey < self._y(i) for ex, ey in enemies):
                lanes_by_bird[i] = (lane,)
        return lanes_by_bird

    def _priority_lanes(self):
        """Lanes under a healer or a necromancer it can see (they make the other bats worse)."""
        positions = constants.layout.lane_positions
        lanes = set()
        for bat in state.enemies.bats:
            if bat.get('kind') not in ('healer', 'necromancer'):
                continue
            for lane, x in enumerate(positions):
                under = bat['x_pos'] - 1 <= x <= bat['x_pos'] + enemy_stats.bat_width(bat) + 1
                if under and self._sees(lane, bat['y_pos']):
                    lanes.add(lane)
        return lanes

    def _falling_neighbour(self, lane, reach):
        for i, bird_lane in enumerate(state.birds.random_lanes):
            if state.birds.lost[i] or bird_lane == lane or abs(bird_lane - lane) > reach:
                continue
            if self._vy(i) == 1:
                return True
        return False

    def _idle_lane(self):
        """Where to wait: dormant eggs, fading Rainbows, then the next bird to fall."""
        special = state.special
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i]:
                continue
            bird_type = get_bird_type_by_color(state.birds.colors[i])
            if bird_type == BirdType.ORANGE and state.birds.y[i] >= 999:
                return state.birds.random_lanes[i], True  # press to try to hatch it again
            if bird_type == BirdType.RAINBOW and special.rainbow_charge.get(i, 100) < 60:
                return state.birds.random_lanes[i], True  # presses may recharge it
        if not self.skill.anticipate:
            return None, False
        # The rising bird closest to the ceiling is the next one to fall
        rising = [
            (self._y(i) * self._frames_per_cell(i), state.birds.random_lanes[i])
            for i in self.view
            if not state.birds.lost[i] and self._vy(i) == -1 and self._y(i) < 999
        ]
        if rising:
            return min(rising)[1], False
        return None, False

    # ------------------------------------------------------------------ decide

    def _key_towards(self, lane, press_when_there, power=False):
        """``power``: the UP is for a rising bird's power (WIDE: from the middle lane only)."""
        self.target_lane = lane  # the intent this key belongs to
        left, right, up = self._bindings()
        if lane in get_affected_lanes() and (not power or cursors.fires_power(lane)):
            if press_when_there and not self._harmful_press():
                return up
            return None
        return left if self._spot(lane, power) < state.player.lane else right

    def _choose(self, offer):
        """Index of the option the bot wants in a choice on screen."""
        options = offer['cards']
        if offer['kind'] == 'egg':
            # A free place in the flock: a bird fills it (and hatching gives a life back)
            from src.engine import cards

            birds = [i for i, c in enumerate(options) if c.get('kind') == 'bird']
            if birds and cards.free_slots() > 0:
                rank = {'common': 0, 'uncommon': 1, 'rare': 2, 'epic': 3, 'legendary': 4, 'mythical': 5}
                return max(birds, key=lambda i: rank.get(options[i].get('rarity'), 0))
        if offer['kind'] == 'merchant':
            return self._merchant_choice(options)
        policy = self.skill.pact_policy if offer['kind'] == 'pact' else self.skill.card_policy
        if policy == 'learned':
            return self._learned_choice(options)
        if policy == 'random':
            return self.rng.randrange(len(options))
        if policy == 'adaptive':
            return strategy.choose_card(offer, self.skill)
        if policy == 'builder' and offer['kind'] == 'egg':
            return self._builder_choice(offer)
        if offer['kind'] == 'pact':
            if policy == 'refuse':
                return len(options) - 1
            pacts = [i for i, c in enumerate(options) if c['kind'] == 'pact']
            return min(pacts, key=lambda i: (len(options[i]['drawbacks']), -len(options[i]['effects'])))
        if policy == 'first':
            return 0
        rank = {'common': 0, 'uncommon': 1, 'rare': 2, 'epic': 3, 'legendary': 4, 'mythical': 5}
        value = {'bird': 1.6, 'flock': 1.5, 'stat': 1.0, 'cursed': 0.9, 'training': 0.5, 'boost': 0.4, 'powerup': 0.3}

        def worth(i):
            card = options[i]
            if card['kind'] == 'bird' and not strategy.wants_bird(card['bird'], self.skill):
                return 0
            return (rank[card['rarity']] + 1) * value.get(card['kind'], 1)

        return max(range(len(options)), key=worth)

    def _builder_choice(self, offer):
        """A build player's choice: an index, or 'r' (reroll) / 's' (skip)."""
        from src.engine import cards, choices

        rank = {'common': 0, 'uncommon': 1, 'rare': 2, 'epic': 3, 'legendary': 4, 'mythical': 5}
        floor = rank[self.skill.build_rarity]
        options = offer['cards']
        levels = state.choice.levels
        wanted = list(self.skill.build_stats)

        def build_worth(i):
            card = options[i]
            if not cards.limited(card) or card['kind'] == 'refuse':
                return None
            r = rank.get(card.get('rarity'), 0)
            cid = card.get('id')
            if cid in levels:
                return (3, r) if r >= floor else None  # a type of the build: only a good version
            if cid in wanted and r >= floor:
                return (2, r - wanted.index(cid) * 0.01)  # open a wanted type
            if r >= floor + 1:
                return (1, r)  # another lasting type, only a strong version
            return None

        best = [(w, i) for i in range(len(options)) if (w := build_worth(i)) is not None]
        if best:
            return max(best)[1]
        if rank.get(offer.get('rarity'), 0) >= floor and choices.rerolls_left() > 0:
            return 'r'  # a good egg with nothing for the build: look again
        birds = [i for i, c in enumerate(options) if c['kind'] == 'bird' and strategy.wants_bird(c['bird'], self.skill)]
        if birds:
            return max(birds, key=lambda i: rank.get(options[i].get('rarity'), 0))
        timed = [i for i, c in enumerate(options) if c['kind'] in ('boost', 'powerup', 'training')]
        if timed:
            return max(timed, key=lambda i: rank.get(options[i].get('rarity'), 0))
        if choices.skips_left() > 0:
            return 's'
        return min(range(len(options)), key=lambda i: rank.get(options[i].get('rarity'), 0))

    def _merchant_choice(self, options):
        """A life when few are left, else the rarest egg the run can pay for, else leave."""
        from src.engine import meta

        gold = meta.run_gold()
        rank = {'common': 0, 'uncommon': 1, 'rare': 2, 'epic': 3, 'legendary': 4, 'mythical': 5}
        affordable = [i for i, c in enumerate(options) if c['kind'] == 'ware' and c['price'] <= gold]
        lives = [i for i in affordable if options[i].get('lives')]
        if lives and state.game.lives <= 2:
            return lives[0]
        eggs = [i for i in affordable if options[i].get('egg')]
        if eggs:
            return max(eggs, key=lambda i: rank.get(options[i]['rarity'], 0))
        return len(options) - 1  # leave

    def _learned_choice(self, options):
        """The option the player would take: their liking for it, a little more for rarer ones."""
        prefs = dict(self.skill.card_prefs)
        default = sum(prefs.values()) / len(prefs) if prefs else 0.5
        rank = {'common': 0, 'uncommon': 1, 'rare': 2, 'epic': 3, 'legendary': 4, 'mythical': 5}

        def worth(i):
            card = options[i]
            liking = prefs.get(card.get('id'), default)
            if card.get('kind') == 'bird' and not strategy.wants_bird(card['bird'], self.skill):
                liking = 0
            return liking * (1 + self.skill.rarity_pull * rank.get(card.get('rarity'), 0)) * self.rng.uniform(0.8, 1.2)

        return max(range(len(options)), key=worth)

    def _choice_key(self, offer):
        target = self._choose(offer)
        if target in ('r', 's'):
            return target
        if offer['index'] < target:
            return 'DOWN'
        if offer['index'] > target:
            return 'UP'
        return 'ENTER'

    # ------------------------------------------------------------------ strategy

    def _update_abandon(self):
        before = self.abandon
        self.abandon = strategy.abandoned(self.skill)
        # Zombies a necromancer raised cost no life when they fall, and they bite: let them go
        self.abandon |= {i for i, z in state.special.zombies.items() if z.get('raised')}
        self.counts['birds let go'] += len(self.abandon - before)

    def _cookie_due(self, i):
        """XP a Cookie must have before its next crumb: cookie_xp more for every crumb it dropped
        (a silo: the longer it lives, the more each crumb carries)."""
        return self.skill.cookie_xp * (state.special.cookie_crumbs_made.get(i, 0) + 1)

    def _egg_tap(self):
        """Passing over a dormant Phoenix egg: 2 to 4 UPs (3 on average) to try to wake it,
        tapped by the UP hand while the cursor goes on (one intent with the move)."""
        if not self.skill.use_powers or self._harmful_press():
            return False
        lanes = get_affected_lanes()
        lane = next(
            (
                state.birds.random_lanes[i]
                for i in range(constants.layout.num_balls)
                if not state.birds.lost[i] and is_orange_egg_state(i) and state.birds.random_lanes[i] in lanes
            ),
            None,
        )
        if lane is None:
            self.egg_pass = None
            return False
        if self.egg_pass is None or self.egg_pass[0] != lane:
            self.egg_pass = (lane, self.rng.choice((2, 3, 4)))
        if self.egg_pass[1] <= 0:
            return False
        self.egg_pass = (lane, self.egg_pass[1] - 1)
        return True

    def _free_power_here(self):
        """A rising bird with a free power (Twister, Stealth) under the cursor, its power unused."""
        if not self.skill.use_powers or self.plan is not None or self._harmful_press():
            return False
        for lane in get_affected_lanes():
            for i, bird_lane in enumerate(state.birds.random_lanes):
                if bird_lane != lane or state.birds.lost[i] or self._vy(i) != -1:
                    continue
                if get_bird_type_by_color(state.birds.colors[i]) not in _FREE_POWERS:
                    continue
                if state.birds.power_uses[i] < int(stats.bird(i, 'power_uses')):
                    return True
        return False

    def _crumb_waiting(self, unserved=False):
        """A Cookie's crumb still on the field (the lane of the first one), or None.
        ``unserved``: only a crumb no bird has been swapped in for yet."""
        on_field = state.items.loot_items
        self.served_crumbs = [c for c in self.served_crumbs if any(c is loot for loot in on_field)]  # gone: forget
        for loot in on_field:
            served = any(loot is c for c in self.served_crumbs)
            if loot.get('type') == 'cookie_crumb' and not (unserved and served):
                positions = constants.layout.lane_positions
                lane = min(range(len(positions)), key=lambda ln: abs(positions[ln] - loot['x_pos']))
                if unserved:
                    self.served_crumbs.append(loot)
                return lane
        return None

    def _branch_swap(self):
        """Tree boss: a branch over lanes with no bird that can hit it. Swap the nearest bird
        not needed under another branch into one of its lanes: (its lane, branch lane), or None."""
        boss = state.enemies.boss
        if boss is None or boss.get('boss_type') != 'tree':
            return None
        hitters = {
            state.birds.random_lanes[i]: i
            for i in strategy.alive()
            if state.birds.y[i] < 999 and get_bird_type_by_color(state.birds.colors[i]) != BirdType.ZOMBIE
        }
        branches = [set(b['lanes_covered']) for b in boss.get('branches', []) if not b.get('destroyed')]
        needed = set().union(*[b & set(hitters) for b in branches if len(b & set(hitters)) == 1] or [set()])
        for lanes in branches:
            if lanes & set(hitters):
                continue
            spare = [lane for lane in hitters if lane not in needed]
            if not spare:
                return None
            source, target = min(((a, b) for a in spare for b in lanes), key=lambda p: abs(p[0] - p[1]))
            return source, target
        return None

    def _crumb_swap(self):
        """Swap the bird that needs XP most (the lowest XP but a Cookie's) into a crumb's lane:
        it starts again from the starting line and rises through the crumb."""
        lane = self._crumb_waiting(unserved=True)  # one swap a crumb
        if lane is None:
            return None
        takers = [
            i
            for i in strategy.alive()
            if get_bird_type_by_color(state.birds.colors[i]) not in (BirdType.COOKIE, BirdType.GOLD, BirdType.ZOMBIE)
            and state.birds.home_lanes[i] != lane
        ]
        if not takers:
            return None
        crumb = next((loot for loot in state.items.loot_items if loot.get('type') == 'cookie_crumb'), None)
        gift = crumb.get('xp', 0) if crumb else 0

        def worth(i):
            """Evolution first, then a strong bird's A1 (a second power an ascent), then the poorest."""
            xp = state.birds.per_bird_xp[i]
            kind = get_bird_type_by_color(state.birds.colors[i])
            if kind in _EVOLVING and xp < _GRADE_S <= xp + gift:
                return (3, xp)
            if kind in _STRONG and xp < _GRADE_A1 <= xp + gift:
                return (2, xp)
            return (1, -xp)

        taker = max(takers, key=worth)
        return lane, state.birds.home_lanes[taker]

    def _plan_swap(self, slack):
        """Start a strategic swap (brake, a Cookie's crumb, formation) when there is time for it."""
        if self.plan is not None or slack < 120 or not strategy.can_swap():
            return
        pair = self._branch_swap()
        if pair:
            self.plan = (*pair, 'branch swaps')
            return
        pair = self._crumb_swap()
        if pair:
            self.plan = (*pair, 'crumb swaps')
            return
        falling = sum(1 for i in strategy.alive() if state.birds.vy[i] == 1)
        if strategy.wants_brake(self.skill, falling):
            pair = strategy.brake_swap(state.player.lane, self.skill.formation, dict(self.skill.lane_prefs))
            if pair:
                self.plan = (*pair, 'brakes')
                return
        tree = state.enemies.boss is not None and state.enemies.boss.get('boss_type') == 'tree'
        if tree:
            return  # no formation swaps under the tree: they could take a bird from under a branch
        if self.skill.formation != 'none' and self.frame - self.last_formation >= self.skill.formation_every:
            self.last_formation = self.frame
            pair = strategy.best_formation_swap(self.skill.formation, dict(self.skill.lane_prefs))
            if pair:
                self.plan = (*pair, 'formation swaps')

    def _plan_travel(self):
        """Frames the rest of the swap in progress needs."""
        a, b, _reason = self.plan
        cursor = state.player.lane
        steps = abs(b - cursor) if state.player.selected_lane is not None else abs(a - cursor) + abs(b - a)
        return (steps + 2) * self.skill.key_interval

    def _swap_key(self):
        """Next key of the swap in progress (select lane a, then swap with lane b)."""
        left, right, _up = self._bindings()
        swap = state.settings.key_bindings.get('SWAP', 'SPACE')
        a, b, reason = self.plan
        cursor = state.player.lane
        if a != b and self._swap_hurts(a, b):
            # A bird of the swap was hit meanwhile: the swap would put it back on the starting
            # line unable to bounce. Drop it (deselect the lane if it is already selected)
            if state.player.selected_lane is None:
                self.plan = None
                return None  # the next frame decides afresh
            self.plan = (a, a, 'cancelled swaps')
            return self._swap_key()
        if state.player.selected_lane is None:
            if cursor != a:
                return left if a < cursor else right
            return swap
        if cursor != b:
            return left if b < cursor else right
        self.plan = None
        if strategy.can_swap():
            self.counts[reason] += 1
        return swap

    def _swap_hurts(self, a, b):
        """Is a bird of lanes ``a`` or ``b`` stunned, scared or frozen (it cannot bounce)?"""
        special = state.special
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i] or state.birds.random_lanes[i] not in (a, b):
                continue
            if i in special.stunned_birds or i in special.frozen_birds or i in special.scared_birds:
                return True
        return False

    def _team_slack(self, targets):
        """Spare frames when the birds are served one after the other, the most urgent first.

        Each target's slack counts the trip from the cursor to that bird alone; serving one
        bird first moves the cursor and spends its presses, which the others pay for.
        """
        spare = float('inf')
        pos, spent = state.player.lane, 0
        ki = self.skill.key_interval
        for slack, lane, i, _ready in sorted(targets):
            presses = self.press_cost.get(i, ki)
            deadline = slack + self._travel_frames(lane) + presses
            spent += (self._travel_frames(lane) if spent == 0 else abs(lane - pos) * ki) + presses
            pos = lane
            spare = min(spare, deadline - spent)
        return spare

    def decide(self):
        """The key to press this frame, or None."""
        if state.choice.active is not None:
            return self._choice_key(state.choice.active)
        if self.frame % 30 == 0:
            self._update_abandon()
        targets = self._urgent_targets()
        slack_min = min((t[0] for t in targets), default=float('inf'))
        if self.plan is not None or slack_min > self.skill.swap_slack:
            self._plan_swap(slack_min)
        # A strategic swap goes on only while no bird will need the cursor before it ends
        if self.plan is not None and slack_min > self.skill.swap_slack + self._plan_travel():
            if state.player.selected_lane is None and not strategy.can_swap():
                self.plan = None
            else:
                return self._swap_key()
        charge = self._purple_charge_key(slack_min)
        if charge is not None:
            return charge
        if targets:
            # Triage: a bird that can no longer be reached is not the one to run for
            savable = [t for t in targets if t[0] >= 0]
            slack, lane, bird, _ready = min(savable or targets)
            # Stick to the bird it is running for unless another is clearly more urgent:
            # switching back and forth between two birds saves neither
            current = [t for t in savable if t[2] == self.chasing]
            if current and current[0][0] <= slack + self.skill.safety_frames:
                slack, lane, bird, _ready = current[0]
            self.chasing = bird
            # A bird under the cursor that has fallen far enough gets its UP now, unless
            # that UP is the last moment to set off for a savable bird elsewhere
            cursor_lanes = set(get_affected_lanes())
            here = [t for t in targets if t[1] in cursor_lanes and t[3]]
            if here and not self._harmful_press():
                margin = self.skill.key_interval + self.skill.safety_frames
                last_call = [t for t in savable if t[1] not in cursor_lanes and t[0] < margin]
                if not last_call:
                    return self._bindings()[2]
            if slack <= self.skill.safety_frames:
                return self._to_hub(lane)
            # The time to spare for anything else: the birds still to serve, one after the other
            budget = min(slack, self._team_slack(savable))
            # Sweep: a falling bird under the cursor gets its UP on the way. With two hands the
            # UP hand does it (press): the moving hand keeps going
            if (
                self.skill.sweep
                and not self.skill.two_hands
                and budget > self.skill.key_interval + self.skill.safety_frames
            ):
                cursor_lanes = set(get_affected_lanes())
                if any(t[1] in cursor_lanes for t in targets) and not self._harmful_press():
                    self.counts['sweep bounces'] += 1
                    return self._bindings()[2]
            # The second UP: a power under the cursor that counts now costs no travel
            if budget > self.skill.key_interval + self.skill.safety_frames:
                here = self._power_target(lanes=get_affected_lanes())
                if here is not None:
                    key = self._key_towards(here, True, power=True)
                    if key is not None:
                        return key

            # Bounce the closest bird that has fallen far enough (falling birds first)
            # A detour to a closer bird only while the most urgent one can still be reached after
            # it: to that bird, its UP, then on to the urgent lane, against the direct trip
            def detour(t):
                there = self._travel_frames(t[1]) + self.skill.key_interval
                on = abs(t[1] - lane) * self.skill.key_interval
                return there + on - self._travel_frames(lane)

            ready = [t for t in targets if t[3] and (t[2] == bird or detour(t) <= budget - self.skill.safety_frames)]
            if ready:
                _slack, lane, _bird, _ready = min(ready, key=lambda t: (self._travel_frames(t[1]), t[0]))
                return self._to_hub(lane)
            # Nothing to bounce yet: a power worth the trip if there is plenty of time,
            # else wait under the bird that will need the cursor first
            power_lane = self._power_target() if self.skill.power_travel else None
            if power_lane is not None and self._travel_frames(power_lane, True) * 2 + self.skill.safety_frames < budget:
                key = self._key_towards(power_lane, True, power=True)
                if key is not None:
                    return key
            return self._key_towards(lane, False)

        power_lane = self._power_target(lanes=None if self.skill.power_travel else get_affected_lanes())
        if power_lane is not None:
            key = self._key_towards(power_lane, True, power=True)
            if key is not None:
                return key

        lane, press = self._idle_lane()
        if lane is None:
            return None
        return self._key_towards(lane, press)

    # ------------------------------------------------------------------ what it sees

    def _perceive(self):
        """What the bot sees this frame: what the player would (dark, fog), plus memory."""
        self.lit = hazards.darkness_levels()  # (lane, row) -> darkness, None in lit worlds
        self.view = {}
        horizon = self.skill.memory * 60
        for i in range(constants.layout.num_balls):
            if state.birds.lost[i]:
                self.memory.pop(i, None)
                continue
            y, vy = state.birds.y[i], state.birds.vy[i]
            if y >= 999 or hazards.visible(state.birds.random_lanes[i], y, self.lit):
                self.view[i] = (y, vy)
                self.memory[i] = (y, vy, self.frame, self._frames_per_cell(i))
                continue
            seen = self.memory.get(i)
            if seen is None or self.frame - seen[2] > horizon:
                continue
            last_y, last_vy, frame, per_cell = seen
            guess = last_y + last_vy * (self.frame - frame) / max(1, per_cell)
            if last_vy == -1 and guess < 1:
                guess, last_vy = 2 - guess, 1  # it reached the ceiling and fell again
            self.view[i] = (min(constants.layout.height - 1, int(guess)), last_vy)

    def _sees(self, lane, y):
        return hazards.visible(lane, y, self.lit)

    def _y(self, i):
        return self.view[i][0]

    def _vy(self, i):
        return self.view[i][1] if i in self.view else 0

    def _sweep_up(self):
        """Is there a falling bird under the cursor to bounce? (any height: the cursor is there)"""
        if self.plan is not None or self._harmful_press():
            return False
        cursor_lanes = set(get_affected_lanes())
        return any(t[1] in cursor_lanes and t[2] not in self.waiting_for_loot for t in self._urgent_targets())

    def _loot_below(self, i):
        """Is there loot (an egg, a firefly...) below falling bird ``i`` in its lane, that it would collect?"""
        if not self.skill.collect_loot:
            return False
        x = constants.layout.lane_positions[state.birds.random_lanes[i]]
        y = self._y(i)
        reach = stats.bird(i, 'pickup_radius')
        for loot in state.items.loot_items:
            if loot['type'] == 'orange_egg':
                continue
            if abs(loot['x_pos'] - x) <= reach and y + 2 < loot['y_pos'] < constants.layout.height - 2:
                return True
        return False

    def press(self):
        """Keys pressed this frame, respecting the key rate of each hand.

        With two hands, the UP hand bounces whatever falls under the cursor while
        the other hand moves it (sweep: arrow + UP is one decision, not two).
        Swaps are a combo (SPACE, arrows, SPACE) played at ``combo_interval``.
        """
        self.frame += 1
        self.cooldown = max(0, self.cooldown - 1)
        self.up_cooldown = max(0, self.up_cooldown - 1)
        self._perceive()
        up = self._bindings()[2]
        two_hands = self.skill.two_hands and state.choice.active is None
        keys = []
        if two_hands and self.skill.sweep and self.up_cooldown == 0 and self._sweep_up():
            keys.append(up)
            self.up_cooldown = self.skill.key_interval
            self.counts['sweep bounces'] += 1
        elif two_hands and self.up_cooldown == 0 and self._egg_tap():
            keys.append(up)  # a few quick UPs passing over a dormant Phoenix: part of the move
            self.up_cooldown = self.skill.burst_up or self.skill.key_interval
            self.counts['egg taps'] += 1
        elif two_hands and self.up_cooldown == 0 and self._free_power_here():
            keys.append(up)  # the UP hand fires it on the way: the moving hand keeps going
            self.up_cooldown = self.skill.key_interval
            self.counts['free powers'] += 1
        elif (
            two_hands
            and self.up_cooldown == 0
            and self.plan is None
            and self.skill.idle_up_rate > 0
            and self.rng.random() < self.skill.idle_up_rate / 60
            and not self._harmful_press()
        ):
            keys.append(up)  # out of habit
            self.up_cooldown = self.skill.key_interval
            self.counts['habit UPs'] += 1
        if self.skill.burst_move > 0:
            return self._press_intents(keys, up, two_hands)
        if self.cooldown == 0 or (two_hands and self.up_cooldown == 0):
            plan = self.plan
            key = self.decide()
            if key is not None:
                if two_hands and key == up:
                    if self.up_cooldown == 0:
                        keys.append(up)
                        self.up_cooldown = self.skill.key_interval
                elif self.cooldown == 0:
                    keys.append(key)
                    combo = self.plan is not None or plan is not None
                    self.cooldown = self.skill.combo_interval if combo else self.skill.key_interval
                    if not two_hands:
                        self.up_cooldown = self.cooldown
                else:
                    self.plan = plan  # the moving hand is busy: the key waits
        return self._fumble(keys)

    def _fumble(self, keys):
        pressed = []
        for key in keys:
            self.keys_pressed += 1
            if self.rng.random() >= self.skill.miss_rate:
                pressed.append(key)  # else: fumbled the key, time spent, nothing happens
        return pressed

    def _press_intents(self, keys, up, two_hands):
        """Keys by intents: a new target lane costs key_interval frames of thinking; the keys
        of the intent under way (arrows to it, UPs on it) come at burst_move / burst_up."""
        if keys:  # the sweep UP this frame: part of the move under way (side + up)
            self.up_cooldown = self.skill.burst_up
        if self.cooldown and (not two_hands or self.up_cooldown):
            return self._fumble(keys)
        plan = self.plan
        self.target_lane = None
        key = self.decide()
        if key is None:
            return self._fumble(keys)
        target = self.target_lane if self.target_lane is not None else state.player.lane
        combo = self.plan is not None or plan is not None  # a swap's keys: played without looking
        if target != self.intent_lane and not combo:
            if self.frame < self.next_intent:
                self.plan = plan  # still thinking: the new intent waits
                return self._fumble(keys)
            self.intent_lane = target
            self.next_intent = self.frame + self.skill.key_interval
            self.counts['intents'] += 1
        if two_hands and key == up:
            if self.up_cooldown == 0:
                keys.append(up)
                self.up_cooldown = self.skill.burst_up
        elif self.cooldown == 0:
            keys.append(key)
            self.cooldown = self.skill.combo_interval if combo else self.skill.burst_move
            if not two_hands:
                self.up_cooldown = self.cooldown
        else:
            self.plan = plan
        return self._fumble(keys)
