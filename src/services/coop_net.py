"""CO-OP online, through Firebase's Realtime Database (src/services/rtdb.py).

A room is ``rooms/<CODE>`` (four letters): the host creates it, the guest joins it with the
code (database.rules.json lets only the two of them read it, and each write only their
part). Then:

- the host plays the only real game (src/engine/loop.py), with no delay at all;
- the guest sends its keys to ``rooms/<CODE>/cmd`` (one child each, time-ordered): the host
  reads them as the second player's (``2:UP``...: src/engine/coop.py), records them and
  applies them on the tick they arrive (UP acts on the bird in the guest's lane then:
  bounce, power, or nothing; swaps in the order they come);
- the host sends the game's state to ``rooms/<CODE>/state`` SNAPSHOTS_PER_SECOND times a
  second (the save data, compressed: about 2 KB); the guest draws it, its own cursor moved
  at once on its screen (run_guest).

The host's recording holds both players' keys: a co-op game is verified like any other.
"""

import base64
import collections
import contextlib
import json
import random
import threading
import time
import zlib

from src import __version__
from src.core import state

LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'  # no I, O: never misread
SNAPSHOTS_PER_SECOND = 10
GUEST_KEYS = ('LEFT', 'RIGHT', 'UP', 'DOWN', 'SPACE', 'ENTER', 'POWER', 'r', 's', 'p', 'P', 'ESC')

room = {
    'code': None,
    'role': None,  # 'host' or 'guest'
    'guest_here': False,
    'status': None,  # 'waiting', 'playing', 'over'
    'start': None,  # what the host started: {seed, difficulty}
    'error': None,
    'version': None,
}
_commands = collections.deque()  # the guest's keys, for the host
_latest = {'snapshot': None, 'at': 0.0}  # the last state the guest received
_sender = {'snapshot': None}
_streams = []
_writer = {'w': None}


def _w():
    from src.services import rtdb

    if _writer['w'] is None:
        _writer['w'] = rtdb.Writer()
    return _writer['w']


def _uid():
    from src.services import online

    online.id_token()  # signs in (anonymously) the first time
    return online.account()['uid']


def reset():
    for stream in _streams:
        stream.stop()
    _streams.clear()
    _commands.clear()
    _latest.update(snapshot=None, at=0.0, n=0)
    _sender['snapshot'] = None
    _sender['running'] = False
    room.update(code=None, role=None, guest_here=False, status=None, start=None, error=None, version=None)


def _in_background(work, *args):
    """Network calls never hold the game: they run in a thread and leave their error in room."""

    def run():
        try:
            work(*args)
        except Exception as error:  # offline, refused...
            room['error'] = _reason(error)

    threading.Thread(target=run, daemon=True).start()


def _reason(error):
    code = getattr(error, 'code', None)
    if code in (401, 403):
        return 'no such room, or it is full'
    return f'{type(error).__name__}'[:40]


# --------------------------------------------------------------------------- the host


def create():
    """CO-OP > ONLINE > CREATE: a new room (its code in room['code'] once made)."""
    reset()
    room.update(role='host', status='creating')
    _in_background(_create)


def _create():
    uid = _uid()
    for _ in range(5):
        code = ''.join(random.SystemRandom().choice(LETTERS) for _ in range(4))
        try:
            _w().put(f'rooms/{code}/host', uid)
        except Exception as error:
            if getattr(error, 'code', None) in (401, 403):
                continue  # taken: another code
            raise
        _w().put(f'rooms/{code}/version', __version__)
        _w().put(f'rooms/{code}/status', 'waiting')
        room.update(code=code, status='waiting', error=None)
        _listen(code)
        return
    room['error'] = 'could not make a room'


def start_game(difficulty):
    """The host starts the co-op game: the guest follows (its seed and difficulty)."""
    room['status'] = 'playing'
    room['start'] = {'seed': int(state.game_seed), 'difficulty': int(difficulty)}
    code = room['code']

    def tell():
        _w().put(f'rooms/{code}/start', room['start'])
        _w().put(f'rooms/{code}/status', 'playing')

    _in_background(tell)


def pending_keys():
    """The guest's keys arrived since the last frame, as the second player's (host)."""
    from src.engine import coop

    keys = []
    while _commands:
        keys.append(coop.PREFIX + _commands.popleft())
    return keys


def offer_state(frame):
    """Every few frames the host hands the game's state to the sender (the latest only)."""
    if frame % max(1, 60 // SNAPSHOTS_PER_SECOND):
        return
    _sender['seq'] = _sender.get('seq', 0) + 1
    _sender['snapshot'] = {'n': _sender['seq'], 's': pack_state()}  # numbered: two may cross
    if not _sender.get('running'):
        _sender_start()


SENDERS = 2  # connections sending the state side by side: one waits for its answer, the other sends


def _sender_start():
    from src.services import rtdb

    lock = threading.Lock()

    def run():
        code, writer = room['code'], rtdb.Writer()
        while room['role'] == 'host' and room['status'] == 'playing':
            with lock:
                snapshot, _sender['snapshot'] = _sender['snapshot'], None
            if snapshot is not None:
                try:
                    writer.put(f'rooms/{code}/state', snapshot)
                except Exception as error:
                    room['error'] = _reason(error)
            time.sleep(0.005)
        writer.close()

    _sender['running'] = True
    for _ in range(SENDERS):
        threading.Thread(target=run, daemon=True).start()


def finish():
    """The host's game is over: the guest is told, the room goes."""
    if room['role'] != 'host' or not room['code']:
        return
    code = room['code']
    room['status'] = 'over'
    _sender['running'] = False
    with contextlib.suppress(Exception):  # offline: the guest sees the host's state stop
        _w().put(f'rooms/{code}/status', 'over')
    reset()


def leave():
    """Out of the room screens before a game: the host's room goes; the guest just leaves."""
    code, role = room['code'], room['role']
    reset()
    if role == 'host' and code:
        _in_background(lambda: _w().delete(f'rooms/{code}'))


# --------------------------------------------------------------------------- the guest


def join(code):
    """CO-OP > ONLINE > JOIN with a code."""
    reset()
    code = ''.join(ch for ch in str(code).upper() if ch in LETTERS)[:4]
    room.update(role='guest', code=code, status='joining')
    _in_background(_join, code)


def _join(code):
    _w().put(f'rooms/{code}/guest', _uid())
    version = _w().get(f'rooms/{code}/version')
    room['version'] = version
    if version != __version__:
        room.update(status=None, error=f'the host has {version}, you {__version__}')
        return
    room.update(status='waiting', error=None)
    _listen(code)


def send_key(key):
    """A key of the guest, to the host (in the background, in order)."""
    code = room['code']
    _in_background(lambda: _w().post(f'rooms/{code}/cmd', {'k': key}))


# --------------------------------------------------------------------------- both


def _listen(code):
    from src.services import rtdb

    _streams.append(rtdb.Stream(f'rooms/{code}', _on_event))


def _on_event(kind, path, data):
    """A change in the room (both sides listen to all of it, each takes its part)."""
    parts = [p for p in path.split('/') if p]
    if not parts:  # the whole room at once (the first event)
        for name, value in (data or {}).items():
            _on_event('put', f'/{name}', value)
        return
    name = parts[0]
    if name == 'guest':
        room['guest_here'] = bool(data)
    elif name == 'status' and room['role'] == 'guest':
        room['status'] = data
    elif name == 'start' and room['role'] == 'guest':
        room['start'] = data
    elif name == 'state' and room['role'] == 'guest' and isinstance(data, dict) and data.get('s'):
        if int(data.get('n', 0)) > _latest.get('n', 0):  # an older one overtaken on the way: dropped
            _latest.update(snapshot=data['s'], n=int(data.get('n', 0)), at=time.monotonic())
    elif name == 'cmd' and room['role'] == 'host' and data:
        if len(parts) == 1 and isinstance(data, dict):  # several at once
            for key_id in sorted(data):
                _queue((data[key_id] or {}).get('k'))
        else:
            _queue((data or {}).get('k') if isinstance(data, dict) else None)


def _queue(key):
    if key in GUEST_KEYS:
        _commands.append(key)


# --------------------------------------------------------------------------- the state


def pack_state():
    """The game's state as the guest needs it to draw (the save data, compressed, base64)."""
    from src.services import save_manager

    data = save_manager.snapshot()
    data.pop('random_state', None)  # the guest draws, it does not play
    data['game']['paused'] = bool(state.game.paused)
    from src.services import sound

    data['sfx'], sound.heard[:] = list(sound.heard), []  # what the host heard since: the guest plays it
    raw = json.dumps(data, separators=(',', ':')).encode()
    return base64.b64encode(zlib.compress(raw, 6)).decode('ascii')


def unpack_state(text):
    return json.loads(zlib.decompress(base64.b64decode(text)))
