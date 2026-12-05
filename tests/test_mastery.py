"""Mastery: a special bird's goal lets it be one of the starting birds (src/engine/mastery.py)."""

from src.core import constants, state
from src.engine import events, mastery, meta
from src.entities.bird_types import BirdType, get_bird_type_by_color
from tests.harness import Simulation


def fresh():
    state.meta.profile = meta.new_profile()
    state.game.meta_applied = False
    meta.start_run()


def test_a_goal_over_every_run_adds_up_and_masters_the_bird():
    with Simulation(seed=1, key_rate=0):
        fresh()
        need = mastery.goals()['PURPLE']['need']
        for _ in range(need - 1):
            events.emit('shot_fired', bird=0, kind='PURPLE', bonus=3)
        events.emit('shot_fired', bird=0, kind='PURPLE', bonus=2)  # not a full charge
        meta.end_run(save=False)
        assert not mastery.mastered('PURPLE')
        state.game.meta_applied = False
        meta.start_run()
        events.emit('shot_fired', bird=0, kind='PURPLE', bonus=3)
        assert mastery.mastered('PURPLE')


def test_a_goal_within_one_run_keeps_the_best_run():
    with Simulation(seed=1, key_rate=0):
        fresh()
        need = mastery.goals()['DINOSAUR']['need']
        for _ in range(need - 1):
            events.emit('dinosaur_bounced', bird=0)
        meta.end_run(save=False)
        state.game.meta_applied = False
        meta.start_run()
        events.emit('dinosaur_bounced', bird=0)
        assert not mastery.mastered('DINOSAUR'), 'the runs do not add up'
        assert meta.profile()['lifetime'][mastery.counter('DINOSAUR')] == need - 1


def test_the_starting_birds_respect_the_limits():
    with Simulation(seed=1, key_rate=0):
        fresh()
        state.meta.profile['mastered'] = ['PURPLE', 'COOKIE', 'TWISTER', 'STEALTH', 'DINOSAUR', 'WHITE']
        base = ['YELLOW'] * constants.layout.num_balls
        assert mastery.valid_start(['PURPLE'] * 9)  # uncommon: no limit
        assert mastery.valid_start(['COOKIE', 'COOKIE', 'TWISTER'] + base[3:])
        assert not mastery.valid_start(['COOKIE', 'COOKIE', 'TWISTER', 'TWISTER'] + base[4:])  # 4 rare
        assert mastery.valid_start(['STEALTH'] + base[1:])
        assert not mastery.valid_start(['STEALTH', 'DINOSAUR'] + base[2:])  # epic + legendary
        assert not mastery.valid_start(['WHITE', 'STEALTH'] + base[2:])  # an evolution counts as epic
        assert not mastery.valid_start(['ROCK'] + base[1:])  # not mastered
        # The choices of a lane leave out what would break a limit
        start = ['STEALTH'] + base[1:]
        assert BirdType.DINOSAUR not in mastery.start_choices(start, 1)
        assert BirdType.DINOSAUR in mastery.start_choices(start, 0)


def test_a_run_starts_with_the_mastered_birds_of_the_first_formation():
    with Simulation(seed=1, key_rate=0):
        fresh()
        prof = state.meta.profile
        prof['mastered'] = ['PURPLE']
        flock = ['PURPLE', 'PURPLE'] + meta.default_flock()[2:]
        prof['formations'] = [flock]
        prof['formation_random'] = True
        state.init(5)
        kinds = sorted(str(get_bird_type_by_color(c)) for c in state.birds.colors)
        assert kinds == sorted(flock)
        # Not mastered (a profile edited by hand): the default birds
        prof['mastered'] = []
        state.init(5)
        kinds = sorted(str(get_bird_type_by_color(c)) for c in state.birds.colors)
        assert kinds == sorted(meta.default_flock())


def test_the_game_reports_what_the_goals_count():
    """The events the goals count come from the game itself."""
    from src.engine.logic import collisions
    from src.entities.bird_types import get_color_for_bird_type

    with Simulation(seed=1, key_rate=0):
        fresh()
        floor = constants.layout.height - 1
        # A Rainbow with charge at the floor wraps to the ceiling
        state.birds.colors[0] = get_color_for_bird_type(BirdType.RAINBOW)
        state.special.rainbow_charge[0] = 50
        state.birds.y[0], state.birds.vy[0] = floor, 1
        collisions.check_bird_floor_collision()
        assert state.meta.run[mastery.counter('RAINBOW')] == 1 and not state.birds.lost[0]
        # A Clockwork wound on a low charge
        from src.engine import powers

        state.birds.colors[1] = get_color_for_bird_type(BirdType.CLOCKWORK)
        state.special.clockwork_charge[1] = 1
        powers._power_clockwork(1)
        state.special.clockwork_charge[1] = 3
        powers._power_clockwork(1)  # full already: not a low charge
        assert state.meta.run[mastery.counter('CLOCKWORK')] == 1
