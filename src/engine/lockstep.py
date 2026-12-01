"""CO-OP online: both players run the very same game, in beats (lockstep).

The game is deterministic (the replays and the verifier rest on it): the same start and the
same keys on the same frames give the same game. So the two players exchange only their
keys, a beat at a time (src/services/coop_net.py), and each runs the whole game:

- the game's time goes in fixed steps (FRAME_DT a frame; standing still while the game is
  held: paused, a card choice), not with the computer's clock;
- a beat is a few frames. The keys a player presses during beat ``k`` play on beat
  ``k + DELAY``, at the same frame of the beat: the packet of beat k is written at the end of
  beat k, and the other player needs it only when beat k + DELAY starts;
- a beat starts only when both players' keys of it are here; else the game waits (both
  games wait the same way: nobody misses anything, it stutters at worst). After WAIT_NOTICE
  seconds it says so; after GIVE_UP the game ends for both;
- the beat's length follows the network: the host measures the round trip (its own packets
  coming back) and sets the length of beat k + DELAY in its packet of beat k: a frame more
  than the one-way trip, between MIN_FRAMES and MAX_FRAMES;
- on the same frame the host's keys play before the guest's (``2:``-keys: the second
  player's cursor, src/engine/coop.py);
- both packets carry a checksum of the game at the end of their beat: if the two games ever
  differ, it shows (``desync``).

The host's recording holds both players' keys on the frames they played: a co-op game is
verified like any other. The guest plays with the host's upgrades and settings (both games
must start identical) and changes nothing of its own (profile, feathers, saves).
"""

import copy
import json
import math
import time
import zlib

from src.core import constants, state
from src.engine import coop, input_handler, meta, recorder
from src.services import coop_net, save_manager, sound
from src.ui import framebuffer, render
from src.ui.keyboard import read_keys
from src.ui.layout import HEADER_HEIGHT, TOTAL_WIDTH

FRAME_DT = 1.0 / 60.0
DELAY = 2  # beats between a key and the beat it plays on
MIN_FRAMES, MAX_FRAMES, FIRST_FRAMES = 3, 9, 4  # a beat: 50 to 150 ms (the first ones 67 ms)
MARGIN = 0.015  # seconds on top of the one-way trip
WAIT_NOTICE = 1.5
GIVE_UP = 15.0
START_TIME = 1_800_000_000.0  # the games' clock starts here, on both sides
AUTOSAVE_SECONDS = 30
STATUS = "\033[38;5;250m"
WARN = "\033[38;5;214m"

_pending = {'role': None}


# --------------------------------------------------------------------------- starting


def start_packet(difficulty, under_way=False):
    """What the host sends the guest: everything both games start from (``under_way``: the
    host's game as it is now, a friend invited in the middle of it)."""
    profile = copy.deepcopy(state.meta.profile or meta.new_profile())
    settings = {k: copy.deepcopy(getattr(state.settings, k)) for k in recorder.GAMEPLAY_SETTINGS}
    settings['difficulty'] = int(difficulty)
    settings['tutorial'] = False  # no tips in online co-op: both games hold on the same frames
    seed = int(time.time() * 1000) % (2**32)
    # As text: the database drops empty lists and maps, the games need them exactly
    return {
        'json': json.dumps(
            {
                'seed': seed,
                'difficulty': int(difficulty),
                'profile': profile,
                'settings': settings,
                'version': _version(),
                'save': save_manager.snapshot() if under_way else None,
            }
        )
    }


def _version():
    from src import __version__

    return __version__


def request(role):
    """Start the lockstep game as 'host' or 'guest' (from the room screens, or the pause menu)."""
    _pending['role'] = role
    state.ui.show_title = False


def handing_over():
    """A game under way goes online (pause menu > INVITE ONLINE): its session ends, the
    lockstep takes it from here."""
    return _pending['role'] == 'host'


def pending():
    role, _pending['role'] = _pending['role'], None
    return role


def _set_up(start):
    """Both sides: the same game, from the same start."""
    constants.reload_for_difficulty(start['difficulty'])
    state.meta.profile = copy.deepcopy(start['profile'])
    if start.get('save'):
        save_manager.apply_save_data(copy.deepcopy(start['save']))  # the host's game, as it is
    else:
        state.init(start['seed'])
    save_manager.load_default_settings()
    for key, value in start['settings'].items():
        setattr(state.settings, key, copy.deepcopy(value))
    coop.start(online=coop_net.room['role'], joining=bool(start.get('save')))
    state.ui.show_title = False
    state.ui.menu_stack = []


# --------------------------------------------------------------------------- the beats


class Beats:
    """Which beat, which frame of it, its length, the keys due on it."""

    def __init__(self):
        self.beat = 0
        self.frame = 0
        self.length = FIRST_FRAMES
        self.lengths = {}  # beat -> frames (the host's packets say)
        self.due = {}  # beat -> {frame: [keys]}
        self.mine = {}  # beat it plays on -> [[frame, key]] (ours, gathering)

    def length_of(self, beat):
        return self.lengths.get(beat, FIRST_FRAMES)

    def ready(self):
        """May this beat start? (both packets here; the first beats need none)"""
        return self.beat < DELAY or coop_net.have(self.beat)

    def open(self):
        """The beat starts: its length and its keys, the host's before the guest's."""
        if self.beat < DELAY:
            self.length, self.due[self.beat] = FIRST_FRAMES, {}
            return
        host, guest = coop_net.beats['h'][self.beat], coop_net.beats['g'][self.beat]
        self.length = int(host.get('len', FIRST_FRAMES))
        due = {}
        for packet, prefix in ((host, ''), (guest, coop.PREFIX)):
            for frame, key in json.loads(packet.get('k') or '[]'):
                due.setdefault(min(int(frame), self.length - 1), []).append(prefix + key)
        self.due[self.beat] = due
        self._check(host, guest)

    def keys_now(self):
        return self.due.get(self.beat, {}).get(self.frame, [])

    def gather(self, keys):
        """Our keys of this frame: they play on beat + DELAY, at this frame of it."""
        for key in keys:
            self.mine.setdefault(self.beat + DELAY, []).append([self.frame, key])

    def close(self, host):
        """The beat is over: our packet for beat + DELAY (the host: with its length)."""
        target = self.beat + DELAY
        packet = {'k': json.dumps(self.mine.pop(target, [])), 'x': checksum()}
        rtt = coop_net.round_trip()
        if host:
            packet['len'] = _length_for_network()
        elif rtt is not None:
            packet['rtt'] = round(rtt, 3)  # the host sets the beats for the slower of the two
        coop_net.send_beat(target, packet)
        self.due.pop(self.beat, None)
        self.beat += 1
        self.frame = 0

    def _check(self, host, guest):
        if host.get('x') and guest.get('x') and host['x'] != guest['x']:
            state.coop.desync = True


def _length_for_network():
    """Frames of a beat for the slower round trip (the host's, the guest's it reports): one-way
    trip + a margin."""
    trips = [t for t in (coop_net.round_trip(), coop_net.guest_round_trip()) if t is not None]
    rtt = max(trips) if trips else None
    if rtt is None:
        return FIRST_FRAMES
    return max(MIN_FRAMES, min(MAX_FRAMES, math.ceil((rtt / 2 + MARGIN) / FRAME_DT)))


def checksum():
    """A short fingerprint of the game (the two must match beat after beat)."""
    birds = state.birds
    values = (
        int(state.game.score),
        round(state.game.miles, 4),
        tuple(birds.y),
        tuple(birds.lost),
        tuple(birds.random_lanes),
        len(state.enemies.bats),
        state.game.lives,
        state.player.lane,  # both cursors: a key lost on one side shows at once
        state.coop.p2.lane,
    )
    return format(zlib.crc32(repr(values).encode()), '08x')  # the same on both machines (not hash())


# --------------------------------------------------------------------------- the game


def _solo_frame(virtual, record, session, keys):
    """A frame of the host alone: its keys play at once."""
    held = state.game.paused or state.choice.active is not None or state.ui.tip is not None
    if not held:
        virtual.now += FRAME_DT
    record.frame(virtual.now, keys, held)
    for key in keys:
        input_handler.process_input(key)
    session.step()


class _Clock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now


def run(role):
    """Play the co-op game of the room (both sides); returns how it ended: 'over', 'left', 'lost'."""
    from src.engine.loop import KeyGuard, Session, _discover_current_birds
    from src.engine.timing import FrameClock

    start = json.loads(coop_net.room['start']['json'])
    own_profile = copy.deepcopy(state.meta.profile) if state.meta.profile is not None else None
    real_time = time.time
    virtual = _Clock(START_TIME)
    time.time = virtual
    host = role == 'host'
    ended = 'over'
    try:
        _set_up(start)
        init_time = state.game.start_time
        profile = copy.deepcopy(state.meta.profile)
        meta.start_run()
        state.game.start_time = state.game.last_mile_update = virtual.now
        record = recorder.Recorder(init_time, state.game.start_time, profile)
        _discover_current_birds()
        sound.start_session_music()
        framebuffer.reset_framebuffer()
        render.OVERLAYS[:] = [_draw_status]
        session, frames, guard, beats = Session(), FrameClock(), KeyGuard(), Beats()
        waiting_since = None
        opened = False
        solo = False  # the host, after the guest left: alone, no beats, no delay
        leave = []
        last_save = real_time()
        while not state.game.game_over:
            own = guard.filter(read_keys())
            if 'QUIT' in own:
                state.game.quit_requested = True
                ended = 'left'
                if not solo:
                    coop_net.send_beat(beats.beat + DELAY, {'bye': 1})  # the other stops at once
                break
            if solo:
                _solo_frame(virtual, record, session, leave + own)
                leave = []
                render.render_game()
                frames.wait()
                continue
            beats.gather(own)  # as pressed: the guest's become the second cursor's when they play
            if not opened:
                if not beats.ready():
                    waiting_since = waiting_since or real_time()
                    _status['waiting'] = real_time() - waiting_since
                    gone = coop_net.room['status'] == 'over' or coop_net.room['error']
                    if _status['waiting'] > GIVE_UP or gone:
                        if not host:
                            ended = 'lost'  # the host's game: without it, back to the title
                            break
                        # The guest is gone: the host goes on alone (unranked), as if it had left;
                        # a key of its own, recorded, so the replay does the same on this frame
                        _status['waiting'] = 0.0
                        leave = [coop.PREFIX + 'LEAVE']  # played (and recorded) on the next frame
                        solo = True
                        coop_net.finish()
                        continue
                    render.render_game()
                    frames.wait()
                    continue
                waiting_since, _status['waiting'] = None, 0.0
                beats.open()
                opened = True
            held = state.game.paused or state.choice.active is not None or state.ui.tip is not None
            if not held:
                virtual.now += FRAME_DT
            keys = beats.keys_now()
            record.frame(virtual.now, keys, held)
            for key in keys:
                input_handler.process_input(key)
            session.step()
            beats.frame += 1
            if beats.frame >= beats.length:
                beats.close(host)
                opened = False
            if host and not state.game.paused and real_time() - last_save >= AUTOSAVE_SECONDS:
                save_manager.save_game(0)  # the host keeps the game, as any other (CONTINUE: alone)
                last_save = real_time()
            if not state.coop.active:  # the guest chose MAIN MENU (a key: on both games)
                if not host:
                    ended = 'left'
                    break
                solo = True
                coop_net.finish()  # the room is done; the game is not
            render.render_game()
            frames.wait()
    finally:
        time.time = real_time
        render.OVERLAYS.clear()
        sound.stop_music()
        if host:
            meta.end_run()  # the host's run pays its feathers, as any other
            state.ui.last_recording = record.save() if 'record' in locals() else None
        coop_net.finish()
        if not host:
            # The guest played with the host's upgrades: its own profile comes back untouched
            state.meta.profile = own_profile if own_profile is not None else save_manager.load_profile()
            quit_requested = state.game.quit_requested
            state.init()
            save_manager.load_default_settings()
            state.game.quit_requested = quit_requested
            state.ui.show_title = True
    return ended


# --------------------------------------------------------------------------- drawing

_status = {'waiting': 0.0}


def _draw_status(fb):
    """On the line under the header: the room, the beat's length, a wait, a desync."""
    rtt = coop_net.round_trip()
    text = f" CO-OP {coop_net.room['code'] or ''}"
    if rtt is not None:
        text += f'  |  net {rtt * 1000:.0f} ms'
    color = STATUS
    if _status['waiting'] > WAIT_NOTICE:
        text += f"  |  waiting for the other player... {_status['waiting']:.0f}s"
        color = WARN
    if getattr(state.coop, 'desync', False):
        text += '  |  desync!'
        color = WARN
    text += ' '
    fb.put_string(max(0, (TOTAL_WIDTH - len(text)) // 2), HEADER_HEIGHT - 1, text, color)
