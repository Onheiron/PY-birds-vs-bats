"""CO-OP: two cursors, one flock; the second player's keys are '2:...'."""

from src.core import constants, state
from src.engine import coop, input_handler
from src.engine.logic import waves
from tests.harness import Simulation


def bird_in(lane):
    return next(i for i, at in enumerate(state.birds.random_lanes) if at == lane and not state.birds.lost[i])


def test_the_second_players_keys_move_their_own_cursor():
    with Simulation(seed=1, key_rate=0):
        coop.start()
        one, two = state.player.lane, state.coop.p2.lane
        input_handler.process_input('2:LEFT')
        assert state.coop.p2.lane == two - 1 and state.player.lane == one
        input_handler.process_input('RIGHT')
        assert state.player.lane == one + 1 and state.coop.p2.lane == two - 1


def test_without_co_op_the_second_players_keys_do_nothing():
    with Simulation(seed=1, key_rate=0):
        lane = state.player.lane
        input_handler.process_input('2:LEFT')
        assert state.player.lane == lane and not coop.active()


def test_a_swap_of_the_second_player_swaps_under_their_cursor():
    with Simulation(seed=1, key_rate=0):
        coop.start()
        state.game.momentum = 1e6  # a swap costs momentum
        p2 = state.coop.p2
        a, b = p2.lane, p2.lane - 1
        bird_a, bird_b = bird_in(a), bird_in(b)
        input_handler.process_input('2:SPACE')
        assert p2.selected_lane == a and state.player.selected_lane is None
        input_handler.process_input('2:LEFT')
        input_handler.process_input('2:SPACE')
        assert state.birds.random_lanes[bird_a] == b and state.birds.random_lanes[bird_b] == a
        assert state.coop.last_touch[bird_a] == 2


def test_the_player_who_touched_the_bird_last_picks_its_eggs_cards():
    with Simulation(seed=1, key_rate=0):
        coop.start()
        bird = bird_in(state.coop.p2.lane)
        coop.touch(2, 'UP')
        coop._on_loot_collected(loot={'type': 'red_egg'}, bird=bird)
        coop._on_choice_offered(offer={'kind': 'egg'})
        assert state.coop.choice_owner == 2
        state.choice.active = {'kind': 'egg', 'cards': []}
        assert coop.keys_for_choice(2) and not coop.keys_for_choice(1)
        coop._on_choice_offered(offer={'kind': 'pact'})  # pacts: the first player
        assert state.coop.choice_owner == 1
        state.choice.active = None


def test_the_keyboards_second_set_is_the_second_players_and_waves_grow():
    with Simulation(seed=1, key_rate=0):
        state.game.level_group, state.game.level_sub = 3, 1
        alone = waves.wave_size(1)
        coop.start()
        assert coop.local_keys(['j', 'UP', 'k', 'o']) == ['2:LEFT', 'UP', '2:SPACE', '2:ENTER']
        assert waves.wave_size(1) > alone
        assert constants.coop.wave_bats_mult > 1


def test_co_op_games_have_their_own_leaderboards():
    import datetime
    import gzip
    import json

    from src.services import online
    from tools.verify_runs import boards_of, recording_mode

    when = datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc)
    assert online.board_id('all', 1, when, mode='coop').endswith('all-coop-adventure')
    raw = gzip.compress(json.dumps({'coop': True, 'mode': 'normal'}).encode())
    assert recording_mode(raw) == 'coop'
    assert boards_of(when, 1, '2.7.0', 'coop', 28)[0] == 'r28-all-coop-adventure'


def test_no_tutorial_in_co_op():
    from src.engine import tutorial

    with Simulation(seed=1, key_rate=0):
        state.settings.tutorial = True
        assert tutorial.enabled()
        coop.start()
        assert not tutorial.enabled()
        assert not tutorial.show('bounce')


def test_both_players_drive_the_pause_menu_and_the_second_one_can_leave():
    from src.engine import menus

    with Simulation(seed=1, key_rate=0):
        coop.start()
        input_handler.process_input('2:p')
        assert state.game.paused
        menus.ensure_pause_root()
        items = [item.name for item in menus.current_screen().items()]
        main = items.index('MAIN MENU')
        for _ in range(main):
            input_handler.process_input('2:DOWN')
        input_handler.process_input('2:ENTER')
        assert not coop.active() and not state.game.paused and not state.game.game_over
        assert not state.ui.show_title  # the game goes on, the first player alone


def test_on_the_guests_screen_its_own_cursor_is_the_normal_one():
    from src.ui import render

    with Simulation(seed=1, key_rate=0):
        coop.start(online='guest')
        state.player.lane, state.coop.p2.lane = 1, 7
        seen = {}
        real = render._render_game

        def look():
            seen['normal'], seen['pink'] = state.player.lane, state.coop.p2.lane

        render._render_game = look
        try:
            render.render_game()
        finally:
            render._render_game = real
        assert seen == {'normal': 7, 'pink': 1}  # the guest's own (the second) drawn as the normal one
        assert (state.player.lane, state.coop.p2.lane) == (1, 7)  # the game itself untouched
