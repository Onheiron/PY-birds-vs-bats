"""Afflictions that birds put on bats, bosses and obstacles: frozen, poisoned, bleeding.

Frosty freezes, Poison poisons, Berserk makes bleed. A contact hit afflicts with the
bird's chance (``chance``): its ``affliction_chance`` + ``luck_factor`` × its luck, at most
``max_chance``; a Berserk's power multiplies it for a while (× power potency).
Against bosses the chance is multiplied by ``combat.boss_affliction_factor``.
Obstacles can only be frozen (their armor).

The same affliction again on a target adds a stack (up to ``max_stacks``) and restarts
it; each stack adds its effect, × the power potency of the bird that put it there, and
lasts × that bird's power duration. Different afflictions add up.

- Frozen (``frosty``): the target moves ``freeze_slow`` times as fast (0: it stands still)
  and loses ``armor_reduction`` armor a stack, for ``freeze_duration`` seconds.
- Poisoned (``poison``): ``damage_per_second`` a stack for ``effect_duration`` s. Put while
  its Poison's virulence is on, it is virulent: the target moves ``virulent_slow`` times as fast
  (it may still leave) and loses ``corrode_per_second`` armor a second, for good.
- Bleeding (``berserk``): ``damage_per_second`` a stack for ``effect_duration`` s and
  ``armor_reduction`` armor less a stack.

Damage over time is scaled by the target's ``damage_taken`` stat; its XP, and the kill,
go to the bird that applied it.
"""

import random

from src.core import constants, state
from src.engine import clock, enemy_stats, events, stats
from src.entities.bird_types import get_bird_type_by_color

# Bird type -> (affliction, config section, state.special table, its power's boost table)
AFFLICTIONS = {
    'FROSTY': ('frozen', 'frosty', 'frozen_enemies', 'frosty_boosted'),
    'POISON': ('poisoned', 'poison', 'poisoned_enemies', 'poison_boosted'),
    'BERSERK': ('bleeding', 'berserk', 'bleeding_enemies', 'berserk_boosted'),
}
_TABLES = ('frozen_enemies', 'poisoned_enemies', 'bleeding_enemies')


def _cfg(section):
    return getattr(constants, section, None)


def _value(section, key, default):
    return getattr(_cfg(section), key, default)


def kind_of(bird_idx):
    kind = get_bird_type_by_color(state.birds.colors[bird_idx])
    return kind if kind in AFFLICTIONS else None


def _powered(bird_idx, kind):
    table = getattr(state.special, AFFLICTIONS[kind][3])
    return kind_of(bird_idx) == kind and bird_idx in table and clock.now() < table[bird_idx]


def boosted(bird_idx):
    """Is the bird's power (Berserk's frenzy) raising its chance now?"""
    return _powered(bird_idx, 'BERSERK')


def virulent(bird_idx):
    """Is a Poison's virulence on: the poisons it puts now slow and corrode armor."""
    return _powered(bird_idx, 'POISON')


def chance(bird_idx):
    """Chance that a contact hit of the bird afflicts: its affliction_chance + luck_factor × luck
    (at most max_chance), × its power's boost while that lasts (× power potency)."""
    kind = kind_of(bird_idx)
    if kind is None:
        return 0.0
    section = AFFLICTIONS[kind][1]
    base = stats.bird(bird_idx, 'affliction_chance') + _value(section, 'luck_factor', 2.0) * stats.bird(
        bird_idx, 'luck'
    )
    value = min(_value(section, 'max_chance', 0.6), base)
    if boosted(bird_idx):
        value *= _value(section, 'boost_mult', 1.5) * stats.bird(bird_idx, 'power_potency')
    return min(0.95, value)


def try_afflict(bird_idx, target, is_boss=False, always=False):
    """Maybe put the bird's affliction on ``target`` (a bat, the boss or an obstacle) after a hit.

    ``always``: a shot altered by an afflicting neighbour applies it every time (against
    a boss, the boss factor still applies). Obstacles only freeze.
    """
    kind = kind_of(bird_idx)
    if kind is None:
        return None
    name = AFFLICTIONS[kind][0]
    if target in state.enemies.obstacles and name != 'frozen':
        return None
    odds = 1.0 if always else chance(bird_idx)
    if is_boss:
        odds *= float(getattr(constants.combat, 'boss_affliction_factor', 0.33))
    if random.random() >= odds:
        return None
    if boosted(bird_idx):
        events.emit('power_effect', bird=bird_idx, kind=kind, effect='boosted afflictions', count=1)
    return apply(bird_idx, target)


def apply(bird_idx, target):
    """Put (or stack) the bird's affliction on ``target``; returns its name."""
    kind = kind_of(bird_idx)
    name, section, table_name, _ = AFFLICTIONS[kind]
    now = clock.now()
    potency = stats.bird(bird_idx, 'power_potency')
    duration = stats.bird(bird_idx, 'power_duration')
    table = getattr(state.special, table_name)
    entry = table.get(id(target))
    if entry is None or entry.get('bat') is not target:
        entry = {'bat': target, 'owner': bird_idx, 'last_tick': now, 'stacks': 0}
    entry['stacks'] = min(int(_value(section, 'max_stacks', 5)), entry.get('stacks', 0) + 1)
    entry['owner'] = bird_idx
    stacks = entry['stacks']
    if name == 'frozen':
        entry['end_time'] = now + _value(section, 'freeze_duration', 3.0) * duration
        entry['armor_reduction'] = _value(section, 'armor_reduction', 20) * potency * stacks
        entry['slow'] = _value(section, 'freeze_slow', 0.4)
    else:
        entry['end_time'] = now + _value(section, 'effect_duration', 5.0 if name == 'poisoned' else 10.0) * duration
        dps = _value(section, 'damage_per_second', 20 if name == 'poisoned' else 10)
        entry['damage_per_second'] = dps * potency * stacks
        if name == 'poisoned' and virulent(bird_idx):
            entry['virulent'] = True  # slows and corrodes armor (for good) while it lasts
            entry['corrode'] = _value(section, 'corrode_per_second', 5) * potency
            entry['slow'] = _value(section, 'virulent_slow', 0.7)
        if name == 'bleeding':
            entry['armor_reduction'] = _value(section, 'armor_reduction', 10) * potency * stacks
    table[id(target)] = entry
    return name


def frost_wave(bird_idx):
    """Frosty's power: every bat and obstacle in its lane and the two beside it, within
    ``wave_rows`` × power potency rows of it, freezes with ``wave_share`` of its chance."""
    lane = state.birds.random_lanes[bird_idx]
    positions = constants.layout.lane_positions
    lanes = [ln for ln in (lane - 1, lane, lane + 1) if 0 <= ln < constants.layout.num_lanes]
    xs = [positions[ln] for ln in lanes]
    rows = _value('frosty', 'wave_rows', 2) * stats.bird(bird_idx, 'power_potency')
    y = state.birds.y[bird_idx]
    odds = _value('frosty', 'wave_share', 0.75) * chance(bird_idx)
    frozen = 0
    for bat in list(state.enemies.bats):
        left, right = bat['x_pos'], bat['x_pos'] + enemy_stats.bat_width(bat)
        if any(left <= x <= right for x in xs) and abs(bat['y_pos'] - y) <= rows and random.random() < odds:
            apply(bird_idx, bat)
            frozen += 1
    from src.engine.logic.helpers import get_obstacle_lanes

    for obs in list(state.enemies.obstacles):
        if obs.get('hp', 0) <= 0 or not set(lanes) & set(get_obstacle_lanes(obs)):
            continue
        if abs(obs['y_pos'] - y) <= rows and random.random() < odds:
            apply(bird_idx, obs)
            frozen += 1
    events.emit('power_effect', bird=bird_idx, kind='FROSTY', effect='frost wave', count=frozen)
    return frozen


def contact_afflictions(i):
    """Berserk beside a Blue: the Blue's contact hits may make bleed, with the Berserk's chance
    (each Berserk beside it rolls; the bleed is the Berserk's)."""
    from src.engine import synergies
    from src.entities.bird_types import BirdType

    if synergies.kind(i) != BirdType.BLUE:
        return []
    return [j for j in synergies.neighbours(i) if synergies.kind(j) == BirdType.BERSERK and random.random() < chance(j)]


def armor_cut(target):
    """Armor removed from ``target`` by freezing and bleeding."""
    cut = 0
    for table in ('frozen_enemies', 'bleeding_enemies'):
        entry = getattr(state.special, table).get(id(target))
        if entry:
            cut += entry.get('armor_reduction', 0)
    return cut


def slow_factor(target):
    """Speed multiplier of ``target``: frozen, or poisoned by a virulent poison (the slower wins)."""
    slow = 1.0
    for table in ('frozen_enemies', 'poisoned_enemies'):
        entry = getattr(state.special, table).get(id(target))
        if entry and entry.get('bat') is target and 'slow' in entry:
            slow = min(slow, entry['slow'])
    return slow


def _alive(target):
    boss = state.enemies.boss
    if target is boss:
        return boss.get('state') not in ('dying', 'dead') and boss.get('hp', 0) > 0
    return target in state.enemies.bats or target in state.enemies.obstacles


def _kill(target, owner):
    if target is state.enemies.boss:
        target['state'] = 'dying'
        from src.services.sound import play_sfx

        play_sfx('boss_death')
        return
    from src.engine.logic.damage import handle_bat_death

    handle_bat_death(target, owner)


def update():
    """Expire afflictions and apply damage over time (once per second of game time)."""
    from src.engine.progression import award_damage_xp

    now = clock.now()
    for table_name in _TABLES:
        table = getattr(state.special, table_name)
        for key in list(table):
            entry = table.get(key)
            if entry is None:
                continue
            target = entry.get('bat')
            if now >= entry['end_time'] or target is None or not _alive(target):
                table.pop(key, None)
                continue
            if 'damage_per_second' not in entry or now - entry['last_tick'] < 1.0:
                continue
            entry['last_tick'] = now
            if entry.get('corrode'):  # a virulent poison eats the armor away, for good
                target['corroded'] = target.get('corroded', 0) + entry['corrode']
            damage = max(1, round(entry['damage_per_second'] * enemy_stats.get(target, 'damage_taken')))
            target['hp'] -= damage
            owner = entry.get('owner', 0)
            if 0 <= owner < constants.layout.num_balls:
                award_damage_xp(owner, damage, 'dot')
            if target['hp'] <= 0:
                for other in _TABLES:
                    getattr(state.special, other).pop(key, None)
                _kill(target, owner)
