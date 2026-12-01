"""CO-OP online, through Firebase's Realtime Database (src/services/rtdb.py): the network side
of the lockstep (src/engine/lockstep.py).

A room is ``rooms/<CODE>`` (four letters): the host creates it, the guest joins it with the
code (database.rules.json lets only the two of them read it, and each write only its part):

- ``host``, ``guest``: the two players; ``version``: the host's (the guest's must match);
- ``status``: waiting, playing, over; ``start``: what the host started (seed, difficulty,
  its upgrades and settings: both games begin identical);
- ``h/<beat>``, ``g/<beat>``: each player's keys of a beat (and the host's: the beat's length),
  a checksum of the game; written by that player only.

Both players run the very same game; a beat starts only when both players' keys of it are
here. Each side listens to the whole room: the other's beats arrive, and its own come back
too, which times the round trip (the host sets the beats' length from it).
"""

import contextlib
import random
import threading
import time

LETTERS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'  # no I, O: never misread
# What two games must share to play together: the gameplay (src/engine/replays.py) and how
# co-op handles the keys. Raise PROTOCOL when the co-op rules change (the second cursor's keys,
# the menus, the beats): builds that differ only in what does not touch the game still meet.
PROTOCOL = 1


def compatibility():
    from src.engine import replays

    return f'game {replays.REPLAY_VERSION} co-op {PROTOCOL}'


room = {
    'code': None,
    'role': None,  # 'host' or 'guest'
    'guest_here': False,
    'status': None,  # 'creating', 'joining', 'waiting', 'playing', 'over'
    'start': None,  # what the host started
    'error': None,
    'version': None,
}
beats = {'h': {}, 'g': {}}  # side -> {beat: packet}
_sent_at = {}  # our beat -> when we wrote it (its echo times the round trip)
round_trips = []  # seconds, the latest last
_streams = []
_writer = {'w': None}
_outbox = {'queue': None}


def _w():
    from src.services import rtdb

    if _writer['w'] is None:
        _writer['w'] = rtdb.Writer()
    return _writer['w']


def _uid():
    from src.services import online

    online.id_token()  # signs in (anonymously) the first time
    return online.account()['uid']


def side():
    """Our side's key in the room: 'h' for the host, 'g' for the guest."""
    return 'h' if room['role'] == 'host' else 'g'


def reset():
    for stream in _streams:
        stream.stop()
    _streams.clear()
    beats['h'].clear()
    beats['g'].clear()
    _sent_at.clear()
    round_trips.clear()
    _guest_rtt['value'] = None
    _outbox['queue'] = None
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
        _w().put(f'rooms/{code}/version', compatibility())
        _w().put(f'rooms/{code}/status', 'waiting')
        room.update(code=code, status='waiting', error=None)
        _listen(code)
        return
    room['error'] = 'could not make a room'


def start(start_packet):
    """The host starts: the guest gets what both games begin from."""
    room.update(status='playing', start=start_packet)
    code = room['code']

    def tell():
        _w().put(f'rooms/{code}/start', start_packet)
        _w().put(f'rooms/{code}/status', 'playing')

    _in_background(tell)


def finish():
    """The game is over (or left): the other is told (by the host), the room is left."""
    code, role = room['code'], room['role']
    if not code:
        return
    room['status'] = 'over'
    if role == 'host':
        with contextlib.suppress(Exception):  # offline: the other stops hearing from us all the same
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
    if version != compatibility():
        room.update(status=None, error='the host has another version: update both')
        return
    room.update(status='waiting', error=None)
    _listen(code)


# --------------------------------------------------------------------------- the beats


def send_beat(beat, packet):
    """Our packet of a beat: kept at once (we never wait for our own), written in the background."""
    import queue

    beats[side()][beat] = packet
    if _outbox['queue'] is None:
        _outbox['queue'] = queue.Queue()
        code, q = room['code'], _outbox['queue']

        def run():
            from src.services import rtdb

            writer = rtdb.Writer()
            while room['code'] == code:
                try:
                    number, body = q.get(timeout=0.5)
                except queue.Empty:
                    continue
                try:
                    _sent_at[number] = time.monotonic()
                    writer.put(f'rooms/{code}/{side()}/{number}', body)
                except Exception as error:
                    room['error'] = _reason(error)
            writer.close()

        threading.Thread(target=run, daemon=True).start()
    _outbox['queue'].put((beat, packet))


_guest_rtt = {'value': None}


def guest_round_trip():
    """The guest's round trip, as its packets say (the host takes the slower of the two)."""
    return _guest_rtt['value']


def have(beat):
    """Both packets of ``beat`` are here."""
    return beat in beats['h'] and beat in beats['g']


def round_trip():
    """The recent round trip to the database (median of the last ones), seconds; None yet."""
    if not round_trips:
        return None
    recent = sorted(round_trips[-15:])
    return recent[len(recent) // 2]


# --------------------------------------------------------------------------- the room's events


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
    elif name in ('h', 'g') and data is not None:
        if len(parts) == 1:  # several beats at once (a list when the keys are 0, 1, 2...)
            items = data.items() if isinstance(data, dict) else enumerate(data)
            for number, packet in items:
                if packet is not None:
                    _beat(name, int(number), packet)
        else:
            _beat(name, int(parts[1]), data)


def _beat(name, number, packet):
    if isinstance(packet, dict) and packet.get('bye'):
        room['status'] = 'over'  # the other player left: the game ends here too
        return
    if isinstance(packet, dict) and packet.get('rtt') is not None:
        _guest_rtt['value'] = float(packet['rtt'])
    if name == side():
        sent = _sent_at.pop(number, None)
        if sent is not None:  # our own beat back: the round trip
            round_trips.append(time.monotonic() - sent)
            del round_trips[:-60]
        return
    beats[name][number] = packet
