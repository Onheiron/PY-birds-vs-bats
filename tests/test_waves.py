"""Bat waves: a countdown, then the wave's bats a few at a time, until all are dead."""

from src.engine import bat_ai, clock, enemy_stats
from src.engine.logic import bat_behaviour, spawning, waves
from src.engine.logic.spawning import process_spawn_queue, spawn_bat
from tests.harness import Simulation


def tick(state, n=1):
    for _ in range(n):
        spawn_bat()
        process_spawn_queue()


def start_wave(sim, world=3):
    state = sim.state
    state.game.level_group, state.game.level_sub = world, 1
    state.enemies.bats.clear()
    state.enemies.bat_wave = None
    state.enemies.waves.clear()
    state.enemies.level_waves = None
    tick(state)
    wave = state.enemies.bat_wave
    wave['starts_at'] = clock.now()  # skip the countdown
    return wave


def test_a_wave_is_announced_with_its_size_and_tier():
    with Simulation(seed=2, key_rate=0) as sim:
        sim.state.game.level_group, sim.state.game.level_sub = 3, 1
        sim.state.enemies.bat_wave = None
        tick(sim.state)
        card = waves.card()
        wave = sim.state.enemies.bat_wave
        assert card['title'].startswith(f'Wave {wave["number"]} in')
        assert f'{wave["size"]} bats, tier {wave["tier"]}' == card['text']
        assert not sim.state.enemies.spawn_queue and not sim.state.enemies.bats  # nothing before the start


def test_a_wave_never_has_more_than_max_bats_at_once_and_ends_when_all_are_dead():
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        wave = start_wave(sim)
        state.enemies.level_waves['next_at'] = 1e18  # no other wave meanwhile
        max_bats = enemy_stats.world_table()['max_bats']
        wave['size'] = max_bats + 3  # bigger than the screen holds
        tick(state, 2000)
        assert len(waves.wave_bats()) == max_bats
        assert wave['spawned'] == max_bats < wave['size']
        while wave['spawned'] < wave['size'] or waves.wave_bats(wave):
            state.enemies.bats.clear()  # all killed
            tick(state, 200)
        tick(state)
        assert wave not in state.enemies.waves  # over


def test_the_waves_of_a_level_come_on_time_and_add_up():
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        start_wave(sim)
        first = state.enemies.waves[0]
        interval = waves._by_world('interval_by_world', [30])
        clock.resume_at(clock.now() + interval + 0.1)
        tick(state)
        assert len(state.enemies.waves) == 2 and first in state.enemies.waves  # the first is not dead yet
        for _ in range(waves.per_level() + 2):
            clock.resume_at(clock.now() + interval + 0.1)
            tick(state)
        assert state.enemies.level_waves['planned'] == waves.per_level()  # no more than the level's


def test_the_boss_waits_for_the_waves_of_its_level():
    from src.engine.logic.bosses import director

    with Simulation(seed=3, level=6, near_boss=True) as sim:
        state = sim.state
        state.game.miles = director.boss_point() + 0.01
        state.enemies.level_waves = None  # the level's waves still to come
        assert director.waiting_for_waves() and not director.should_spawn_boss()
        state.enemies.level_waves = {'level': state.game.level, 'planned': waves.per_level(), 'next_at': 1e18}
        state.enemies.waves.clear()
        assert not director.waiting_for_waves() and director.should_spawn_boss()


def test_no_waves_in_the_first_world():
    with Simulation(seed=2, key_rate=0) as sim:
        sim.state.game.level_group = 1
        tick(sim.state, 500)
        assert sim.state.enemies.bat_wave is None and waves.card() is None


def run_plan(state, bat, seconds, step=1 / 30):
    """Run a wave bat's plan (and its descent) for ``seconds`` of game time."""
    phases = []
    for _ in range(int(seconds / step)):
        clock.resume_at(clock.now() + step)
        state.game.frame_count += 1
        bat_behaviour.update(bat)
        if not bat_behaviour.busy(bat) and bat['y_pos'] < bat['target_y']:
            bat['y_pos'] += 1
        if not phases or phases[-1] != bat['plan']['phase']:
            phases.append(bat['plan']['phase'])
    return phases


def plain_bat(sim, tier=2):
    state = sim.state
    wave = start_wave(sim)
    wave['tier'] = tier
    tick(state, 200)
    bat = waves.wave_bats()[0]
    for other in waves.wave_bats()[1:]:
        state.enemies.bats.remove(other)
    bat['kind'] = None
    return bat


def test_a_wave_bat_holds_spots_then_flies_out_and_comes_back_with_its_hp():
    with Simulation(seed=4, key_rate=0) as sim:
        state = sim.state
        bat = plain_bat(sim)
        bat['hp'] = 7
        phases = run_plan(state, bat, 40)
        assert {'enter', 'hold', 'move', 'leave', 'out'} <= set(phases)
        assert phases.index('hold') < phases.index('leave') < phases.index('out')
        assert phases.count('enter') >= 2  # came back in
        assert bat['hp'] == 7 and bat in state.enemies.bats


def test_higher_tiers_cruise_lower():
    with Simulation(seed=4, key_rate=0) as sim:
        bat = plain_bat(sim, tier=1)
        rows1 = [bat_behaviour._cruise_row(bat) for _ in range(50)]
        bat['tier'] = 4
        rows4 = [bat_behaviour._cruise_row(bat) for _ in range(50)]
        assert max(rows1) < min(rows4)


def test_a_boxed_in_wave_bat_leaves_from_the_top():
    with Simulation(seed=4, key_rate=0) as sim:
        state = sim.state
        bat = plain_bat(sim)
        bat['plan'] = {'phase': 'move', 'target_x': (bat['x_pos'] + 10) % 30, 'stops': 3, 'until': 0}
        real = bat_ai._check_bat_can_move
        bat_ai._check_bat_can_move = lambda b, x: False
        try:
            phases = run_plan(state, bat, 3)
        finally:
            bat_ai._check_bat_can_move = real
        assert 'leave' in phases


def test_the_spellcaster_picks_its_spot_by_its_spell():
    from src.entities.sprites import GOLD, RED

    with Simulation(seed=4, key_rate=0) as sim:
        birds = sim.state.birds
        for i in range(len(birds.colors)):
            birds.lost[i] = i >= 2
        birds.colors[0], birds.random_lanes[0] = RED, 1  # has a power: worth silencing
        birds.colors[1], birds.random_lanes[1] = GOLD, 7  # no power
        bat = {'kind': 'spellcaster', 'known_spells': ['silence'], 'tier': 3, 'x_pos': 0, 'y_pos': 5}
        weights = bat_behaviour.lane_weights(bat)
        assert bat['next_spell'] == 'silence'
        assert weights.get(1, 0) > 0 and 7 not in weights


def test_overlapping_bats_can_move_apart():
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        start_wave(sim)
        tick(state, 200)
        a, b = waves.wave_bats()[:2]
        a['x_pos'], b['x_pos'] = 20, 23
        assert bat_ai._check_bat_can_move(a, 19)  # away from b
        assert not bat_ai._check_bat_can_move(a, 21)  # into b


def test_a_bat_never_moves_under_a_bird():
    with Simulation(seed=4, key_rate=0) as sim:
        state = sim.state
        bat = plain_bat(sim)
        birds = state.birds
        for i in range(len(birds.colors)):
            birds.lost[i] = i != 0
        from src.core import constants

        x = constants.layout.lane_positions[4]
        birds.random_lanes[0], birds.y[0] = 4, 6  # a bird high up in lane 4
        bat['y_pos'] = 10
        bat['x_pos'] = x + 6  # just right of lane 4
        assert not bat_ai._check_bat_can_move(bat, x - 3)  # sideways into lane 4: under the bird
        bat['x_pos'], bat['y_pos'] = x - 4, 2  # above the bird, in its lane
        assert not bat_ai.can_descend(bat) or bat['y_pos'] + 2 < 6
        bat['y_pos'] = 4  # its bottom row is 5: one more row and the bird would be level with it
        assert not bat_ai.can_descend(bat)
        birds.y[0] = 20  # the bird is far below: free to come down and across
        assert bat_ai.can_descend(bat)


def test_wave_bats_are_few_and_tough():
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        wave = start_wave(sim)
        state.enemies.level_waves['next_at'] = 1e18
        assert wave['size'] < 6
        tick(state, 2000)
        bat = waves.wave_bats()[0]
        mult = waves._by_world('hp_mult_by_world', [1])
        assert mult > 1 and bat['max_hp'] >= int(spawning._bat_hp(bat['tier'], state.game.level) * mult) - 1


def test_with_too_many_bats_left_the_next_wave_waits():
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        start_wave(sim)
        cap = waves._by_world('max_left_by_world', [99])
        state.enemies.waves[0]['size'] = cap + 2  # plenty left
        planned = state.enemies.level_waves['planned']
        clock.resume_at(clock.now() + waves._by_world('interval_by_world', [30]) + 0.1)
        tick(state)
        assert state.enemies.level_waves['planned'] == planned  # its time came, but it waits
        state.enemies.waves[0]['size'] = state.enemies.waves[0]['spawned'] = 0
        state.enemies.bats.clear()
        tick(state)
        assert state.enemies.level_waves['planned'] == planned + 1


def test_a_split_wave_brings_one_more_bat_and_the_last_two_are_weaker(monkeypatch):
    from src.core import constants

    monkeypatch.setattr(
        waves, '_cfg', lambda name, default: 1.0 if name == 'split_chance' else _real_cfg(name, default)
    )
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        wave = start_wave(sim)
        state.enemies.level_waves['next_at'] = 1e18
        normal = waves.wave_size(wave['tier'])
        assert wave['size'] == normal + 1 and wave['weak'] == 2
        seen = []
        for _ in range(200):
            tick(state, 120)
            for b in waves.wave_bats(wave):
                if id(b) not in {id(x) for x in seen}:
                    seen.append(b)
            state.enemies.bats.clear()
            if wave['spawned'] >= wave['size']:
                break
        assert [bool(b.get('weak')) for b in seen] == [False] * (normal - 1) + [True, True]
        assert seen[-1]['max_hp'] < seen[0]['max_hp'] or seen[-1]['tier'] < seen[0]['tier']
        assert constants.bat_enemy.waves.weak_hp_mult < 1


_real_cfg = waves._cfg
