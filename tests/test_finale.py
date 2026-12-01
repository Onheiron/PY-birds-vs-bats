"""The end of the sixth world: the result to the leaderboard, then ENDLESS or FINISH."""

from src.core import state
from src.engine import choices, endless, events, progression
from tests.harness import Simulation


def reach_the_end(sim):
    last = progression.get_level_milestones()[-1]
    state.game.miles = last - 0.0001
    state.enemies.boss_spawned = state.enemies.boss_defeated = True
    sim.run(120)
    return last


def test_at_the_end_of_the_sixth_world_the_game_stops_on_a_choice():
    with Simulation(seed=1, key_rate=0) as sim:
        last = reach_the_end(sim)
        offer = state.choice.active
        assert offer and offer['kind'] == 'finale' and [c['id'] for c in offer['cards']] == ['endless', 'finish']
        assert state.game.miles == last and state.game.finale
        sim.run(60)
        assert state.game.miles == last  # held while choosing


def test_finish_ends_the_game_won():
    with Simulation(seed=1, key_rate=0) as sim:
        reach_the_end(sim)
        choices.pick(1)
        assert state.game.game_over and state.game.won and state.game.lives > 0
        assert state.meta.run is None or state.meta.run.get('won') == 1


def test_endless_sends_the_result_first_then_loops():
    sent = []

    def record(**fields):
        sent.append(state.game.mode)

    events.on('run_complete', record)
    try:
        with Simulation(seed=1, key_rate=0) as sim:
            reach_the_end(sim)
            choices.pick(0)
            assert sent == ['normal']  # sent while still the normal game
            sim.run(120)
            assert state.game.mode == 'endless' and state.game.loop == 2 and state.game.level == 1
            assert not state.game.game_over
    finally:
        events.off('run_complete', record)


def test_an_endless_game_has_no_finale():
    with Simulation(seed=1, key_rate=0) as sim:
        endless.start(1)
        reach_the_end(sim)
        assert state.choice.active is None and state.game.loop == 2
