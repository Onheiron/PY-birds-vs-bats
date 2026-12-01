"""CO-OP online: the guest's keys reach the host as the second player's; the state goes back."""

from src.core import state
from src.engine import coop, coop_guest
from src.services import coop_net
from tests.harness import Simulation


def test_the_guests_keys_reach_the_host_as_the_second_players():
    coop_net.reset()
    coop_net.room['role'] = 'host'
    coop_net._on_event('put', '/cmd/-Nb1', {'k': 'UP'})
    coop_net._on_event('put', '/cmd', {'-Nb2': {'k': 'LEFT'}, '-Nb3': {'k': 'SPACE'}})
    coop_net._on_event('put', '/cmd/-Nb4', {'k': 'rm -rf'})  # not a key of the game: dropped
    assert coop_net.pending_keys() == ['2:UP', '2:LEFT', '2:SPACE']
    assert coop_net.pending_keys() == []
    coop_net._on_event('put', '/guest', 'uid-2')
    assert coop_net.room['guest_here']
    coop_net.reset()


def test_the_guest_draws_the_hosts_state_with_its_own_cursor():
    with Simulation(seed=4, level=3, key_rate=0.3) as sim:
        sim.run(600)
        coop.start(online='host')
        from src.services import sound

        sound.play_sfx('egg')  # heard on the host: sent with the state
        score, lanes = int(state.game.score), list(state.birds.random_lanes)
        packed = coop_net.pack_state()
        assert coop_net.unpack_state(packed)['sfx'] == ['egg'] and sound.heard == []
        assert len(packed) < 8000  # a few KB, ten times a second
    with Simulation(seed=99, key_rate=0):
        state.coop.p2.lane = 1  # where the guest has its cursor now
        coop_net.room.update(role='guest', code='ABCD')
        coop_guest._apply(packed)
        assert int(state.game.score) == score and list(state.birds.random_lanes) == lanes
        assert state.coop.active and state.coop.online == 'guest' and state.coop.p2.lane == 1
        coop_guest._predict('RIGHT')
        assert state.coop.p2.lane == 2
    coop_net.reset()


def test_the_guest_follows_the_hosts_start_and_end():
    coop_net.reset()
    coop_net.room['role'] = 'guest'
    coop_net._on_event('put', '/', {'host': 'h', 'status': 'waiting', 'version': '2.7.0'})
    assert coop_net.room['status'] == 'waiting'
    coop_net._on_event('put', '/start', {'seed': 5, 'difficulty': 1})
    coop_net._on_event('put', '/status', 'playing')
    assert coop_net.room['start'] == {'seed': 5, 'difficulty': 1} and coop_net.room['status'] == 'playing'
    coop_net._on_event('put', '/state', {'n': 2, 's': 'abc'})
    coop_net._on_event('put', '/state', {'n': 1, 's': 'old'})  # overtaken on the way: dropped
    assert coop_net._latest['snapshot'] == 'abc'
    coop_net._on_event('put', '/status', 'over')
    assert coop_net.room['status'] == 'over'
    coop_net.reset()


def test_the_room_screens(monkeypatch):
    from src.engine import menus

    made = []
    monkeypatch.setattr(coop_net, 'create', lambda: (made.append(1), coop_net.room.update(role='host')))
    coop_net.reset()
    assert menus._coop_host_items()[0].name == 'MAKING A ROOM...' and made
    coop_net.room.update(code='KQZM')
    assert 'KQZM' in menus._coop_host_items()[0].name
    coop_net.room['guest_here'] = True
    assert any(item.name == 'START' for item in menus._coop_host_items())
    joins = []
    monkeypatch.setattr(coop_net, 'join', lambda code: joins.append(code))
    menus._join_letter(0)(1)
    menus._coop_join()
    assert joins == ['BAAA']
    coop_net.reset()
