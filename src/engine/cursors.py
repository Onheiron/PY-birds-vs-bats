"""Special cursors: chosen before a run (FLOCK > CURSOR), each bends the rules a little.

``cursors`` in config.yml lists them with their unlock (lifetime counters, see meta.py), their
values, their bans (cards and birds that never come with them) and their ``score_mult``.

- GUST: a permanent tailwind on the cursor's lane and the ``reach`` lanes beside it.
- BOUNCY: a falling bird bounced within ``zone`` rows of the start line sprints (``sprint``
  speed points for ``sprint_seconds``) and fears nothing meanwhile; bounced right on the
  start line it is launched like a phoenix: until the ceiling it breaks every bat and
  obstacle it meets, and a boss loses ``boss_share`` of its max HP. No Phoenix evolution.
- WIDE: always ``lanes`` lanes; UP bounces the falling birds of all, the power is the middle one's.
- TWIN: a mirror cursor on the opposite lane; UP acts on both, swaps use the main one.
- GLITCH: every ``jump_seconds`` (min, max) the cursor jumps to a random lane, no warning.
- EGG: enemies' eggs fall from the top onto the cursor's lanes and are gone at the start line.

The cursor is the profile's choice (``profile['cursor']``), copied into ``state.game.cursor``
when a run starts; replays and online verification carry it with the profile. Weekly
challenges and co-op games always play with the plain cursor. A plain game never touches any
of this (same random numbers, same replays).
"""

import random

from src.core import constants, state
from src.engine import clock, events
from src.engine.notifications import notify

NORMAL = 'NORMAL'


def _as_dict(node):
    if node is None:
        return {}
    return node if isinstance(node, dict) else vars(node)


def catalog():
    """name -> its config (the special cursors, in order)."""
    return {name: _as_dict(c) for name, c in _as_dict(getattr(constants, 'cursors', None)).items()}


def names():
    return [NORMAL] + list(catalog())


def cfg(key, default=None, name=None):
    return catalog().get(name or current(), {}).get(key, default)


def current():
    """The cursor of this run (NORMAL in co-op and weekly challenges)."""
    name = getattr(state.game, 'cursor', NORMAL) or NORMAL
    if name == NORMAL or name not in catalog():
        return NORMAL
    if getattr(state.coop, 'active', False) or getattr(state.game, 'mode', 'normal') == 'challenge':
        return NORMAL
    return name


def is_on(name):
    return current() == name


# ---------------------------------------------------------------------- unlocks


def unlock_goal(name):
    return {k: int(v) for k, v in _as_dict(catalog().get(name, {}).get('unlock')).items()}


def unlocked(name, prof=None):
    if name == NORMAL:
        return True
    prof = state.meta.profile if prof is None else prof
    return prof is not None and name in prof.get('cursors', [])


def check():
    """Unlock the cursors whose goal is now met (and say so)."""
    from src.engine import meta

    prof = state.meta.profile
    if prof is None:
        return
    done = prof.setdefault('cursors', [])
    counters = meta.lifetime_with_run() if state.meta.run is not None else prof.get('lifetime', {})
    for name in catalog():
        if name in done:
            continue
        goal = unlock_goal(name)
        if goal and all(int(counters.get(k, 0)) >= v for k, v in goal.items()):
            done.append(name)
            notify(f'{name.title()} cursor: FLOCK > CURSOR', title='Unlocked!')
            events.emit('cursor_unlocked', cursor=name)


def chosen(prof=None):
    """The profile's cursor, if still unlocked (else NORMAL)."""
    prof = state.meta.profile if prof is None else prof
    name = (prof or {}).get('cursor', NORMAL)
    return name if name in catalog() and unlocked(name, prof) else NORMAL


# ---------------------------------------------------------------------- bans


def _bans(name=None):
    name = name or current()
    return _as_dict(catalog().get(name, {}).get('bans')) if name != NORMAL else {}


def bans_of(name):
    """The bans of a cursor: {'cards': [...], 'birds': [...], 'phoenix': bool}."""
    return _bans(name) if name != NORMAL else {}


def card_name(card_id):
    """A card's name as the eggs show it (banned or not)."""
    catalog_ = _as_dict(getattr(getattr(constants, 'cards', None), 'catalog', None))
    return str(_as_dict(catalog_.get(card_id)).get('name', str(card_id).replace('_', ' ').title()))


def bans_card(card_id):
    return str(card_id) in [str(c) for c in _bans().get('cards', []) or []]


def bans_bird(bird_type, name=None):
    return str(bird_type) in [str(b) for b in _bans(name).get('birds', []) or []]


def bans_phoenix():
    return bool(_bans().get('phoenix'))


def start_flock(flock, name):
    """The starting birds with this cursor: its banned birds become Yellows."""
    from src.entities.bird_types import BirdType

    return [BirdType.YELLOW if bans_bird(b, name) else b for b in flock]


def powerup_time(powerup):
    """× the seconds of a timed power-up (GLITCH: a shorter wide cursor)."""
    return float(_as_dict(cfg('powerup_time', {})).get(powerup, 1.0)) if current() != NORMAL else 1.0


def score_mult():
    return float(cfg('score_mult', 1.0)) if current() != NORMAL else 1.0


# ---------------------------------------------------------------------- lanes


def lanes(lane):
    """The lanes a cursor on ``lane`` covers (None: the usual rule)."""
    name = current()
    count = constants.layout.num_lanes
    if name == 'WIDE':
        half = int(cfg('lanes', 3)) // 2
        return [x for x in range(lane - half, lane + half + 1) if 0 <= x < count]
    if name == 'TWIN':
        mirror = count - 1 - lane
        return [lane] if mirror == lane else sorted({lane, mirror})
    return None


def fires_power(lane):
    """May a rising bird in ``lane`` fire its power on UP? (WIDE: the middle lane only)"""
    return current() != 'WIDE' or lane == state.player.lane


def gust_lanes():
    if current() != 'GUST':
        return ()
    reach = int(cfg('reach', 1))
    lane = state.player.lane
    return [x for x in range(lane - reach, lane + reach + 1) if 0 <= x < constants.layout.num_lanes]


def gust(bird_idx):
    """(up bonus, down penalty) of the GUST on this bird's lane, or (0, 0)."""
    if current() != 'GUST' or state.birds.random_lanes[bird_idx] not in gust_lanes():
        return 0, 0
    return int(cfg('up_bonus', 1)), int(cfg('down_penalty', 1))


# ---------------------------------------------------------------------- BOUNCY


def zone():
    """(top, bottom) rows of the BOUNCY zone, or None."""
    if current() != 'BOUNCY':
        return None
    start, width = constants.layout.starting_line, int(cfg('zone', 2))
    return start - width, start + width


def bounced(bird_idx):
    """A falling bird was bounced up: in the BOUNCY zone it sprints, on the start line it is launched."""
    rows = zone()
    if rows is None:
        return
    y = state.birds.y[bird_idx]
    if not rows[0] <= y <= rows[1]:
        return
    special = state.special
    special.cursor_boost_until[bird_idx] = clock.now() + float(cfg('sprint_seconds', 1.0))
    special.scared_birds.pop(bird_idx, None)
    if y == constants.layout.starting_line:
        special.cursor_launched[bird_idx] = True
        events.emit('cursor_launch', bird=bird_idx)


def boost(bird_idx):
    """Speed points of a BOUNCY sprint on this rising bird now."""
    until = state.special.cursor_boost_until.get(bird_idx)
    if until is None or state.birds.vy[bird_idx] != -1 or clock.now() >= until:
        return 0.0
    return float(cfg('sprint', 10)) / 10


def fearless(bird_idx):
    """No fear: a BOUNCY sprint or launch."""
    special = state.special
    if bird_idx in special.cursor_launched:
        return True
    until = special.cursor_boost_until.get(bird_idx)
    return until is not None and clock.now() < until


def launched(bird_idx):
    return bird_idx in state.special.cursor_launched


def land(bird_idx):
    """A launched bird reached the ceiling or hit something: the launch is over."""
    state.special.cursor_launched.pop(bird_idx, None)


def boss_share():
    return float(cfg('boss_share', 0.05))


# ---------------------------------------------------------------------- EGG


def place_egg(loot):
    """EGG: an enemy's egg appears at the top of the cursor's lane or one beside it, falling."""
    if current() != 'EGG' or loot.get('still'):
        return
    reach = int(cfg('reach', 1))
    lane = state.player.lane
    choices = [x for x in range(lane - reach, lane + reach + 1) if 0 <= x < constants.layout.num_lanes]
    loot['x_pos'] = constants.layout.lane_positions[random.choice(choices)]
    loot['y_pos'] = 0
    loot['falls'] = True


# ---------------------------------------------------------------------- every tick


def update():
    """GLITCH jumps; launches end once the bird falls."""
    name = current()
    if name == NORMAL:
        return
    special = state.special
    for i in list(special.cursor_launched):
        if state.birds.lost[i] or state.birds.vy[i] != -1:
            land(i)
    if name != 'GLITCH':
        return
    now = clock.now()
    low, high = (float(x) for x in cfg('jump_seconds', [20, 40]))
    if state.game.cursor_jump_at is None:
        state.game.cursor_jump_at = now + random.uniform(low, high)
        return
    if now < state.game.cursor_jump_at:
        return
    count = constants.layout.num_lanes
    others = [x for x in range(count) if x != state.player.lane]
    state.player.lane = random.choice(others)
    state.player.selected_lane = None
    state.game.cursor_jump_at = now + random.uniform(low, high)
    events.emit('cursor_jumped', lane=state.player.lane)
