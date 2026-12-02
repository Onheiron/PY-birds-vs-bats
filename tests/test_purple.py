"""The Purple charges while UP is held on its lane, and fires when UP is let go."""

from src.engine import clock
from src.entities.sprites import PURPLE
from tests.harness import Simulation


def charging_purple(sim):
    """Bird 0, a Purple rising in the cursor's lane, primed by an UP: it charges."""
    state = sim.state
    state.birds.colors[0] = PURPLE
    state.birds.lost[0] = False
    state.birds.vy[0] = -1
    state.birds.y[0] = 15
    state.birds.power_uses[0] = 0
    state.player.lane = state.birds.random_lanes[0]
    sim.press('UP')
    sim.step(key=None)
    assert state.special.purple_state[0] == 2
    return state


def elapse(sim, seconds, key=None):
    """Play ``seconds`` of game time, pressing ``key`` every 0.1 s."""
    end = clock.now() + seconds
    while clock.now() < end:
        if key:
            sim.press(key)
        sim.step(key=None)


def test_holding_up_on_its_lane_charges_and_letting_go_fires():
    with Simulation(seed=1, key_rate=0) as sim:
        state = charging_purple(sim)
        elapse(sim, 1.5, 'UP_HOLD')
        assert state.special.purple_state[0] == 2  # still charging: UP held
        shots = len(state.special.red_projectiles)
        sim.press('UP_RELEASE')
        assert state.special.purple_state[0] == 0
        assert len(state.special.red_projectiles) == shots + 1


def test_up_on_another_lane_does_not_keep_it_charging():
    with Simulation(seed=1, key_rate=0) as sim:
        state = charging_purple(sim)
        lane = state.birds.random_lanes[0]
        state.player.lane = lane + 1 if lane < 8 else lane - 1
        elapse(sim, 1.0, 'UP')  # bouncing other birds
        assert state.special.purple_state[0] == 0  # released after 0.6 s without UP on its lane


def test_the_shot_grows_with_the_charge_and_the_shooters_beside_it():
    import math

    from src.engine import stats
    from src.engine.logic import effects
    from src.entities.sprites import RED

    with Simulation(seed=1, key_rate=0) as sim:
        state = charging_purple(sim)
        power = (stats.bird(0, 'damage') + stats.bird(0, 'damage_bonus')) * stats.bird(0, 'power_potency')
        lane = state.birds.random_lanes[0]
        beside = [j for j, other in enumerate(state.birds.random_lanes) if abs(other - lane) == 1]
        for j in beside:
            state.birds.colors[j] = RED
            state.birds.lost[j] = False
        growth = 1.5 + 0.75 * len(beside)
        state.special.purple_charge_started_frame[0] = clock.now() - 2.0
        effects.fire_purple(0)
        shot = state.special.red_projectiles[-1]
        assert shot['damage'] == math.floor(power * growth**3)
        assert shot['knockback'] == 0 and shot['armor_ignore'] == 0.5


def test_a_full_charge_knocks_the_bat_back():
    from src.engine.logic import effects

    with Simulation(seed=1, key_rate=0) as sim:
        state = charging_purple(sim)
        state.special.purple_charge_started_frame[0] = clock.now() - 3.0
        state.special.purple_hold_time[0] = clock.now()  # still held: it fires by itself
        effects.update_purple_charging()
        assert state.special.purple_state[0] == 0
        assert state.special.red_projectiles[-1]['knockback'] == 2
