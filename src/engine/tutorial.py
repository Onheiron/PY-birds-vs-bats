"""The tutorial: tips that stop the game the first time something happens.

Each tip shows once (the ids seen are kept in the profile, ``tutorial_seen``), when its
moment comes: the start of the first world, the first rising bird under the cursor, the
first boss, the first egg's cards... While a tip is on screen the game holds, as for the
cards; ENTER (X on a gamepad) goes on, S (B) skips the whole tutorial. SETTINGS >
TUTORIAL turns it off, or on again to see every tip once more.

Tips are part of the game (they hold it): the recordings keep the setting and the
profile, so a replay shows the same tips at the same moments. The bot and the
simulator play with it off.
"""

from src.core import constants, state
from src.engine import events

# id -> (title, text). The texts name the keys with {action} labels (src/ui/controls.py)
TIPS = {
    'bounce': (
        'Keep them flying',
        'Birds fall. Press {bounce} when one is over the cursor to send it back up; '
        '{move} moves the cursor. A bird that touches the ground is lost.',
    ),
    'power': (
        'Powers',
        'Press {bounce} on a RISING bird to fire its power: every kind has its own. '
        'SETTINGS > CONTROLS > POWER BUTTON moves powers to {power}.',
    ),
    'obstacle': (
        'Obstacles',
        'Rising birds hit what is above them. Break obstacles for points and XP; '
        'a bird that hits one and does not break it is knocked back down.',
    ),
    'gear': (
        'Momentum and gear',
        'Momentum grows while your flock flies high (its centre of mass, above a third of the screen) '
        'and drops while it sinks low. Momentum raises the gear: faster, more points, but birds fall faster too.',
    ),
    'swap': (
        'Swaps: your brake',
        '{swap} on a lane, move, {swap} again: the two birds change lanes. Every swap costs momentum: '
        'swap to slow down when the gear climbs too high, and to put the right bird in the right lane.',
    ),
    'pairs': (
        'Synergies',
        'Some birds work together when they fly side by side. Bring the two marked birds together: '
        '{swap} on one, move next to the other, {swap} again.',
    ),
    'synergy': (
        'Synergy!',
        '{pair}. Every pair of kinds that works together is in the BIRDPEDIA: build your lanes around them.',
    ),
    'grade': (
        'Grades',
        'Birds earn XP by hitting things and climb grades: more prestige and score, shorter scares from B1, '
        'one more power per ascent from A1. Blue, Red and Yellow evolve at grade S.',
    ),
    'boss': (
        'Boss',
        'The road stops until the boss is dead. Beat it for its pact: a strong bonus with a price.',
    ),
    'cards': (
        'Eggs and cards',
        'Every egg offers cards; rarer eggs, rarer cards. Lasting cards have levels and a run follows '
        'only a few kinds: a common card spends a level on a small value, so wait for rare ones. '
        '{reroll} rerolls, {skip} skips. Timed cards and birds have no level.',
    ),
    'pact': ('Pacts', 'A pact gives a lot and takes something back. You may refuse it.'),
    'merchant': (
        'The merchant',
        'Between worlds the merchant sells eggs for the run\'s feathers (on SURVIVAL and LEGENDARY, lives too): '
        'what you spend comes off the run\'s reward.',
    ),
    'waves': (
        'Bat waves',
        'Bats come in waves, one every so often, whether you killed the last ones or not. '
        'The boss comes only when every wave of its level is dead.',
    ),
    'fear': (
        'Fear',
        'Bats scare birds: a scared bird falls faster and cannot be bounced for a moment. Fast birds '
        '(Blue) fall furthest.',
    ),
}

# The first time a kind of bird is in your flock (hatched, evolved, bitten...): what it does.
# Yellow, Red and Blue are the starting flock: the first tips explain them.
BIRD_TIPS = {
    'PURPLE': (
        'New bird: Purple',
        'Hold {bounce} on its lane while it rises: it stops and charges, and fires when '
        'you let go. The longer the charge and the more Reds beside it, the harder the shot.',
    ),
    'PATCHWORK': (
        'New bird: Patchwork',
        'No power of its own: it takes the best stats of its two neighbours, and counts '
        'as a Yellow and as a Red for their bonuses.',
    ),
    'CLOCKWORK': (
        'New bird: Clockwork',
        'It bounces by itself while it has charge. {bounce} on it while it rises '
        'winds it up (+1, up to 3): its speed is its charge. It loses one every 30 s.',
    ),
    'COOKIE': (
        'New bird: Cookie',
        'Learns 1.5x faster. {bounce} while it rises drops a crumb of its XP for '
        'another bird to pick up; after its 5th crumb it is gone.',
    ),
    'STEALTH': (
        'New bird: Stealth',
        'It passes through enemies, obstacles and loot. {bounce} while it rises '
        'makes it solid for 3 s: fast, very strong and fearless. Time it on what is above.',
    ),
    'TWISTER': (
        'New bird: Twister',
        '{bounce} while it rises: a tailwind on its lane and both neighbours. '
        'Birds there rise faster (and hit harder) and fall slower.',
    ),
    'FROSTY': (
        'New bird: Frosty',
        'What it hits may freeze: frozen bats move slowly and lose armor. {bounce} while '
        'it rises sends a frost wave over three lanes. Next to a Red or a Purple, their shots may freeze.',
    ),
    'POISON': (
        'New bird: Poison',
        'What it hits may be poisoned. {bounce} while it rises makes its poisons '
        'virulent: the target slows and loses armor for good. Next to a Red or a Purple, their shots may poison.',
    ),
    'BERSERK': (
        'New bird: Berserk',
        'What it hits may bleed. {bounce} while it rises: a frenzy, faster, more crits and more bleeding.',
    ),
    'ROCK': (
        'New bird: Rock',
        'Slow and heavy. Every {bounce} while it rises (up to 3) loads inertia: faster, '
        'harder hits and knockback. After a hit it hangs, then falls in steps: one {bounce} a step.',
    ),
    'DINOSAUR': (
        'New bird: Dinosaur',
        'Big and heavy: it takes 15 presses of {bounce} to bounce it (every third '
        'slows its fall). It hits hard and scores double.',
    ),
    'GLITCH': (
        'New bird: Glitch',
        'Anything can happen: random speed, damage and prestige, it may swap lanes, nudge your cursor or copy itself.',
    ),
    'RAINBOW': (
        'New bird: Rainbow',
        'At the floor it wraps to the ceiling while it has charge. The charge runs '
        'out; {bounce} on its lane may give some back.',
    ),
    'WHITE': (
        'Evolution: White',
        'A Blue at grade S. Its power bounces falling birds within two lanes and fires '
        'the powers of the Yellow, Red and Blue birds there.',
    ),
    'ORANGE': (
        'Evolution: Phoenix',
        'A Red at grade S. It kills anything in one hit. At the ceiling it turns into '
        'an egg: {bounce} on its lane may wake it, but an egg not woken in time is lost.',
    ),
    'GOLD': (
        'Evolution: Gold',
        'A Yellow at grade S. Barely hurts enemies, but a lot of score and prestige: hard to keep alive, worth it.',
    ),
    'ZOMBIE': (
        'Zombie',
        'A necromancer bat raised a zombie bird. It scores nothing, scares the falling birds it passes and may '
        'bite them: a bitten bird turns zombie too.',
    ),
}

_started = {'frame': None, 'last': None}


@state.on_new_game
def _new_game():
    _started.clear()
    _started.update(frame=None, last=None)


GAP_SECONDS = 10  # seconds of play between two tips (the tips an event brings do not wait)

# Pairs of kinds that work together side by side (src/engine/synergies.py), and what they do
SYNERGIES = {
    ('RED', 'RED'): 'Two Reds side by side: their shots hit harder',
    ('PURPLE', 'RED'): 'A Purple next to a Red: the Red shot hits harder',
    ('YELLOW', 'YELLOW'): 'Two Yellows side by side: a Yellow power bounces the other',
    ('BLUE', 'YELLOW'): 'A Yellow next to a Blue: a rising Yellow cures the scared Blue it passes',
    ('BLUE', 'TWISTER'): 'A Twister next to a Blue: the Blue sprints further after a bounce',
    ('FROSTY', 'RED'): 'A Frosty next to a Red or a Purple: their shots may freeze',
    ('POISON', 'RED'): 'A Poison next to a Red or a Purple: their shots may poison',
    ('CLOCKWORK', 'YELLOW'): 'A Yellow next to a Clockwork: the Yellow power winds it up',
    ('COOKIE', 'COOKIE'): 'Two Cookies side by side: more XP, richer crumbs',
}


def enabled():
    if getattr(state.coop, 'active', False):
        return False  # no tips in CO-OP: two players, one game that a tip would hold
    return bool(getattr(state.settings, 'tutorial', False)) and not state.ui.show_title


def _seen():
    profile = state.meta.profile
    if profile is None:
        return set(TIPS)
    return set(profile.setdefault('tutorial_seen', []))


def active():
    return state.ui.tip


def show(tip_id, focus=None, **fields):
    """Show a tip now if it is due (not seen, tutorial on, no other tip on screen).
    ``focus``: what the tip points at, e.g. ('bird', i), ('birds', [i, j]), ('cursor',),
    ('obstacle', id), ('anchor', 'gear'); ``fields`` fill the text ({pair}...)."""
    if not enabled() or state.ui.tip is not None or tip_id in _seen():
        return False
    title, text = TIPS[tip_id] if tip_id in TIPS else BIRD_TIPS[tip_id.removeprefix('bird_')]
    for name, value in fields.items():
        text = text.replace('{' + name + '}', str(value))
    state.ui.tip = {'id': tip_id, 'title': title, 'text': text, 'focus': focus}
    state.meta.profile.setdefault('tutorial_seen', []).append(tip_id)
    return True


def dismiss():
    state.ui.tip = None
    _started['last'] = state.game.frame_count  # the next tip waits a little


def skip_all():
    """Skip the whole tutorial (SETTINGS > TUTORIAL turns it on again)."""
    from src.services import analytics

    analytics.tutorial_skipped((state.ui.tip or {}).get('id'))
    state.ui.tip = None
    if state.meta.profile is not None:
        seen = state.meta.profile.setdefault('tutorial_seen', [])
        seen.extend(t for t in [*TIPS, *(f'bird_{k}' for k in BIRD_TIPS)] if t not in seen)
    state.settings.tutorial = False
    if not getattr(state, '_replaying', False):
        from src.services import save_manager

        save_manager.save_default_settings()  # stays off in the next games


def reset():
    """Every tip once more (SETTINGS > TUTORIAL on)."""
    if state.meta.profile is not None:
        state.meta.profile['tutorial_seen'] = []


def handle_key(key):
    """Keys while a tip is on screen: ENTER (X) goes on, S (B) skips the tutorial."""
    if key in ('ENTER', 'PICK'):
        dismiss()
    elif key in ('S', 's'):
        skip_all()


def _kind(i):
    from src.entities.bird_types import get_bird_type_by_color

    k = get_bird_type_by_color(state.birds.colors[i])
    return getattr(k, 'name', str(k)).upper() if k is not None else ''


def adjacent_synergies():
    """{(kind, kind): (i, j)} of the synergies flying side by side now."""
    birds = state.birds
    alive = [i for i in range(constants.layout.num_balls) if not birds.lost[i]]
    out = {}
    for i in alive:
        for j in alive:
            if i < j and abs(birds.random_lanes[i] - birds.random_lanes[j]) == 1:
                pair = tuple(sorted((_kind(i), _kind(j))))
                if pair in SYNERGIES:
                    out.setdefault(pair, (i, j))
    return out


def _guided_pair():
    """Two birds of a synergy that are not side by side yet (Reds first), or None."""
    birds = state.birds
    alive = [i for i in range(constants.layout.num_balls) if not birds.lost[i]]
    near = adjacent_synergies()
    for pair in sorted(SYNERGIES, key=lambda p: p != ('RED', 'RED')):
        if pair in near:
            continue
        a = [i for i in alive if _kind(i) == pair[0]]
        b = [i for i in alive if _kind(i) == pair[1]]
        for i in a:
            for j in b:
                if i != j:
                    return i, j
    return None


def update():
    """Every tick: the tips whose moment is a state of the game, one at a time, a little apart."""
    if not enabled() or state.ui.tip is not None or state.choice.active is not None:
        return
    frame = state.game.frame_count
    if _started['frame'] is None or frame < _started['frame']:
        _started['frame'] = frame
    _started['pairs'] = adjacent_synergies()
    step = constants.timing.base_sleep
    seconds = (frame - _started['frame']) * step
    last = _started.get('last')
    if last is not None and (frame - last) * step < GAP_SECONDS:
        return
    birds = state.birds
    alive = [i for i in range(constants.layout.num_balls) if not birds.lost[i]]
    under_cursor = [i for i in alive if birds.random_lanes[i] == state.player.lane]
    seen = _seen()
    if seconds > 1.0 and show('bounce', focus=('cursor',)):
        return
    if 'bounce' not in seen:
        return
    if new_bird_tip():
        return
    rising = [i for i in under_cursor if birds.vy[i] == -1]
    if rising and show('power', focus=('bird', rising[0])):
        return
    # Momentum and swaps early: the swap is the brake that keeps the gear in hand
    if (seconds > 15 or state.game.speed >= 2) and show('gear', focus=('anchor', 'gear')):
        return
    if 'gear' in seen and show('swap', focus=('cursor',)):
        return
    visible = [o for o in state.enemies.obstacles if 2 <= o.get('y_pos', -1) < constants.layout.height - 6]
    if visible and show('obstacle', focus=('obstacle', id(visible[0]))):
        return
    if seconds > 60:
        pair = _guided_pair()
        if pair and show('pairs', focus=('birds', list(pair))):
            return
    from src.engine.grades import compute_grade_from_xp

    lowest = compute_grade_from_xp(0)[0]
    graded = [i for i in alive if compute_grade_from_xp(birds.per_bird_xp[i])[0] != lowest]
    if graded and show('grade', focus=('grade', graded[0])):
        return
    if state.game.level_group >= 2 and state.enemies.waves and show('waves', focus=('anchor', 'wave')):
        return
    sp = state.special
    scared = [i for i in sp.scared_birds if i not in sp.stunned_birds and not birds.lost[i]]
    if state.enemies.bats and scared and show('fear', focus=('bird', scared[0])):
        return


def new_bird_tip():
    """The tip of a kind of bird in the flock for the first time, if one is due."""
    seen = _seen()
    for i in range(constants.layout.num_balls):
        kind = _kind(i)
        if not state.birds.lost[i] and kind in BIRD_TIPS and f'bird_{kind}' not in seen:
            return show(f'bird_{kind}', focus=('bird', i))
    return False


def _on_new_bird(**_fields):
    """A bird hatched or evolved: if it is a new kind, what it does (at once)."""
    if 'bounce' in _seen():
        new_bird_tip()


def _on_swap(**_fields):
    """A swap that puts a synergy side by side: what it does."""
    before = _started.get('pairs') or {}
    for pair, birds in adjacent_synergies().items():
        if pair not in before:
            show('synergy', focus=('birds', list(birds)), pair=SYNERGIES[pair])
            return


def _on_boss_spawned(**_fields):
    show('boss')


def _on_choice_offered(offer=None, **_fields):
    kind = (offer or {}).get('kind')
    show({'egg': 'cards', 'pact': 'pact', 'merchant': 'merchant'}.get(kind, 'cards'))


def subscribe():
    events.on('swap', _on_swap)
    events.on('boss_spawned', _on_boss_spawned)
    events.on('choice_offered', _on_choice_offered)
    events.on('bird_hatched', _on_new_bird)
    events.on('bird_evolved', _on_new_bird)
