"""Watching a recorded game (TITLE > REPLAYS).

The recording is played again with the code at hand (src/sim/runner.setup_replay), on its
own clock, and drawn as the game draws itself; only the games of the current replay version
(src/engine/replays.py) come here. Keys while watching:

    LEFT / RIGHT (or - / +)   slower / faster, x0.25 ... x16
    UP                        on to the next level (played fast, not drawn)
    ENTER (X), SPACE          pause
    ESC (B)                   back to REPLAYS

Cards, tips and menus of the recorded game stay on screen a moment, so they can be read.
Watching changes nothing of the player's own: the profile, the settings and the
configuration come back as they were, nothing is saved, sent or counted (``state._replaying``).
"""

import copy
import time

from src.core import constants, state
from src.services import save_manager, sound
from src.ui import framebuffer, render
from src.ui.keyboard import read_keys
from src.ui.layout import HEADER_HEIGHT, TOTAL_WIDTH

SPEEDS = (0.25, 0.5, 1, 2, 4, 8, 16)
HOLD_SECONDS = 0.5  # a frame with a card, a tip or a menu on screen stays this long (at x1)
SKIP_FRAMES = 60 * 60 * 10  # at most this many frames played at once by UP
STATUS = "\033[38;5;250m"
HIGHLIGHT = "\033[38;5;220m"


class _Clock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now


def _level_name(level):
    level = max(1, int(level))
    return f'{(level - 1) // 3 + 1}-{(level - 1) % 3 + 1}'


class Viewer:
    def __init__(self, data, title=''):
        self.data = data
        self.title = title
        self.speed = 1
        self.paused = False
        self.leave = False
        self.frame = 0
        self.credit = 0.0
        self.hold_until = 0.0

    # ------------------------------------------------------------------ keys

    def _faster(self, step):
        i = SPEEDS.index(self.speed)
        self.speed = SPEEDS[max(0, min(len(SPEEDS) - 1, i + step))]

    def handle(self, key):
        if key in ('ESC', 'QUIT', 'q', 'Q', 'b', 'B'):
            self.leave = True
            if key == 'QUIT':
                state.game.quit_requested = True
        elif key in ('RIGHT', '+', '='):
            self._faster(1)
        elif key in ('LEFT', '-', '_'):
            self._faster(-1)
        elif key in ('ENTER', 'PICK', 'SPACE', ' ', 'p', 'P'):
            self.paused = not self.paused
        elif key == 'UP':
            self.skip_level()

    # ------------------------------------------------------------------ playing

    def step(self):
        """One recorded frame; False at the end of the recording."""
        if self.frame >= len(self.times) or state.game.game_over:
            return False
        self.clock.now = self.times[self.frame]
        from src.engine import input_handler

        for key in self.player.press():
            input_handler.process_input(key)
        self.session.step()
        self.frame += 1
        return True

    def skip_level(self):
        level = state.game.level
        for _ in range(SKIP_FRAMES):
            if state.game.level != level or not self.step():
                break
        self.hold_until = 0.0

    def _something_to_read(self):
        return state.choice.active is not None or state.ui.tip is not None or bool(state.ui.menu_stack)

    # ------------------------------------------------------------------ drawing

    def draw_status(self, fb):
        if self.at_end:
            left = f' END OF REPLAY  |  {_level_name(state.game.level)}  |  {int(state.game.score):,} pts'
        else:
            mode = 'PAUSED' if self.paused else f'x{self.speed:g}'
            left = f' REPLAY {self.title}  |  {mode}  |  {_level_name(state.game.level)}'
        right = '←/→ speed  ↑ next level  X pause  B back ' if not self.at_end else 'any key: back '
        # On the line under the header boxes (the window shows no row below the grades)
        text_width = len(left) + 3 + len(right)
        x = max(0, (TOTAL_WIDTH - text_width) // 2)
        y = HEADER_HEIGHT - 1
        fb.put_string(x - 1, y, ' ' * (text_width + 2), STATUS)
        fb.put_string(x, y, left, HIGHLIGHT)
        fb.put_string(x + len(left) + 3, y, right, STATUS)

    # ------------------------------------------------------------------ loop

    def run(self):
        from src.engine.timing import FrameClock
        from src.sim import runner

        self.at_end = False
        self.clock = _Clock(self.data['init_time'])
        real_time = time.time
        time.time = self.clock
        try:
            self.times, self.player, self.session = runner.setup_replay(self.data, self.clock)
            framebuffer.reset_framebuffer()
            render.OVERLAYS[:] = [self.draw_status]
            sound.start_session_music()
            frames = FrameClock()
            while not self.leave:
                for key in read_keys():
                    if self.at_end:
                        self.leave = True
                    else:
                        self.handle(key)
                if not self.paused and not self.at_end and time.perf_counter() >= self.hold_until:
                    self.credit += self.speed
                    while self.credit >= 1:
                        self.credit -= 1
                        if not self.step():
                            self.at_end = True
                            break
                        if self._something_to_read():
                            self.credit = 0.0
                            self.hold_until = time.perf_counter() + HOLD_SECONDS / self.speed
                            break
                render.render_game()
                frames.wait()
        finally:
            time.time = real_time
            render.OVERLAYS.clear()
            sound.stop_music()


def watch(data, title=''):
    """Show a recording, then put the player's own things back as they were."""
    profile = copy.deepcopy(state.meta.profile) if state.meta.profile is not None else None
    state._replaying = True
    try:
        Viewer(data, title).run()
    finally:
        state._replaying = False
        quit_requested = state.game.quit_requested
        state.meta.profile = profile if profile is not None else save_manager.load_profile()
        save_manager.load_default_settings()
        constants.reload_for_difficulty(state.settings.difficulty)
        state.init()
        save_manager.load_default_settings()
        state.meta.profile = profile if profile is not None else save_manager.load_profile()
        state.game.quit_requested = quit_requested
        state.ui.show_title = True
        _pending['reopen'] = True


# A replay chosen in REPLAYS: the title screen closes, the game loop shows it (loop.run_game)
_pending = {}


def request(data, title=''):
    _pending.update(data=data, title=title)
    state.ui.show_title = False


def take():
    """The replay asked for, (data, title), or None."""
    if 'data' not in _pending:
        return None
    return _pending.pop('data'), _pending.pop('title', '')


def back_to_list():
    """True once after a replay: the title screen opens on REPLAYS again."""
    return bool(_pending.pop('reopen', False))
