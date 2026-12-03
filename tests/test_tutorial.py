"""Tutorial tips: once each, they hold the game, ENTER goes on, S skips them all."""

from src.engine import input_handler, meta, tutorial
from tests.harness import Simulation


def start(sim):
    state = sim.state
    state.meta.profile = meta.new_profile()
    state.settings.tutorial = True
    tutorial._started['frame'] = None
    return state


def test_the_first_tip_holds_the_game_until_enter():
    with Simulation(seed=1, key_rate=0) as sim:
        state = start(sim)
        sim.run(120)
        assert state.ui.tip is not None and state.ui.tip['id'] == 'bounce'
        assert 'KEEP THEM FLYING' in sim.screen.text()
        frame = state.game.frame_count
        sim.run(60)
        assert state.game.frame_count == frame  # held
        input_handler.process_input('ENTER')
        assert state.ui.tip is None
        sim.run(60)
        assert state.game.frame_count > frame
        assert 'bounce' in state.meta.profile['tutorial_seen']


def test_a_tip_shows_once_and_skip_ends_the_tutorial(monkeypatch):
    from src.services import save_manager

    monkeypatch.setattr(save_manager, 'save_default_settings', lambda: None)
    with Simulation(seed=1, key_rate=0) as sim:
        state = start(sim)
        assert tutorial.show('boss')
        tutorial.dismiss()
        assert not tutorial.show('boss')  # seen
        assert tutorial.show('fear')
        input_handler.process_input('s')
        assert state.ui.tip is None and state.settings.tutorial is False
        assert not tutorial.show('waves')
        bird_tips = {f'bird_{kind}' for kind in tutorial.BIRD_TIPS}
        assert set(state.meta.profile['tutorial_seen']) == set(tutorial.TIPS) | bird_tips


def test_no_bat_tips_without_bats_and_tips_wait_for_each_other():
    with Simulation(seed=3, key_rate=0) as sim:
        state = start(sim)
        assert tutorial.show('bounce')
        tutorial.dismiss()
        state.special.scared_birds[0] = 50  # scared by an obstacle hit, no bats around
        tutorial.update()
        assert state.ui.tip is None  # too soon after the last one, and no fear tip without bats
        tutorial._started['last'] = -(10**6)
        state.enemies.bats.clear()
        tutorial.update()
        assert state.ui.tip is None or state.ui.tip['id'] not in ('fear', 'waves')


def test_a_swap_that_pairs_two_reds_explains_the_synergy():
    from src.core import constants
    from src.entities.sprites import RED, YELLOW

    with Simulation(seed=3, key_rate=0) as sim:
        state = start(sim)
        birds = state.birds
        for i in range(constants.layout.num_balls):
            birds.colors[i] = YELLOW
        a, b = (next(i for i in range(9) if birds.random_lanes[i] == lane) for lane in (1, 4))
        birds.colors[a] = birds.colors[b] = RED
        tutorial._started['pairs'] = tutorial.adjacent_synergies()
        assert ('RED', 'RED') not in tutorial._started['pairs']
        c = next(i for i in range(9) if birds.random_lanes[i] == 2)
        birds.random_lanes[b], birds.random_lanes[c] = birds.random_lanes[c], birds.random_lanes[b]
        tutorial._on_swap()
        assert state.ui.tip['id'] == 'synergy' and 'Reds' in state.ui.tip['text']
        assert state.ui.tip['focus'][0] == 'birds'


def test_a_new_kind_of_bird_is_explained_the_first_time_it_hatches():
    from src.engine.logic.loot import _spawn_bird_from_egg

    with Simulation(seed=2, key_rate=0) as sim:
        state = start(sim)
        state.meta.profile['tutorial_seen'] = ['bounce']
        state.birds.lost[0] = True
        _spawn_bird_from_egg('cookie_egg')
        assert state.ui.tip['id'] == 'bird_COOKIE' and state.ui.tip['focus'] == ('bird', 0)
        tutorial.dismiss()
        state.birds.lost[1] = True
        _spawn_bird_from_egg('cookie_egg')
        assert state.ui.tip is None  # once


def test_every_kind_of_bird_joining_the_flock_goes_in_the_birdpedia(monkeypatch):
    from src.engine import systems
    from src.entities.bird_types import BirdType, get_color_for_bird_type
    from src.services import save_manager

    monkeypatch.setattr(save_manager, 'checkpoints_enabled', True)  # a bot game would discover nothing
    with Simulation(seed=2, key_rate=0) as sim:
        state = sim.state
        state.discovery.birds.discard(BirdType.FROSTY)
        state.birds.colors[3] = get_color_for_bird_type(BirdType.FROSTY)
        systems._discover_flock()
        assert BirdType.FROSTY in state.discovery.birds
