"""Record real games so they can be replayed exactly (tools/replay.py).

A recording holds what the game needs to run again in the same way: the seed,
the difficulty, the configuration, the settings, the meta-progression profile,
the time of every frame and the keys pressed in it, and the git commit of the
code (``commit``): a replay matches only with that same code.

The play loop shows the game one time per frame: while a frame is processed,
``time.time()`` returns the time the frame started (``FrameTime``), so the
keys, the physics and the timers of one frame all see the same instant, and
the replay can give them that instant again. Pauses and card choices are left
out: the time stands still there and only the frames with keys are kept.

Recordings go to ~/.bvb/recordings/ as gzipped JSON. A game continued from a
save keeps a snapshot of the loaded game (``save``): its replay starts from there.
"""

import copy
import datetime
import gzip
import json
import time
from pathlib import Path

from src.core import constants, state

FORMAT = 1

# Settings that change how the game plays (sound and graphics do not)
GAMEPLAY_SETTINGS = ('bounce_on_enter', 'trigger_on_enter', 'power_button', 'tutorial', 'difficulty', 'key_bindings')


def recordings_dir():
    from src.services.save_manager import SAVE_DIR_NAME

    path = Path.home() / SAVE_DIR_NAME / 'recordings'
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        path = Path.cwd()
    return path


class FrameTime:
    """``time.time`` replacement: the start time of the current frame.

    While the game is held (paused, or a card choice on screen) the time stands
    still: the wall time spent there is left out, so a recording holds no pauses.
    """

    def __init__(self, real=time.time):
        self.real = real
        self.held_total = 0.0  # wall seconds spent held
        self.now = real()
        self._last_real = self.now

    def tick(self, held=False):
        real = self.real()
        if held:
            self.held_total += real - self._last_real
        else:
            self.now = real - self.held_total
        self._last_real = real
        return self.now

    def __call__(self):
        return self.now


class Recorder:
    """Collects one session: header at the start, one entry per frame."""

    def __init__(self, init_time, start_time, profile):
        self.fresh = state.game.frame_count == 0 and state.game.miles == 0
        self.header = {
            'format': FORMAT,
            'version': _version(),
            'replay': _replay_version(),  # which code can replay it (src/engine/replays.py)
            'commit': code_commit(),
            'date': datetime.datetime.now().isoformat(timespec='seconds'),
            'seed': state.game_seed,
            'mode': getattr(state.game, 'mode', 'normal'),  # ENDLESS games have leaderboards of their own
            'challenge': getattr(state.game, 'challenge', None),  # and the weekly challenge's
            'challenge_rules': copy.deepcopy(getattr(state.game, 'challenge_rules', None) or {}),
            'coop': bool(getattr(state.coop, 'active', False)),  # two players (their keys: '2:...')
            'difficulty': state.settings.difficulty,
            'settings': {k: copy.deepcopy(getattr(state.settings, k)) for k in GAMEPLAY_SETTINGS},
            'profile': copy.deepcopy(profile),
            'config': _config_with_flags(),
            'init_time': init_time,
            'start_time': start_time,
        }
        if not self.fresh:
            from src.services import save_manager

            self.header['save'] = save_manager.snapshot()
        self.times = []  # time of every frame
        self.keys = []  # [frame, [keys]] for the frames with keys

    def frame(self, now, keys, held=False):
        """One frame. A held frame without keys changes nothing in the game: not kept."""
        if held and not keys:
            return
        if keys:
            self.keys.append([len(self.times), list(keys)])
        self.times.append(now)

    def save(self):
        """Write the recording; returns its path (None if nothing to save)."""
        if not self.times:
            return None
        game = state.game
        data = dict(self.header)
        data['result'] = {
            'frames': len(self.times),
            'level': game.level,
            'score': int(game.score),
            'miles': game.miles,
            'lives_left': game.lives,
            'game_over': bool(game.game_over),
        }
        # The mode it ends in (a normal game may go on in ENDLESS): its leaderboards
        data['final_mode'] = getattr(state.game, 'mode', 'normal')
        data['times'] = self.times  # exact floats: JSON keeps them bit for bit
        data['keys'] = self.keys
        stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
        path = recordings_dir() / f'{stamp}-seed{self.header["seed"]}-L{game.level}.json.gz'
        try:
            with gzip.open(path, 'wt', encoding='utf-8') as f:
                json.dump(data, f, separators=(',', ':'))
        except OSError:
            return None
        return path


def load(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        data = json.load(f)
    if data.get('format') != FORMAT:
        raise ValueError(f'{path}: unknown recording format {data.get("format")}')
    return data


def code_commit():
    """The git commit of the code being played ('+' when it has local changes), None outside git.

    A replay needs the very same code: tools/replay.py shows it to check out.
    """
    import subprocess

    root = Path(__file__).resolve().parents[2]
    try:
        commit = subprocess.run(
            ['git', 'rev-parse', 'HEAD'], cwd=root, capture_output=True, text=True, timeout=2, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ['git', 'status', '--porcelain', '--untracked-files=no'],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return commit + ('+' if dirty else '') if commit else None


def _replay_version():
    from src.engine import replays

    return replays.REPLAY_VERSION


def _version():
    try:
        from src import __version__

        return __version__
    except ImportError:
        return '?'


def _config_with_flags():
    """The game's configuration with every feature flag resolved for this build's channel
    (src/core/features.py), so a replay plays it with the same flags in any channel."""
    from src.core import features

    config = copy.deepcopy(constants.config)
    flags = features.resolved()
    if flags or 'features' in config:
        config['features'] = flags
    return config
