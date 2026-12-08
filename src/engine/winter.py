"""The Christmas season (flag ``christmas``): the seasonal challenge SANTA'S FLOCK.

Only in a challenge whose rules say ``season: christmas`` (src/engine/challenge.py), with the
flag on; the normal game never changes. Numbers: the ``christmas`` section of config.yml.

- Snowfall: every ``snow.interval`` s it snows; each lane piles up a random number of rows,
  which raises its floor: a falling bird is lost that many rows sooner. When the snowfall ends a
  row melts every few seconds. Rows, duration and melting by world (``snow.*_by_world``).
  A lane whose snow reaches the start line cannot be swapped, and a Clockwork falling in it is
  lost; no snow lies in the lane of a Phoenix (or its dormant egg).
- Blizzard: every ``blizzard.interval`` s a wind on every lane, tail (birds climb faster and
  fall slower) or head (the opposite); never while another wind blows or it snows.
- Santa (a RED): a shot that reaches the ceiling turns into a gift, a bat's egg falling
  slowly (``santa.fall_seconds`` a row), at most one every ``santa.gift_every`` s per Santa.
- Reindeer (a YELLOW): only its look (src/ui/layers/birds.py).
- Elf (a BLUE): its sprint also adds ``elf.luck`` luck to every bird of the flock for ``elf.seconds`` s.

The birds stay the same kinds (RED, YELLOW, BLUE): every synergy and card works as usual.
"""

import random

from src.core import constants, features, state
from src.engine import clock, enemy_stats, events

SEASON = 'christmas'


def active():
    """The seasonal challenge is being played (and the flag is on)."""
    rules = getattr(state.game, 'challenge_rules', None) or {}
    return rules.get('season') == SEASON and features.on('christmas')


def theme_on():
    """The Christmas look: the flag on and the player's THEME setting on."""
    return features.on('christmas') and getattr(state.settings, 'theme_enabled', True)


def _cfg(name):
    return enemy_stats._as_dict(getattr(constants.christmas, name, None))


def _between(pair, default):
    low, high = list(pair or default)
    return random.uniform(float(low), float(high))


def _winter():
    hz = state.hazards
    if hz.snow is None:
        hz.snow = [0.0] * constants.layout.num_lanes
        hz.snow_target = [0] * constants.layout.num_lanes
    return hz


# --------------------------------------------------------------------------- every tick


def update():
    """Snow and blizzard (run every tick with the hazards)."""
    if not active():
        return
    now = clock.now()
    _update_snow(now)
    _update_blizzard(now)


def snowing(now=None):
    return (now if now is not None else clock.now()) < _winter().snow_until


def _by_world(cfg, name, default):
    """The value of ``name``_by_world for the world being played (the last one past it)."""
    values = list(cfg.get(f'{name}_by_world') or [default])
    world = max(1, int(getattr(state.game, 'level_group', 1) or 1))
    return values[min(world, len(values)) - 1]


def _phoenix_lanes():
    """The lanes of a Phoenix, flying or a dormant egg: no snow there."""
    from src.entities.sprites import ORANGE

    birds = state.birds
    return {
        birds.random_lanes[i]
        for i in range(constants.layout.num_balls)
        if birds.colors[i] == ORANGE and not birds.lost[i]
    }


def _update_snow(now):
    hz = _winter()
    cfg = _cfg('snow')
    if hz.next_snow is None:
        hz.next_snow = now + _between(cfg.get('interval'), (60, 90))
    if now >= hz.next_snow and not snowing(now):
        low, high = (int(x) for x in _by_world(cfg, 'rows', (1, 2)))
        hz.snow_duration = float(_by_world(cfg, 'duration', 15.0))
        hz.snow_melt = float(_by_world(cfg, 'melt', 2.0))
        hz.snow_until = now + hz.snow_duration
        hz.snow_target = [random.randint(low, high) for _ in hz.snow]
        hz.next_snow = hz.snow_until + _between(cfg.get('interval'), (60, 90))
        events.emit('snowfall')
    # A Phoenix melts the snow of its lane at once (and none piles up there this time)
    for lane in _phoenix_lanes():
        if 0 <= lane < len(hz.snow_target):
            hz.snow_target[lane] = 0
    # How much lies on each lane comes from the time alone: it piles up evenly over the
    # snowfall, then a row melts every snow_melt seconds
    duration = hz.snow_duration or 15.0
    melt = hz.snow_melt or 2.0
    if snowing(now):
        share = max(0.0, 1.0 - (hz.snow_until - now) / duration)
        hz.snow = [target * share for target in hz.snow_target]
    else:
        gone = (now - hz.snow_until) / melt
        hz.snow = [max(0.0, target - gone) for target in hz.snow_target]


def snow_rows(lane):
    """Rows of snow on ``lane``, as drawn: a row counts once it is half there (0 outside the
    seasonal challenge)."""
    if not active():
        return 0
    snow = _winter().snow
    return int(snow[lane] + 0.5) if 0 <= lane < len(snow) else 0


def floor_row(lane):
    """The row where a falling bird of ``lane`` is lost: the floor, raised by the snow."""
    return constants.layout.height - 1 - snow_rows(lane)


def buried(lane):
    """The snow of ``lane`` reaches the start line (or goes past it): no swap there, and a
    Clockwork falling in it is lost."""
    return snow_rows(lane) > 0 and floor_row(lane) <= constants.layout.starting_line


def _update_blizzard(now):
    hz = _winter()
    cfg = _cfg('blizzard')
    if hz.next_blizzard is None:
        hz.next_blizzard = now + _between(cfg.get('interval'), (45, 75))
        return
    if now < hz.next_blizzard:
        return
    if hz.lane_winds or snowing(now):
        return  # never two winds at once, nor in a snowfall: it waits
    hz.next_blizzard = now + _between(cfg.get('interval'), (45, 75))
    tail = random.random() < float(cfg.get('tail_chance', 0.5))
    wind = enemy_stats._as_dict(cfg.get('tail' if tail else 'head'))
    end = now + float(wind.get('duration', 10.0 if tail else 3.0))
    strength = float(wind.get('strength', 1 if tail else 2))
    for lane in range(constants.layout.num_lanes):
        hz.lane_winds[lane] = {'end': end, 'tail': tail, 'strength': strength, 'blizzard': True}
    events.emit('blizzard', tail=tail)


# --------------------------------------------------------------------------- birds


def santa_gift(proj):
    """A Santa's shot reached the ceiling: a gift egg falls from there (at most one every
    santa.gift_every s per Santa)."""
    if not active():
        return
    from src.engine import cards
    from src.engine.loot_tables import choose_loot_type, roll_drop_rarity
    from src.entities.sprites import RED

    owner = proj.get('owner')
    if owner is None or state.birds.colors[owner] != RED or not cards.anything_to_offer():
        return  # only a Santa's own shots (not a Purple's)
    hz = _winter()
    cfg = _cfg('santa')
    now = clock.now()
    if now - hz.gift_at.get(owner, -1e9) < float(cfg.get('gift_every', 10.0)):
        return
    hz.gift_at[owner] = now
    tiers = list(cfg.get('gift_tier_by_world') or [1])
    tier = int(tiers[min(max(1, state.game.level_group), len(tiers)) - 1])
    rarity = roll_drop_rarity('bat', tier)
    lane = proj.get('lane', state.birds.random_lanes[owner])
    loot = {
        'x_pos': constants.layout.lane_positions[lane],
        'y_pos': 0,
        'type': choose_loot_type(rarity),
        'rarity': rarity,
        'spawn_ts': now,
        'falls': True,
        'fall_seconds': float(cfg.get('fall_seconds', 0.5)),
        'gift': True,
    }
    state.items.loot_items.append(loot)
    events.emit('loot_dropped', loot=loot, source='gift')


def elf_luck(bird_idx):
    """An Elf's sprint: luck for a while to every bird of the flock, on top of the sprint."""
    if not active():
        return
    from src.engine import stats
    from src.entities.sprites import BLUE

    if state.birds.colors[bird_idx] != BLUE:
        return
    cfg = _cfg('elf')
    luck, seconds = float(cfg.get('luck', 0.3)), float(cfg.get('seconds', 5.0))
    for i in range(constants.layout.num_balls):
        if not state.birds.lost[i]:
            stats.add_modifier(i, 'luck', add=luck, seconds=seconds, source='elf')
