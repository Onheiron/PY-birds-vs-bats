"""ENDLESS: the six worlds over and over, tougher every loop."""

import datetime

from src.core import constants
from src.engine import endless, enemy_stats, menus, progression
from src.engine.logic import waves
from src.services import online
from tests.harness import Simulation


def test_past_the_last_level_the_flock_starts_again_one_loop_higher():
    with Simulation(seed=1, key_rate=0) as sim:
        state = sim.state
        endless.start(1)
        last = progression.get_level_milestones()[-1]
        state.game.miles = last - 0.0001
        state.enemies.boss_spawned = state.enemies.boss_defeated = True
        score = state.game.score
        sim.run(120)
        assert state.game.loop == 2 and state.game.level == 1 and state.game.level_group == 1
        assert state.game.score >= score  # the score stays


def test_a_normal_game_does_not_loop():
    with Simulation(seed=1, key_rate=0) as sim:
        state = sim.state
        last = progression.get_level_milestones()[-1]
        state.game.miles = last + 1
        assert not endless.next_loop_if_due(last)
        assert state.game.loop == 1


def test_every_loop_after_the_first_is_tougher():
    with Simulation(seed=1, key_rate=0) as sim:
        state = sim.state
        endless.start(1)
        state.game.level_group, state.game.level_sub = 3, 1
        first = enemy_stats.resolve('bats', 1)
        waves_first = waves.per_level()
        state.game.loop = 3
        third = enemy_stats.resolve('bats', 1)
        assert third['hp_mult'] == first.get('hp_mult', 1.0) * (1 + 2 * constants.endless.loop_hp)
        assert third['armor'] == first.get('armor', 0) + 2 * constants.endless.loop_armor
        assert waves.per_level() == waves_first + 2 * constants.endless.loop_waves
        state.game.level_group = 1
        assert progression.gear_cap() == constants.endless.gear_cap  # world 1 caps at 5 otherwise


def test_endless_games_have_their_own_leaderboards():
    when = datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc)
    assert online.board_id(1, mode='endless').endswith('all-endless-adventure')
    assert online.board_id(1).endswith('all-adventure')
    from tools.verify_runs import boards_of

    assert boards_of(when, 1, '2.7.0', 'endless', 28)[0] == 'r28-all-endless-adventure'
    assert boards_of(when, 1, '2.7.0a1', 'endless', 27)[0] == 'alpha-r27-all-endless-adventure'
    # A build with a season (2.7.7 on): only its season's leaderboard
    assert boards_of(when, 1, '2.7.7b1', 'endless', 29, season=2) == ['beta-s2-endless-adventure']
    assert boards_of(when, 3, '2.7.7', season=5) == ['s5-legendary']


def test_endless_is_on_the_title_menu_and_starts_an_endless_game():
    with Simulation(seed=1, key_rate=0) as sim:
        names = [item.name for item in menus._title_items()]
        assert 'ENDLESS' in names
        sim.state.settings.difficulty = 1
        sim.state.ui.show_title = True
        menus._new_endless()
        assert sim.state.game.mode == 'endless' and sim.state.game.loop == 1
