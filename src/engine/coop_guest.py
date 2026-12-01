"""CO-OP online, the guest's side: the host's game drawn here, the guest's keys sent there.

The guest plays nothing itself: it draws the last state the host sent
(src/services/coop_net.py), with its own cursor (the second, pink one) moved at once on
its screen, and sends every key to the host, who applies it. ESC (B) leaves; the host's
game over ends it too.
"""

import time

from src.core import constants, state
from src.services import coop_net, save_manager, sound
from src.ui import framebuffer, render
from src.ui.keyboard import read_keys
from src.ui.layout import HEADER_HEIGHT, TOTAL_WIDTH

_pending = {'go': False}
STALE_SECONDS = 3.0  # no state from the host this long: "waiting for the host"
STATUS = "\033[38;5;250m"


def request():
    """The host started: leave the title screen for the game (loop.run_game)."""
    _pending['go'] = True
    state.ui.show_title = False


def pending():
    go, _pending['go'] = _pending['go'], False
    return go


def _apply(snapshot):
    """Draw the host's state: its game in our namespaces, our cursor where we have it."""
    lane, selected = state.coop.p2.lane, state.coop.p2.selected_lane
    before = (state.game.level_group, state.game.speed)
    data = coop_net.unpack_state(snapshot)
    save_manager.apply_save_data(data)
    state.game.paused = bool(data.get('game', {}).get('paused'))
    state.coop.active = True
    state.coop.online = 'guest'
    state.coop.p2.lane, state.coop.p2.selected_lane = lane, selected
    state.ui.show_title = False
    # What the host heard, heard here (each effect once a state), and the music following its game
    for name in dict.fromkeys(data.get('sfx') or []):
        sound.play_sfx(name)
    sound.follow_game(before)


def _predict(key):
    """Our cursor moves at once (the host moves it too when the key gets there)."""
    p2 = state.coop.p2
    if key == 'LEFT':
        p2.lane = max(0, p2.lane - 1)
    elif key == 'RIGHT':
        p2.lane = min(constants.layout.num_lanes - 1, p2.lane + 1)


def _draw_status(fb):
    room = coop_net.room
    late = time.monotonic() - coop_net._latest['at'] > STALE_SECONDS
    text = f" CO-OP {room['code']}  |  you: pink cursor  |  B / ESC leave "
    if late:
        text += '|  waiting for the host... '
    x = max(0, (TOTAL_WIDTH - len(text)) // 2)
    fb.put_string(x, HEADER_HEIGHT - 1, text, STATUS)


def run():
    """The guest's loop, until the host's game is over or the guest leaves."""
    from src.engine.timing import FrameClock

    state.coop.p2.lane = max(0, constants.layout.num_lanes - 3)
    framebuffer.reset_framebuffer()
    render.OVERLAYS[:] = [_draw_status]
    sound.start_session_music()
    clock = FrameClock()
    applied = None
    try:
        while not state.game.quit_requested:
            for key in read_keys():
                if key == 'QUIT':
                    state.game.quit_requested = True
                elif key == 'ESC' and state.choice.active is None and not state.game.paused:
                    return
                elif key in coop_net.GUEST_KEYS:
                    _predict(key)
                    coop_net.send_key(key)
            snapshot = coop_net._latest['snapshot']
            if snapshot is not None and snapshot is not applied:
                _apply(snapshot)
                applied = snapshot
            if coop_net.room['status'] == 'over':
                return
            render.render_game()
            clock.wait()
    finally:
        render.OVERLAYS.clear()
        sound.stop_music()
        coop_net.reset()
        quit_requested = state.game.quit_requested
        state.init()
        save_manager.load_default_settings()
        state.meta.profile = save_manager.load_profile()
        state.game.quit_requested = quit_requested
        state.ui.show_title = True
