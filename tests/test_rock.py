"""The Rock: inertia while it rises, a stepped fall after a hit, an UP a step back."""

from src.engine import clock
from src.engine.birds import set_ball_vy
from src.engine.logic import rock
from src.entities.sprites import ROCK
from tests.harness import FRAME_DT, Simulation


def rising_rock(sim):
    state = sim.state
    state.birds.colors[0] = ROCK
    state.birds.lost[0] = False
    set_ball_vy(0, 1)
    set_ball_vy(0, -1)  # a fresh ascent
    state.birds.y[0] = 20
    state.player.lane = state.birds.random_lanes[0]
    return state


def test_ups_while_it_rises_gather_inertia_up_to_three():
    with Simulation(seed=1, key_rate=0) as sim:
        rising_rock(sim)
        for _ in range(5):
            sim.press('UP')
        assert rock.inertia(0) == 3
        assert abs(rock.rise_speed(0) - 3 * 0.8) < 1e-9
        assert abs(rock.damage_mult(0) - 1.75) < 1e-9
        assert rock.knockback(0) == 3


def test_after_a_hit_it_hangs_then_falls_in_steps_and_an_up_takes_it_a_step_back():
    with Simulation(seed=1, key_rate=0) as sim:
        state = rising_rock(sim)
        sim.press('UP')
        set_ball_vy(0, 1)  # it hit something
        assert rock.inertia(0) == 0
        assert rock.fall_speed(0) == 0 and rock.presses_needed(0) == 1
        y = state.birds.y[0]
        for _ in range(int(0.8 / FRAME_DT)):
            sim.step(key=None, render=False)
        assert state.birds.y[0] == y  # hanging there
        state.special.rock_state[0]['fall_start'] = clock.now() - 2.5  # third step
        assert rock.fall_speed(0) == 2.0 and rock.presses_needed(0) == 3
        sim.press('UP')
        sim.press('UP')
        assert state.birds.vy[0] == 1  # two steps back, still falling
        sim.press('UP')
        assert state.birds.vy[0] == -1  # the third bounces it


def test_much_later_it_still_takes_only_three_ups():
    with Simulation(seed=1, key_rate=0) as sim:
        state = rising_rock(sim)
        set_ball_vy(0, 1)
        state.special.rock_state[0]['fall_start'] = clock.now() - 10
        assert rock.fall_speed(0) == 3.0 and rock.presses_needed(0) == 3
        for _ in range(3):
            sim.press('UP')
        assert state.birds.vy[0] == -1


def test_without_inertia_it_does_not_push():
    from src.engine import stats

    with Simulation(seed=1, key_rate=0) as sim:
        rising_rock(sim)
        assert stats.bird(0, 'knockback') + rock.knockback(0) == 0
        sim.press('UP')
        assert stats.bird(0, 'knockback') + rock.knockback(0) == 1
