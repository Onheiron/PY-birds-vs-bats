"""The Christmas season (src/engine/winter.py): only in SANTA'S FLOCK, with the flag on."""

import gzip
import json

import pytest

from src.core import constants
from src.engine import challenge, stats, winter
from src.entities.sprites import BLUE, RED, YELLOW
from tests.harness import Simulation

SEASON = {
    'id': 'santas-flock-2026',
    'title': "Santa's Flock",
    'theme': 'Snow.',
    'seed': 122526,
    'difficulty': 1,
    'season': 'christmas',
    'starts': '2026-12-08T00:00:00+00:00',
    'ends': '2027-01-07T00:00:00+00:00',
}


@pytest.fixture
def sim(monkeypatch):
    from src.core import features
    from src.services import sound

    monkeypatch.setattr(features, 'on', lambda name, version=None: name == 'christmas')
    monkeypatch.setattr(sound, '_backend', None)  # no sounds (a lost bird plays one)
    with Simulation(seed=3, key_rate=0) as sim:
        sim.state.game.mode = 'challenge'
        sim.state.game.challenge_rules = challenge.rules_of(SEASON)
        yield sim


def tick_for(sim, seconds):
    """winter.update() frame by frame for ``seconds`` of game time."""
    step = constants.timing.base_sleep
    for _ in range(int(seconds / step)):
        sim.clock.advance(step)
        winter.update()


def test_the_season_is_a_rule_of_the_challenge():
    assert challenge.rules_of(SEASON) == {'season': 'christmas'}
    assert 'season' not in challenge.rules_of({k: v for k, v in SEASON.items() if k != 'season'})


def test_nothing_changes_outside_the_seasonal_challenge(sim):
    sim.state.game.challenge_rules = {}
    assert not winter.active()
    tick_for(sim, 200)
    assert sim.state.hazards.snow is None and not sim.state.hazards.lane_winds
    assert winter.floor_row(0) == constants.layout.height - 1


def _snow_now(sim):
    hz = sim.state.hazards
    tick_for(sim, 1)
    hz.next_snow = winter.clock.now()  # it snows now
    hz.next_blizzard = 1e18
    tick_for(sim, 1)
    return hz


def test_snow_piles_up_unevenly_raises_the_floor_then_melts(sim):
    cfg = constants.christmas.snow
    sim.state.game.level_group = 1
    hz = _snow_now(sim)
    duration, melt = cfg.duration_by_world[0], cfg.melt_by_world[0]
    low, high = cfg.rows_by_world[0]
    assert winter.snowing()
    tick_for(sim, duration - 1)
    assert hz.snow == pytest.approx([float(t) for t in hz.snow_target], abs=0.2)  # all of it piled up
    tick_for(sim, 0.4)
    assert not winter.snowing()
    assert all(low <= t <= high for t in hz.snow_target)  # at least a row on every lane
    for lane, rows in enumerate(hz.snow_target):
        assert winter.floor_row(lane) == constants.layout.height - 1 - rows
    # A row melts every melt seconds: not at once, gone after rows × melt
    tick_for(sim, melt * 0.5)
    assert any(s > 0 for s in hz.snow)
    tick_for(sim, melt * high + 0.5)
    assert all(s == 0 for s in hz.snow)


@pytest.mark.parametrize('world', [1, 2, 3, 4, 5, 6, 7])
def test_more_snow_longer_and_slower_to_melt_world_by_world(sim, world):
    cfg = constants.christmas.snow
    k = min(world, 6) - 1
    sim.state.game.level_group = world
    hz = _snow_now(sim)
    low, high = cfg.rows_by_world[k]
    assert hz.snow_duration == cfg.duration_by_world[k] and hz.snow_melt == cfg.melt_by_world[k]
    assert hz.snow_until == pytest.approx(winter.clock.now() - 1 + cfg.duration_by_world[k], abs=0.3)
    assert all(low <= t <= high for t in hz.snow_target)


def test_the_last_worlds_bury_the_start_line_three_rows_deep():
    cfg = constants.christmas.snow
    floor = constants.layout.height - 1
    assert floor - cfg.rows_by_world[-1][1] == constants.layout.starting_line - 3
    assert cfg.rows_by_world[0][0] == 1


def test_no_swap_in_a_lane_buried_to_the_start_line(sim):
    from src.engine import actions

    hz = sim.state.hazards
    winter._winter()
    sim.state.game.momentum = 1e9
    deep = constants.layout.height - 1 - constants.layout.starting_line  # 3 rows
    hz.snow[0] = float(deep - 1)
    assert not winter.buried(0)
    hz.snow[0] = float(deep)
    assert winter.buried(0)
    swaps = sim.state.game.swaps_used
    assert not actions.swap_lanes(0, 1) and not actions.swap_lanes(1, 0)
    assert sim.state.game.swaps_used == swaps
    hz.snow[0] = 0.0
    assert actions.swap_lanes(0, 1)


def test_a_clockwork_is_lost_in_snow_up_to_the_start_line(sim):
    from src.engine.logic import collisions
    from src.entities.sprites import CLOCKWORK

    hz = sim.state.hazards
    winter._winter()
    lane = sim.state.birds.random_lanes[0]
    sim.state.birds.colors[0] = CLOCKWORK
    sim.state.special.clockwork_charge[0] = 2
    hz.snow[lane] = 2.0  # under the start line: it bounces as usual
    sim.state.birds.y[0], sim.state.birds.vy[0] = winter.floor_row(lane), 1
    collisions.check_bird_floor_collision()
    assert not sim.state.birds.lost[0] and sim.state.birds.vy[0] == -1
    hz.snow[lane] = 4.0  # past it: lost, charged or not
    sim.state.birds.y[0], sim.state.birds.vy[0] = winter.floor_row(lane), 1
    collisions.check_bird_floor_collision()
    assert sim.state.birds.lost[0]


def test_no_snow_in_the_lane_of_a_phoenix_even_a_dormant_egg(sim):
    from src.entities.sprites import ORANGE

    sim.state.game.level_group = 6
    birds = sim.state.birds
    birds.colors[0] = ORANGE
    phoenix_lane = birds.random_lanes[0]
    hz = _snow_now(sim)
    tick_for(sim, 5)
    assert hz.snow_target[phoenix_lane] == 0 and hz.snow[phoenix_lane] == 0
    assert all(hz.snow[lane] > 0 for lane in range(constants.layout.num_lanes) if lane != phoenix_lane)
    # Swapped into a snowy lane, it melts that snow at once
    other = next(lane for lane in range(constants.layout.num_lanes) if lane != phoenix_lane)
    j = birds.random_lanes.index(other)
    birds.random_lanes[0], birds.random_lanes[j] = other, phoenix_lane
    tick_for(sim, 0.2)
    assert hz.snow[other] == 0
    # A dormant egg is still a Phoenix
    birds.y[0], birds.speeds[0] = 999, 0
    tick_for(sim, 1)
    assert hz.snow[other] == 0


def test_a_bird_is_lost_on_the_snow(sim):
    from src.engine.logic import collisions

    hz = sim.state.hazards
    winter._winter()
    lane = sim.state.birds.random_lanes[0]
    hz.snow[lane] = 2.0
    sim.state.birds.y[0] = constants.layout.height - 3
    sim.state.birds.vy[0] = 1
    sim.state.birds.colors[0] = RED
    lives = sim.state.game.lives
    collisions.check_bird_floor_collision()
    assert sim.state.birds.lost[0] and sim.state.game.lives == lives - 1


def test_the_blizzard_blows_on_every_lane_never_with_another_wind(sim):
    hz = sim.state.hazards
    winter._winter()
    hz.next_snow = 1e18
    hz.next_blizzard = winter.clock.now()
    hz.lane_winds[0] = {'end': winter.clock.now() + 5, 'tail': True, 'strength': 1}
    tick_for(sim, 1)
    assert list(hz.lane_winds) == [0]  # it waits for the wind to end
    del hz.lane_winds[0]
    tick_for(sim, 0.2)
    assert sorted(hz.lane_winds) == list(range(constants.layout.num_lanes))
    wind = hz.lane_winds[0]
    cfg = constants.christmas.blizzard
    expected = cfg.tail if wind['tail'] else cfg.head
    assert wind['strength'] == expected.strength
    assert wind['end'] == pytest.approx(winter.clock.now() + expected.duration, abs=0.2)


def test_santas_shot_at_the_ceiling_is_a_slow_gift_at_most_one_every_ten_seconds(sim, monkeypatch):
    from src.engine import cards, physics

    monkeypatch.setattr(cards, 'anything_to_offer', lambda: True)
    sim.state.birds.colors[0] = RED
    lane = sim.state.birds.random_lanes[0]
    shot = {'x_pos': 0, 'y_pos': 0, 'lane': lane, 'damage': 1, 'owner': 0, 'speed': 1}
    sim.state.special.red_projectiles[:] = [dict(shot)]
    physics.update_projectile_positions()
    gifts = [loot for loot in sim.state.items.loot_items if loot.get('gift')]
    assert len(gifts) == 1 and gifts[0]['falls'] and gifts[0]['y_pos'] == 0
    assert gifts[0]['x_pos'] == constants.layout.lane_positions[lane]
    assert gifts[0]['fall_seconds'] == constants.christmas.santa.fall_seconds
    sim.state.special.red_projectiles[:] = [dict(shot)]
    physics.update_projectile_positions()
    assert len([loot for loot in sim.state.items.loot_items if loot.get('gift')]) == 1  # not yet
    sim.clock.advance(constants.christmas.santa.gift_every)
    sim.state.special.red_projectiles[:] = [dict(shot)]
    physics.update_projectile_positions()
    assert len([loot for loot in sim.state.items.loot_items if loot.get('gift')]) == 2
    # A Purple's shot is not a gift
    sim.clock.advance(constants.christmas.santa.gift_every)
    sim.state.birds.colors[0] = YELLOW
    sim.state.special.red_projectiles[:] = [dict(shot)]
    physics.update_projectile_positions()
    assert len([loot for loot in sim.state.items.loot_items if loot.get('gift')]) == 2


def test_a_gift_falls_a_row_every_half_second(sim):
    from src.engine import physics

    gift = {'x_pos': 5, 'y_pos': 0, 'type': 'egg', 'rarity': 'common', 'falls': True, 'gift': True}
    gift['fall_seconds'] = constants.christmas.santa.fall_seconds
    gift['spawn_ts'] = winter.clock.now()
    sim.state.items.loot_items[:] = [gift]
    sim.clock.advance(gift['fall_seconds'] * 4 + 0.01)
    physics.update_loot_positions()
    assert gift['y_pos'] == 4
    sim.clock.advance(gift['fall_seconds'] * constants.layout.starting_line)
    physics.update_loot_positions()
    assert gift['y_pos'] == -1  # past the start line: gone


def test_the_elfs_sprint_brings_luck_for_five_seconds(sim):
    from src.engine import powers

    sim.state.birds.colors[0] = BLUE
    before = stats.bird(0, 'luck')
    other = stats.bird(4, 'luck')
    powers._power_blue(0)
    assert stats.bird(0, 'luck') == pytest.approx(min(1.0, before + constants.christmas.elf.luck))
    assert stats.bird(4, 'luck') == pytest.approx(min(1.0, other + constants.christmas.elf.luck))  # the flock
    assert sim.state.special.speed_boosts[0] > winter.clock.now()  # the sprint as usual
    sim.clock.advance(constants.christmas.elf.seconds + 0.1)
    stats.expire_modifiers()
    assert stats.bird(0, 'luck') == pytest.approx(before)


def test_the_flag_off_turns_the_season_off(sim, monkeypatch):
    from src.core import features

    monkeypatch.setattr(features, 'on', lambda name, version=None: False)
    assert not winter.active() and not winter.theme_on()


def test_seasonal_birds_look(sim):
    from src.ui.layers.birds import christmas_color

    assert christmas_color(RED, 'W', False) != christmas_color(RED, '/', False)  # white wings
    assert christmas_color(YELLOW, "'", False) == christmas_color(YELLOW, 'W', False)  # all brown
    assert christmas_color(YELLOW, "'", True) != christmas_color(YELLOW, 'W', True)  # the red nose
    assert christmas_color(BLUE, 'W', False) != christmas_color(BLUE, '_', False)


def test_the_verifier_wants_the_rules_of_the_challenge():
    from tools import verify_runs

    class Snap:
        exists = True

        def to_dict(self):
            return dict(SEASON)

    class Db:
        def collection(self, _name):
            return self

        def document(self, _id):
            return self

        def get(self):
            return Snap()

    def raw(rules):
        data = {'challenge': SEASON['id'], 'seed': SEASON['seed'], 'difficulty': 1, 'challenge_rules': rules}
        return gzip.compress(json.dumps(data).encode())

    assert verify_runs.challenge_boards(Db(), raw({'season': 'christmas'}), '', 29) == [
        'r29-challenge-santas-flock-2026'
    ]
    assert verify_runs.challenge_boards(Db(), raw({}), '', 29) == []


def test_the_seasonal_challenge_file_is_valid():
    from tools import publish_challenge

    data = publish_challenge.load_season('santas-flock-2026')
    assert data['season'] == 'christmas' and data['id'] == 'santas-flock-2026'


def test_a_recorded_santas_flock_game_replays_the_same(monkeypatch):
    """The verifier replays a game with its recording's rules and flags: the same snow, winds and gifts."""
    import copy
    import time

    from src.core import features, state
    from src.engine import events, input_handler, meta, recorder
    from src.sim import runner
    from src.sim.bot import PROFILES

    seen = []

    def snow(**_kw):
        seen.append('snowfall')

    def wind(**_kw):
        seen.append('blizzard')

    events.on('snowfall', snow)
    events.on('blizzard', wind)
    services = runner._quiet_services()
    virtual = runner._VirtualTime(1_800_000_000.0)
    real = time.time
    time.time = virtual
    try:
        with monkeypatch.context() as patch:  # the build of the player: the flag on
            patch.setattr(features, 'on', lambda name, version=None: name == 'christmas')
            config = runner.RunConfig(seed=SEASON['seed'], skill=PROFILES['expert'])
            bot, session = runner.start_game(config, virtual.now)
            state.game.mode = 'challenge'
            state.game.challenge = SEASON['id']
            state.game.challenge_rules = challenge.rules_of(SEASON)
            rec = recorder.Recorder(virtual.now, state.game.start_time, copy.deepcopy(meta.new_profile()))
            for _ in range(150 * 60):
                keys = list(bot.press())
                rec.frame(virtual.now, keys)
                for key in keys:
                    input_handler.process_input(key)
                session.step()
                if state.game.game_over:
                    break
                virtual.now += runner.FRAME_DT
        played = (state.game.level, int(state.game.score), list(state.birds.lost), list(seen))
    finally:
        time.time = real
        runner._restore_services(services)
    data = dict(rec.header, times=rec.times, keys=rec.keys)
    assert data['challenge_rules'] == {'season': 'christmas'} and data['config']['features']['christmas']
    assert 'snowfall' in seen and 'blizzard' in seen
    seen.clear()
    try:
        runner.replay(data)  # with the flags of the recording, whatever the build's
    finally:
        events.off('snowfall', snow)
        events.off('blizzard', wind)
    assert (state.game.level, int(state.game.score), list(state.birds.lost), list(seen)) == played
