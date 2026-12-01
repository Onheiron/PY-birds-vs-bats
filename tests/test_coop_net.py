"""CO-OP online: the lockstep (src/engine/lockstep.py) over the room's beats (coop_net)."""

import json
import time

from src.core import state
from src.engine import lockstep
from src.services import coop_net
from tests.harness import Simulation


def test_the_others_beats_are_kept_ours_time_the_round_trip():
    coop_net.reset()
    coop_net.room['role'] = 'host'
    coop_net._on_event('put', '/g/3', {'k': '[[0, "UP"]]'})
    coop_net._on_event('put', '/g', [None, None, None, None, {'k': '[]'}])  # several at once
    assert set(coop_net.beats['g']) == {3, 4}
    coop_net._sent_at[5] = time.monotonic() - 0.06
    coop_net._on_event('put', '/h/5', {'k': '[]'})  # our own beat back
    assert 0.05 < coop_net.round_trip() < 1.0 and 5 not in coop_net.beats['h']
    coop_net._on_event('put', '/guest', 'uid-2')
    assert coop_net.room['guest_here']
    coop_net.reset()


def test_the_guest_follows_the_hosts_start_and_end():
    coop_net.reset()
    coop_net.room['role'] = 'guest'
    coop_net._on_event('put', '/', {'host': 'h', 'status': 'waiting', 'version': '2.7.0'})
    assert coop_net.room['status'] == 'waiting'
    coop_net._on_event('put', '/start', {'json': '{}'})
    coop_net._on_event('put', '/status', 'playing')
    assert coop_net.room['start'] == {'json': '{}'} and coop_net.room['status'] == 'playing'
    coop_net._on_event('put', '/status', 'over')
    assert coop_net.room['status'] == 'over'
    coop_net.reset()


def test_a_beat_plays_the_hosts_keys_before_the_guests_on_their_frames(monkeypatch):
    coop_net.reset()
    coop_net.room['role'] = 'host'
    monkeypatch.setattr(coop_net, 'send_beat', lambda beat, packet: coop_net.beats['h'].__setitem__(beat, packet))
    beats = lockstep.Beats()
    beats.beat = lockstep.DELAY
    coop_net.beats['h'][beats.beat] = {'k': json.dumps([[1, 'UP'], [9, 'LEFT']]), 'len': 4}
    coop_net.beats['g'][beats.beat] = {'k': json.dumps([[1, 'SPACE']])}
    assert beats.ready()
    beats.open()
    assert beats.length == 4
    beats.frame = 1
    assert beats.keys_now() == ['UP', '2:SPACE']  # the host's first, then the guest's
    beats.frame = 3
    assert beats.keys_now() == ['LEFT']  # past the beat's end: its last frame
    beats.frame = 2
    beats.gather(['RIGHT'])
    beats.close(host=True)
    sent = coop_net.beats['h'][lockstep.DELAY * 2]
    assert json.loads(sent['k']) == [[2, 'RIGHT']] and 'len' in sent and 'x' in sent
    coop_net.reset()


def test_the_beat_follows_the_network(monkeypatch):
    monkeypatch.setattr(coop_net, 'round_trip', lambda: None)
    assert lockstep._length_for_network() == lockstep.FIRST_FRAMES
    monkeypatch.setattr(coop_net, 'round_trip', lambda: 0.06)  # 30 ms each way
    assert lockstep._length_for_network() == 3
    monkeypatch.setattr(coop_net, 'round_trip', lambda: 0.2)
    assert lockstep._length_for_network() == 7
    monkeypatch.setattr(coop_net, 'round_trip', lambda: 2.0)
    assert lockstep._length_for_network() == lockstep.MAX_FRAMES


def test_a_lockstep_game_replays_exactly_from_the_hosts_recording(monkeypatch):
    """One side, the other's beats made up here: the recording must replay to the same game."""
    from src.engine import recorder
    from src.sim import runner
    from src.ui import terminal

    monkeypatch.setattr(terminal, 'write_frame', lambda output: None)
    from src.engine import timing

    monkeypatch.setattr(timing.FrameClock, 'wait', lambda self: None)
    coop_net.reset()
    coop_net.room.update(role='host', code='TEST')
    with Simulation(seed=1, key_rate=0):
        state.meta.profile = None
        state.settings.difficulty = 1
        coop_net.room['start'] = lockstep.start_packet(1)
    guest_keys = iter(['LEFT', 'UP', 'SPACE', 'LEFT', 'SPACE', 'UP', 'UP'])

    def send_beat(beat, packet):
        coop_net.beats['h'][beat] = packet
        key = next(guest_keys, None)  # the guest pressed something every beat, at frame 1
        coop_net.beats['g'][beat] = {'k': json.dumps([[1, key]] if key else []), 'x': packet['x']}

    monkeypatch.setattr(coop_net, 'send_beat', send_beat)
    frames = {'n': 0}

    def read_keys(text=False):
        frames['n'] += 1
        if frames['n'] > 1500:
            state.game.game_over = True  # stop after 25 seconds of play
        return ['UP'] if frames['n'] % 20 == 0 else []

    monkeypatch.setattr(lockstep, 'read_keys', read_keys)
    saved = {}
    real_save = recorder.Recorder.save

    def keep(self):
        saved['data'] = json.loads(json.dumps(dict(self.header, times=self.times, keys=self.keys)))
        return real_save(self)

    monkeypatch.setattr(recorder.Recorder, 'save', keep)
    lockstep.run('host')
    played = (state.game.level, int(state.game.score), state.game.miles, list(state.birds.lost))
    data = saved['data']
    assert data['coop'] and any(k.startswith('2:') for _f, keys in data['keys'] for k in keys)
    runner.replay(data)
    assert (state.game.level, int(state.game.score), state.game.miles, list(state.birds.lost)) == played
    coop_net.reset()
