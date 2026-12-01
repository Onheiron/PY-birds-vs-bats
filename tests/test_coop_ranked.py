"""Leaderboards: solo or co-op all along; a game whose players changed is ranked nowhere."""

import json

from src.core import state
from src.engine import coop, input_handler, lockstep, menus
from src.services import coop_net, online, save_manager
from tests.harness import Simulation


def test_a_game_is_ranked_solo_or_coop_only_if_its_players_never_changed():
    with Simulation(seed=1, key_rate=0):
        assert state.game.ranked == 'solo'
        coop.start()
        assert state.game.ranked == 'coop'  # two players from the start
        coop.second_player_leaves()
        assert state.game.ranked is None  # one left
    with Simulation(seed=1, key_rate=0):
        state.game.paused = True
        coop.add_local_player()
        assert coop.active() and state.game.ranked is None and not state.game.paused  # joined midway


def test_a_saved_co_op_game_goes_on_alone_and_unranked():
    with Simulation(seed=1, key_rate=0):
        coop.start()
        data = save_manager.snapshot()
    with Simulation(seed=2, key_rate=0):
        save_manager.apply_save_data(data)
        assert not coop.active() and state.game.ranked is None
    with Simulation(seed=1, key_rate=0):
        data = save_manager.snapshot()  # a solo game
    with Simulation(seed=2, key_rate=0):
        save_manager.apply_save_data(data)
        assert state.game.ranked == 'solo'


def test_an_unranked_game_is_not_sent(monkeypatch):
    from src.ui import game_over

    sent = []
    monkeypatch.setattr(online, 'enabled', lambda: True)
    monkeypatch.setattr(online, 'send_in_background', lambda path, name: sent.append(path))
    with Simulation(seed=1, key_rate=0):
        state.ui.last_recording = 'x.json.gz'
        state.game.ranked = None
        game_over._submit_stats('Ann', 60, '1:00', 0)
        assert not sent and 'not ranked' in online.last_status
        state.game.ranked = 'solo'
        game_over._submit_stats('Ann', 60, '1:00', 0)
        assert sent == ['x.json.gz']


def test_the_pause_menu_offers_a_second_player_only_to_a_lone_player():
    with Simulation(seed=1, key_rate=0):
        input_handler.process_input('p')
        menus.ensure_pause_root()
        names = [item.name for item in menus.current_screen().items()]
        assert 'ADD PLAYER 2' in names and 'INVITE ONLINE' in names
        coop.start()
        names = [item.name for item in menus.current_screen().items()]
        assert 'ADD PLAYER 2' not in names


def test_a_game_under_way_starts_the_lockstep_from_where_it_is(monkeypatch):
    with Simulation(seed=5, key_rate=0.3) as sim:
        sim.run(900)
        score, lanes = int(state.game.score), list(state.birds.random_lanes)
        packet = json.loads(lockstep.start_packet(1, under_way=True)['json'])
    coop_net.reset()
    coop_net.room['role'] = 'guest'
    with Simulation(seed=99, key_rate=0):
        lockstep._set_up(packet)
        assert int(state.game.score) == score and list(state.birds.random_lanes) == lanes
        assert coop.active() and state.game.ranked is None
    coop_net.reset()
