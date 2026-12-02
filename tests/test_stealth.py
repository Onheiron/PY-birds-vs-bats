"""The Stealth's power: tangible for a while of game time, without touching its speed stat."""

from src.core import constants
from src.engine import bird_kinds, clock, powers
from src.engine.birds import set_ball_vy
from src.entities.sprites import STEALTH
from tests.harness import Simulation


def test_tangible_for_its_seconds_of_game_time_and_its_speed_is_left_alone():
    with Simulation(seed=1, key_rate=0) as sim:
        state = sim.state
        state.birds.colors[0] = STEALTH
        state.birds.lost[0] = False
        set_ball_vy(0, -1)
        state.birds.y[0] = 20
        speed = state.birds.speeds[0]
        powers._power_stealth(0, state.birds.random_lanes[0])
        assert bird_kinds.is_phased_in(0)
        end = state.special.stealth_timers[0]
        assert abs(end - clock.now() - constants.stealth.tangible_seconds) < 1e-6
        assert state.birds.speeds[0] == speed
        state.birds.speeds[0] = speed + 1  # a change meanwhile (a card) is kept
        while clock.now() < end + 0.5:  # the timers update on the physics ticks
            sim.step(key=None, render=False)
            state.birds.y[0] = 20
        assert bird_kinds.is_intangible(0)
        assert state.birds.speeds[0] == speed + 1
