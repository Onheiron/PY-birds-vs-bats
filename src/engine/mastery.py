"""Mastery: the goal that lets a special bird be one of the starting birds.

Every bird but Yellow, Red and Blue (always free) and the Zombie (never) has a goal
(``mastery.birds`` in config.yml): a count over every run played, or within one run
(``in_a_run``). The counts are run counters (``mastery_<bird>``, see meta.py) fed by game
events, so they add up into the profile's lifetime counters like the others. A bird whose
goal is met is **mastered**: FLOCK > FORMATIONS > START may put it in a lane.

The starting birds may hold any number of common and uncommon birds, at most
``limits.rare`` rare ones and at most ``limits.top`` of the epic, legendary and mythical
ones together (the evolutions count as epic).
"""

from src.core import constants, state
from src.engine import events
from src.engine.notifications import notify
from src.entities.bird_types import BirdType, get_bird_type_by_color

FREE = ('YELLOW', 'RED', 'BLUE')  # always among the starting birds' choices
TOP = ('epic', 'legendary', 'mythical')


def _as_dict(node):
    if node is None:
        return {}
    return node if isinstance(node, dict) else vars(node)


def _cfg():
    return _as_dict(getattr(constants, 'mastery', None))


def goals():
    """bird name -> its goal (rarity, need, in_a_run, desc)."""
    return {name: _as_dict(goal) for name, goal in _as_dict(_cfg().get('birds')).items()}


def limits():
    found = _as_dict(_cfg().get('limits'))
    return {'rare': int(found.get('rare', 3)), 'top': int(found.get('top', 1))}


def counter(name):
    return f'mastery_{str(name).lower()}'


def best_counters():
    """The run counters that keep the best run instead of adding up (in_a_run goals)."""
    return {counter(name) for name, goal in goals().items() if goal.get('in_a_run')}


def describe(name):
    goal = goals().get(str(name), {})
    return str(goal.get('desc', '')).replace('{n}', str(goal.get('need', 0)))


def rarity(name):
    return goals().get(str(name), {}).get('rarity', 'common')


def progress(name, counters=None):
    """(count, need) of a bird's goal, with the run in progress."""
    from src.engine import meta

    goal = goals().get(str(name), {})
    if counters is None:
        counters = meta.lifetime_with_run() if meta.profile() is not None else {}
    return int(counters.get(counter(name), 0)), int(goal.get('need', 0))


def mastered(name, prof=None):
    """May this bird be one of the starting birds?"""
    name = str(name)
    if name in FREE:
        return True
    if name not in goals():
        return False
    prof = state.meta.profile if prof is None else prof
    return prof is not None and name in prof.get('mastered', [])


def valid_start(birds, prof=None):
    """Can these birds (one a lane) be the starting birds: mastered, within the limits?"""
    if birds is None or len(birds) != constants.layout.num_balls:
        return False
    if not all(mastered(str(b), prof) for b in birds):
        return False
    return fits(birds)


def fits(birds):
    """Within the limits of rare and of epic-or-rarer birds?"""
    lim = limits()
    rares = sum(1 for b in birds if str(b) not in FREE and rarity(b) == 'rare')
    tops = sum(1 for b in birds if str(b) not in FREE and rarity(b) in TOP)
    return rares <= lim['rare'] and tops <= lim['top']


def start_choices(birds, lane):
    """The birds lane ``lane`` of the starting birds may hold now: mastered, within the limits
    with the other lanes as they are."""
    order = ['YELLOW', 'RED', 'BLUE']
    names = order + [n for n in goals() if n not in order]
    out = []
    for name in names:
        if not mastered(name):
            continue
        trial = list(birds)
        trial[lane] = getattr(BirdType, name)
        if fits(trial):
            out.append(getattr(BirdType, name))
    return out


# ---------------------------------------------------------------------- counting


def _count(name, amount=1):
    run = state.meta.run
    if run is None or state.meta.profile is None:
        return
    key = counter(name)
    run[key] = run.get(key, 0) + amount
    check()


def check():
    """Mark the birds whose goal is now met (and say so)."""
    from src.engine import meta

    prof = state.meta.profile
    if prof is None or state.meta.run is None:
        return
    done = prof.setdefault('mastered', [])
    counters = meta.lifetime_with_run()
    run = state.meta.run
    for name, goal in goals().items():
        if name in done:
            continue
        have = run.get(counter(name), 0) if goal.get('in_a_run') else counters.get(counter(name), 0)
        if have >= int(goal.get('need', 0)):
            done.append(name)
            notify(f'{name.title()} can now be a starting bird', title='Mastered!')
            events.emit('bird_mastered', bird=name)


def _kind(i):
    if i is None or not 0 <= i < len(state.birds.colors):
        return None
    return get_bird_type_by_color(state.birds.colors[i])


def _neighbours(i):
    lane = state.birds.random_lanes[i]
    return [
        j
        for j in range(len(state.birds.colors))
        if not state.birds.lost[j] and abs(state.birds.random_lanes[j] - lane) == 1
    ]


def _on_shot_fired(bird, kind, bonus):
    if kind == 'RED' and any(_kind(j) == BirdType.PATCHWORK for j in _neighbours(bird)):
        _count('PATCHWORK')
    elif kind == 'PURPLE' and bonus >= 3:
        _count('PURPLE')


def _on_power_effect(bird, kind, effect, count):
    if kind == 'FROSTY' and effect == 'frost wave' and count:
        _count('FROSTY', count)
    elif kind == 'WHITE' and effect == 'bounced' and count >= 3:
        _count('WHITE')


def _on_damage_dealt(bird, kind, source, target, amount):
    if amount <= 0:
        return
    if source == 'dot':
        if kind == BirdType.POISON:
            _count('POISON', int(amount))
        elif kind == BirdType.BERSERK:
            _count('BERSERK', int(amount))
        return
    if source != 'contact':
        return
    from src.engine.logic import damage, rock

    if kind == BirdType.ROCK and rock.inertia(bird) >= int(getattr(constants.rock, 'inertia_max', 3)):
        _count('ROCK')
    if damage.twister_wind(bird) > 0:
        _count('TWISTER', int(amount))


def _on_loot_collected(loot, bird):
    if loot.get('type') == 'cookie_crumb':
        _count('COOKIE')


def _on_clockwork_charged(bird, before, after):
    if 0 < before < constants.clockwork.max_charge and after > before:
        _count('CLOCKWORK')


def _on_bat_killed(bat, tier, killer):
    kind = _kind(killer)
    if kind == BirdType.STEALTH and killer in state.special.stealth_timers:
        _count('STEALTH')
    elif kind == BirdType.ORANGE and bat.get('elite'):
        _count('ORANGE')


def _on_boss_defeated(boss_type):
    birds = state.birds
    if any(not birds.lost[i] and birds.colors[i] == _color('GOLD') for i in range(len(birds.colors))):
        _count('GOLD')


def _color(name):
    from src.entities.bird_types import get_color_for_bird_type

    return get_color_for_bird_type(getattr(BirdType, name))


def _on_floor_saved(bird):
    if _kind(bird) == BirdType.GLITCH:
        _count('GLITCH')


_HANDLERS = {
    'shot_fired': _on_shot_fired,
    'power_effect': _on_power_effect,
    'damage_dealt': _on_damage_dealt,
    'loot_collected': _on_loot_collected,
    'clockwork_charged': _on_clockwork_charged,
    'bat_killed': _on_bat_killed,
    'boss_defeated': _on_boss_defeated,
    'dinosaur_bounced': lambda bird: _count('DINOSAUR'),
    'floor_saved': _on_floor_saved,
    'rainbow_wrapped': lambda bird: _count('RAINBOW'),
}


def subscribe():
    for name, handler in _HANDLERS.items():
        events.on(name, handler)


def unsubscribe():
    for name, handler in _HANDLERS.items():
        events.off(name, handler)
