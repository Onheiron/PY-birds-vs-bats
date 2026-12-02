"""The Rock: a ram you load while it rises, then a stone that falls a step at a time.

- Rising, every UP (up to ``rock.inertia_max``) adds ``inertia_speed`` speed points: inertia.
  Its damage counts its speed a lot (speed_damage), and each inertia pushes the bat it hits
  ``knockback_per_inertia`` rows further back.
- When it hits something (a bat, an obstacle, a boss, the ceiling) its inertia is spent and
  it stops; then it falls in steps, every ``step_seconds``: ``fall_steps`` speed points
  (0 = it hangs there), the last one for good.
- Falling, an UP takes it one step back: in the first step one UP bounces it, in the
  second two, from the third on three.

``state.special.rock_state``: bird -> {'inertia': n, 'fall_start': game time or None}.
"""

from src.core import constants, state
from src.engine import clock, events
from src.entities.sprites import ROCK


def _cfg(key, default):
    return getattr(getattr(constants, 'rock', None), key, default)


def is_rock(i):
    return state.birds.colors[i] == ROCK


def _entry(i):
    return state.special.rock_state.setdefault(i, {'inertia': 0, 'fall_start': None})


def inertia(i):
    entry = state.special.rock_state.get(i)
    return entry['inertia'] if entry else 0


def gather(i):
    """UP while it rises: one more inertia (up to inertia_max). Returns whether it gathered."""
    entry = _entry(i)
    if entry['inertia'] >= int(_cfg('inertia_max', 3)):
        return False
    entry['inertia'] += 1
    events.emit('power_effect', bird=i, kind='ROCK', effect='inertia', count=1)
    return True


def rise_speed(i):
    """Speed points (/10, as the movement code counts them) its inertia adds while it rises."""
    return inertia(i) * _cfg('inertia_speed', 8) / 10


def damage_mult(i):
    """Damage multiplier of its inertia: +inertia_damage an inertia."""
    return 1 + inertia(i) * _cfg('inertia_damage', 0.25)


def knockback(i):
    """Rows of knockback its inertia adds."""
    return inertia(i) * int(_cfg('knockback_per_inertia', 1))


def on_vy(i, old, new):
    """Rising -> falling: it hit something; falling -> rising: bounced, a fresh ascent."""
    if new == 1 and old == -1:
        state.special.rock_state[i] = {'inertia': 0, 'fall_start': clock.now()}
    elif new == -1:
        state.special.rock_state[i] = {'inertia': 0, 'fall_start': None}


def _step(i):
    """Which fall step it is in (0 = still), or None if it is not in a stepped fall."""
    entry = state.special.rock_state.get(i)
    if not entry or entry.get('fall_start') is None or state.birds.vy[i] != 1:
        return None
    steps = list(_cfg('fall_steps', [0, 10, 20, 30]))
    elapsed = clock.now() - entry['fall_start']
    return min(len(steps) - 1, int(elapsed / float(_cfg('step_seconds', 1.0))))


def fall_speed(i):
    """Speed points (/10) of its stepped fall, or None if it is not in one."""
    step = _step(i)
    if step is None:
        return None
    return list(_cfg('fall_steps', [0, 10, 20, 30]))[step] / 10


def presses_needed(i):
    """UPs that would bounce it now (1 if it is not in a stepped fall)."""
    step = _step(i)
    if step is None:
        return 1
    return min(int(_cfg('inertia_max', 3)), step + 1)


def press_falling(i):
    """UP on it while it falls: one step back. Returns True when that bounces it."""
    step = _step(i)
    if step is None:
        return True
    step = min(int(_cfg('inertia_max', 3)) - 1, step)
    if step <= 0:
        return True
    _entry(i)['fall_start'] = clock.now() - (step - 1) * float(_cfg('step_seconds', 1.0))
    events.emit('power_effect', bird=i, kind='ROCK', effect='step back', count=1)
    return False
