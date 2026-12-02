"""Bird powers, triggered by bouncing a bird that is already rising."""

import random

from src.core import constants, state
from src.engine import clock, events, stats, synergies
from src.engine.birds import (
    allow_consume_power,
    check_pending_transforms,
    find_bird_in_lane,
    get_color_name,
    reset_bird_power,
    set_ball_vy,
)
from src.engine.logic.drops import drop_loot
from src.entities.bird_types import BirdType, get_bird_type_by_color
from src.entities.sprites import (
    GLITCH,
    GOLD,
    PATCHWORK,
    PURPLE,
    RED,
    YELLOW,
)

# Birds other birds' powers leave alone (no bounce, slow, relay or wind)
UNTOUCHED_BY_POWERS = (GOLD,)


def activate_bird_power(bird_idx):
    """Activate a bird's special power."""

    # POISONED BIRDS: power is blocked while poisoned (cure handled in main input handler)
    if bird_idx in state.special.poisoned_birds:
        return

    # Check if lane is silenced by spellcaster bat
    bird_lane = state.birds.random_lanes[bird_idx]
    if bird_lane in state.spells.silenced_lanes:
        # Power blocked by silence spell
        return

    # Check allowed uses
    allowed_uses = int(stats.bird(bird_idx, 'power_uses'))

    if not allow_consume_power(bird_idx, allowed_uses):
        return

    bird_color = state.birds.colors[bird_idx]

    # Notify achievements
    color_name = get_color_name(bird_color)
    events.emit('power_used', power=color_name, lane=bird_lane)

    bird_type = get_bird_type_by_color(bird_color)
    events.emit('power_fired', bird=bird_idx, kind=bird_type, use=state.birds.power_uses[bird_idx])
    power = POWERS.get(bird_type)
    if power:
        power(bird_idx, bird_lane)


def _power_yellow(bird_idx, bird_lane):
    """Yellow power: bounce adjacent yellows, slow others."""
    bounced = slowed = 0
    for adj_offset in [-1, 1]:
        adj_lane = bird_lane + adj_offset
        if not (0 <= adj_lane < constants.layout.num_lanes):
            continue

        adj_bird = find_bird_in_lane(adj_lane)
        if adj_bird < 0 or state.birds.lost[adj_bird]:
            continue
        if state.birds.colors[adj_bird] in UNTOUCHED_BY_POWERS:
            continue  # the Gold keeps to itself: other birds' powers do not reach it
        if state.birds.vy[adj_bird] != 1:  # Must be falling
            continue

        adj_color = state.birds.colors[adj_bird]
        if adj_color in (YELLOW, PATCHWORK):
            # Bounce adjacent yellow/patchwork
            if adj_color == GLITCH and random.random() < constants.glitch.bounce_ignore_chance:
                continue
            set_ball_vy(adj_bird, -1)
            reset_bird_power(adj_bird)
            bounced += 1
        else:
            # Slow non-yellow bird
            # Slowed until then (game time): a negative end time marks a slow
            state.special.speed_boosts[adj_bird] = -(clock.now() + _power_seconds('yellow_slow', bird_idx))
            slowed += 1
            # Yellow next to Clockwork: it also winds the Clockwork up
            if get_bird_type_by_color(adj_color) == BirdType.CLOCKWORK:
                _wind_clockwork(adj_bird, int(synergies.value('yellow_clockwork_charge', 1)))
    events.emit('power_effect', bird=bird_idx, kind='YELLOW', effect='bounced', count=bounced)
    events.emit('power_effect', bird=bird_idx, kind='YELLOW', effect='slowed', count=slowed)


def _wind_clockwork(bird_idx, amount):
    """Add ``amount`` to a Clockwork's charge (never above the maximum)."""
    cur = state.special.clockwork_charge.get(bird_idx, constants.clockwork.initial_charge)
    if cur is None:
        cur = constants.clockwork.initial_charge
    newc = min(constants.clockwork.max_charge, cur + amount)
    state.special.clockwork_charge[bird_idx] = newc
    if newc > 0:
        state.birds.speeds[bird_idx] = newc
    events.emit('power_effect', bird=bird_idx, kind='YELLOW', effect='clockwork wound', count=1)


def _power_red(bird_idx, bird_lane):
    """Red power: a shot up its lane, a share of the Red's own impact damage (so cards, crits,
    gear and speed count) that grows with every Red, Purple or Patchwork beside it, rising or
    falling: power_damage.red_shot_share + red_per_neighbour_share each, × power potency."""
    from src.engine.logic.damage import calculate_bird_damage

    damage_bonus = 0
    for adj_offset in [-1, 1]:
        adj_lane = bird_lane + adj_offset
        if not (0 <= adj_lane < constants.layout.num_lanes):
            continue
        for idx in range(constants.layout.num_balls):
            if state.birds.random_lanes[idx] == adj_lane and not state.birds.lost[idx]:
                if state.birds.colors[idx] in (RED, PURPLE, PATCHWORK):
                    damage_bonus += 1
                break
    share = _power_damage('red_shot_share', 0.3) + _power_damage('red_per_neighbour_share', 0.25) * damage_bonus

    events.emit('shot_fired', bird=bird_idx, kind='RED', bonus=damage_bonus)
    state.special.red_projectiles.append(
        {
            'x_pos': constants.layout.lane_positions[bird_lane],
            'y_pos': state.birds.y[bird_idx],
            'lane': bird_lane,
            'damage': _potent(bird_idx, max(1, round(calculate_bird_damage(bird_idx, 'bat') * share))),
            'powered': damage_bonus > 0,
            'owner': bird_idx,
            'speed': 1,
            'color': RED,
            'afflict': synergies.shot_afflictions(bird_idx),
        }
    )


def _power_purple(bird_idx, _bird_lane=None):
    """Purple power: begin charging."""
    if state.special.purple_state[bird_idx] == 0:
        state.special.purple_state[bird_idx] = 1
        state.special.purple_primed_frame[bird_idx] = state.game.frame_count
        state.special.purple_hold_counter[bird_idx] = 0


def _power_cookie(bird_idx, bird_lane):
    """Cookie power: drop a cookie crumb with XP."""
    crumb_xp = int(max(0, int(state.birds.per_bird_xp[bird_idx] * 0.75)))

    drop_loot(
        {
            'x_pos': constants.layout.lane_positions[bird_lane],
            'y_pos': state.birds.y[bird_idx],
            'type': 'cookie_crumb',
            'rarity': 'rare',
            'xp': crumb_xp,
            'spawn_ts': clock.now(),
        },
        'cookie',
    )

    # Track crumbs made
    state.special.cookie_crumbs_made[bird_idx] = state.special.cookie_crumbs_made.get(bird_idx, 0) + 1

    # After 5 crumbs, cookie bird dies
    if state.special.cookie_crumbs_made.get(bird_idx, 0) >= 5:
        if not state.birds.lost[bird_idx]:
            dead_color = state.birds.colors[bird_idx]
            state.birds.lost[bird_idx] = True
            state.birds.y[bird_idx] = constants.layout.height - 1
            state.birds.per_bird_xp[bird_idx] = 0
            state.game.lives -= 1
            events.emit('bird_lost', bird=bird_idx, color=dead_color, cause='cookie')
            # Check if a pending bird can now transform

            check_pending_transforms(dead_color)
            if state.game.lives <= 0:
                state.game.game_over = True


def _power_damage(key, default):
    """A power damage value from config.yml power_damage (in units of combat.hp_scale)."""
    return getattr(getattr(constants, 'power_damage', None), key, default)


def _power_seconds(key, bird_idx):
    """Game seconds a timed power lasts (config.yml power_time), × the bird's power duration."""
    seconds = getattr(getattr(constants, 'power_time', None), key, 2.0)
    return seconds * stats.bird(bird_idx, 'power_duration')


def _potent(bird_idx, damage):
    """Projectile damage scaled by the bird's power potency (whole points)."""
    potency = stats.bird(bird_idx, 'power_potency')
    return damage if potency == 1 else max(1, round(damage * potency))


def _power_blue(bird_idx, _bird_lane=None):
    """Blue power: a sprint (+10 speed while rising) until then (game time)."""
    state.special.speed_boosts[bird_idx] = clock.now() + _power_seconds('blue_sprint', bird_idx)


def _power_white(bird_idx, bird_lane):
    """White power: affect 4 adjacent lanes."""
    bounced = relayed = 0

    for adj_offset in [-2, -1, 1, 2]:
        adj_lane = bird_lane + adj_offset
        if not (0 <= adj_lane < constants.layout.num_lanes):
            continue

        adj_bird = find_bird_in_lane(adj_lane)
        if adj_bird < 0 or state.birds.lost[adj_bird]:
            continue
        if state.birds.colors[adj_bird] in UNTOUCHED_BY_POWERS:
            continue  # the Gold keeps to itself: other birds' powers do not reach it

        adj_color = state.birds.colors[adj_bird]

        if state.birds.vy[adj_bird] == 1:  # Falling - bounce it
            if adj_bird in state.special.scared_birds and adj_color != PURPLE:
                continue
            if adj_bird in state.special.stunned_birds:
                continue
            if adj_color == GLITCH and random.random() < constants.glitch.bounce_ignore_chance:
                continue
            set_ball_vy(adj_bird, -1)
            reset_bird_power(adj_bird)
            bounced += 1
        elif state.birds.vy[adj_bird] == -1:  # Rising - activate power
            adj_allowed = int(stats.bird(adj_bird, 'power_uses'))
            if get_bird_type_by_color(adj_color) in RELAYED_BY_WHITE and allow_consume_power(adj_bird, adj_allowed):
                _activate_adjacent_power(adj_bird, adj_lane)
                relayed += 1
    events.emit('power_effect', bird=bird_idx, kind='WHITE', effect='bounced', count=bounced)
    events.emit('power_effect', bird=bird_idx, kind='WHITE', effect='relayed', count=relayed)


def _activate_adjacent_power(adj_bird, adj_lane):
    """Activate an adjacent bird's power (triggered by white bird)."""
    bird_type = get_bird_type_by_color(state.birds.colors[adj_bird])
    if bird_type in RELAYED_BY_WHITE:
        POWERS[bird_type](adj_bird, adj_lane)


def _power_clockwork(bird_idx, _bird_lane=None):
    """Clockwork power: increase charge."""
    cur = state.special.clockwork_charge.get(bird_idx, constants.clockwork.initial_charge)
    if cur is None:
        cur = constants.clockwork.initial_charge
    newc = min(constants.clockwork.max_charge, cur + 1)
    state.special.clockwork_charge[bird_idx] = newc
    if newc > 0:
        state.birds.speeds[bird_idx] = newc


def _power_stealth(bird_idx, bird_lane):
    """Stealth power: become tangible with speed boost."""
    state.special.stealth_timers[bird_idx] = max(
        1,
        int(constants.stealth.tangible_seconds * stats.bird(bird_idx, 'power_duration') / constants.timing.base_sleep),
    )
    state.special.stealth_prev_speeds[bird_idx] = state.birds.speeds[bird_idx]
    state.birds.speeds[bird_idx] = constants.stealth.speed_boost


def _power_twister(bird_idx, bird_lane):
    """Twister power: create local tailwind in current lane + 2 adjacent."""
    duration = getattr(constants.twister, 'tailwind_duration', 2.0) * stats.bird(bird_idx, 'power_duration')
    end_time = clock.now() + duration
    # Affected lanes: current + adjacent
    lanes = [bird_lane]
    if bird_lane > 0:
        lanes.append(bird_lane - 1)
    if bird_lane < constants.layout.num_lanes - 1:
        lanes.append(bird_lane + 1)
    state.special.twister_tailwind[bird_idx] = {'end_time': end_time, 'lanes': lanes}


def _power_frosty(bird_idx, _bird_lane=None):
    """Frosty power: a frost wave over its lane and the two beside it (afflictions.frost_wave)."""
    from src.engine.logic import afflictions

    afflictions.frost_wave(bird_idx)


def _power_poison(bird_idx, _bird_lane=None):
    """Poison power: virulence, its poison chance × boost_mult (× power potency) for a while."""
    duration = getattr(constants.poison, 'boost_duration', 2.0) * stats.bird(bird_idx, 'power_duration')
    state.special.poison_boosted[bird_idx] = clock.now() + duration


def _power_berserk(bird_idx, _bird_lane=None):
    """Berserk power: frenzy, a sprint (+sprint_speed rising, so more damage) and its bleed
    chance × boost_mult (× power potency), for a while."""
    duration = getattr(constants.berserk, 'boost_duration', 2.0) * stats.bird(bird_idx, 'power_duration')
    state.special.berserk_boosted[bird_idx] = clock.now() + duration


def _power_rock(bird_idx, _bird_lane=None):
    """Rock power: boost push to 2 rows and speed to 3 for 3s."""
    duration = getattr(constants.rock, 'boost_duration', 3.0) * stats.bird(bird_idx, 'power_duration')
    # Save original speed before boosting
    if bird_idx not in state.special.rock_boosted:
        state.special.rock_prev_speeds = getattr(state.special, 'rock_prev_speeds', {})
        state.special.rock_prev_speeds[bird_idx] = state.birds.speeds[bird_idx]
    state.special.rock_boosted[bird_idx] = clock.now() + duration
    state.birds.speeds[bird_idx] = getattr(constants.rock, 'boosted_speed', 3)


# Power of each bird type, triggered by bouncing the bird while it rises.
# Every power takes (bird index, lane). Types without an entry have no power.
POWERS = {
    BirdType.YELLOW: _power_yellow,
    BirdType.RED: _power_red,
    BirdType.PURPLE: _power_purple,
    BirdType.COOKIE: _power_cookie,
    BirdType.BLUE: _power_blue,
    BirdType.WHITE: _power_white,
    BirdType.CLOCKWORK: _power_clockwork,
    BirdType.STEALTH: _power_stealth,
    BirdType.TWISTER: _power_twister,
    BirdType.FROSTY: _power_frosty,
    BirdType.POISON: _power_poison,
    BirdType.BERSERK: _power_berserk,
    BirdType.ROCK: _power_rock,
}

# Powers a White bird can set off in the birds next to it
RELAYED_BY_WHITE = (BirdType.YELLOW, BirdType.RED, BirdType.BLUE)
