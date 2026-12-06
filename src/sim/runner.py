"""Headless runs: the real game loop driven by a bot, on a virtual clock.

A run plays one whole game the way game.py would (same input handling, same
Session.step, same systems), but:

- time comes from a virtual clock advancing 1/60 s per frame, so a run takes
  as long as the computer needs, not as long as the game lasts;
- nothing is drawn, played or sent: no terminal, no sound, no leaderboard;
- the bot presses the keys.

Runs are deterministic for a given RunConfig.
"""

import copy
import random
import time
from dataclasses import dataclass, field

from src.core import constants, state
from src.engine import clock, input_handler, loop, meta, progression
from src.services import online, sound
from src.sim.bot import PROFILES, Bot, Skill
from src.sim.stats import RunStats

FRAME_DT = 1.0 / 60.0


@dataclass
class RunConfig:
    seed: int = 1
    difficulty: int = 1  # 0=PEACEFUL 1=ADVENTURE 2=SURVIVAL 3=LEGENDARY
    skill: Skill = field(default_factory=lambda: PROFILES['expert'])
    overrides: dict = field(default_factory=dict)  # merged over the configuration
    base_config: dict = None  # replaces config.yml (e.g. hardmode.yml loaded)
    formation: list = None  # starting flock, e.g. ['RED'] * 9
    start_level: int = 1
    max_minutes: float = 240.0  # game time limit
    stop_at_level: int = None  # end the run once this level is reached
    sample_seconds: float = 5.0  # how often the time series are sampled
    profile: dict = None  # meta-progression profile (upgrades bought...); None = a new player


class _VirtualTime:
    def __init__(self, start=1_700_000_000.0):
        self.now = start

    def __call__(self):
        return self.now


def _quiet_services():
    """No sound, no telemetry during simulations. Returns what to give back (_restore_services)."""
    from src.services import save_manager

    before = (sound._backend, online.disabled, save_manager.checkpoints_enabled)
    sound._backend = None
    online.disabled = True  # bot games are never sent
    save_manager.checkpoints_enabled = False
    return before


def _restore_services(before):
    from src.services import save_manager

    sound._backend, online.disabled, save_manager.checkpoints_enabled = before


def run(config):
    """Play one game with the bot and return its RunStats."""
    services = _quiet_services()
    virtual = _VirtualTime()
    real_time = time.time
    time.time = virtual
    try:
        return _play(config, virtual)
    finally:
        time.time = real_time
        _restore_services(services)


def start_game(config, now):
    """Set up a fresh game for ``config`` at time ``now``; returns (bot, session)."""
    overrides = dict(config.overrides)
    if config.formation:
        overrides = constants_merge(overrides, {'birds': {'default_formation': list(config.formation)}})
    constants.configure(config.difficulty, base=config.base_config, overrides=overrides)

    state.meta.profile = copy.deepcopy(config.profile) if config.profile else meta.new_profile()  # lanes
    state.init(config.seed)
    state.settings.difficulty = config.difficulty
    # Settings outlive a game: start every simulated game with the cursor assists off
    state.settings.bounce_on_enter = state.settings.trigger_on_enter = False
    state.settings.power_button = False  # the bot fires powers with UP
    state.settings.tutorial = False  # and reads no tips
    assist = getattr(config.skill, 'assist', 'none')
    state.settings.bounce_on_enter = assist == 'bounce'
    state.settings.trigger_on_enter = assist == 'trigger'
    # Meta progression: the run starts with the upgrades of the given profile
    state.meta.profile = copy.deepcopy(config.profile) if config.profile else meta.new_profile()
    meta.start_run()
    state.ui.show_title = False
    state.ui.menu_stack = []
    state.game.start_time = now
    state.game.last_mile_update = now

    if config.start_level > 1:
        milestones = progression.get_level_milestones()
        state.game.miles = float(milestones[config.start_level - 2]) + 0.01
        progression.update_miles(1e-9)

    return Bot(config.skill, seed=config.seed ^ 0x5EED), loop.Session()


def end_reason(config):
    """Why the game is over, or None while it goes on."""
    if state.game.game_over:
        return 'game over'
    if state.game.miles >= progression.get_level_milestones()[-1]:
        return 'completed'
    if config.stop_at_level and state.game.level >= config.stop_at_level:
        return f'reached level {config.stop_at_level}'
    return None


def _play(config, virtual):
    bot, session = start_game(config, virtual.now)
    stats = RunStats(config, progression.get_level_milestones())

    frames_limit = int(config.max_minutes * 60 / FRAME_DT)
    sample_every = max(1, int(config.sample_seconds / FRAME_DT))
    end = 'time limit'

    with stats.recording():
        for frame in range(frames_limit):
            for key in bot.press():
                input_handler.process_input(key)
            session.step()
            stats.seconds = frame * FRAME_DT

            if frame % sample_every == 0:
                stats.sample(frame * FRAME_DT)
            reason = end_reason(config)
            if reason:
                end = reason
                break
            virtual.now += FRAME_DT

    stats.finish(end, (frame + 1) * FRAME_DT, bot)
    return stats


class _Replayer:
    """Plays the keys of a recording back, frame by frame (stands in for the bot)."""

    def __init__(self, keys):
        self.by_frame = dict(keys)
        self.frame = 0
        self.keys_pressed = 0
        self.counts = {}

    def press(self):
        keys = self.by_frame.get(self.frame, [])
        self.frame += 1
        self.keys_pressed += len(keys)
        return keys


NO_PRESET = -1  # a difficulty index without a preset file (constants.DIFFICULTY_CONFIG_FILES)


def setup_replay(data, virtual):
    """Set the game up as the recording started (on the ``virtual`` clock, already in use as
    time.time); returns (frame times, the keys player, the session to step)."""
    # The recording's configuration already holds its difficulty's preset: applied again it
    # would bring today's preset (the verifier passes no configuration: the version's own)
    constants.configure(NO_PRESET if data.get('config') else data['difficulty'], base=data['config'])
    if data.get('save'):
        # A continued game: start from the game it loaded, as it was when the session began
        from src.services import save_manager

        virtual.now = data['start_time']
        save_manager.apply_save_data(copy.deepcopy(data['save']))
    else:
        state.meta.profile = copy.deepcopy(data['profile'])  # before init: the lanes come from it
        state.init(data['seed'], flock=(data.get('challenge_rules') or {}).get('flock'))
        # ENDLESS and the weekly challenge play by their own rules (src/engine/endless.py, challenge.py)
        state.game.mode = data.get('mode') or 'normal'
        state.game.challenge = data.get('challenge')
        state.game.challenge_rules = copy.deepcopy(data.get('challenge_rules') or {})
        if data.get('coop'):  # CO-OP: the second cursor where it started
            from src.engine import coop

            coop.start()
    state.settings.power_button = False  # recordings older than the setting
    state.settings.tutorial = False  # (and older than the tutorial)
    for key, value in data['settings'].items():
        setattr(state.settings, key, copy.deepcopy(value))
    state.meta.profile = copy.deepcopy(data['profile'])
    meta.start_run()  # the run counters (a continued game has its upgrades already)
    state.ui.show_title = False
    state.ui.menu_stack = []
    times = data['times']
    virtual.now = times[0] if times else data['start_time']
    state.game.start_time = state.game.last_mile_update = data['start_time']
    return times, _Replayer(data['keys']), loop.Session()


def replay(data):
    """Play a recording (src/engine/recorder.py) again, exactly; returns its RunStats.

    The result matches the recorded one when the game code and the
    configuration are the same as when it was recorded.
    """
    services = _quiet_services()
    virtual = _VirtualTime(data['init_time'])
    real_time = time.time
    time.time = virtual
    try:
        times, player, session = setup_replay(data, virtual)
        config = RunConfig(seed=data['seed'], difficulty=data['difficulty'], skill=None)
        stats = RunStats(config, progression.get_level_milestones())
        end = 'end of recording'
        with stats.recording():
            for frame, now in enumerate(times):
                virtual.now = now
                stats.seconds = now - data['start_time']
                for key in player.press():
                    input_handler.process_input(key)
                session.step()
                if frame % int(config.sample_seconds / FRAME_DT) == 0:
                    stats.sample(stats.seconds)
                if state.game.game_over:
                    end = 'game over'
                    break
        stats.finish(end, stats.seconds, player)
        return stats
    finally:
        time.time = real_time
        _restore_services(services)


def constants_merge(base, extra):
    from src.core.config import deep_merge

    return deep_merge(base, extra)


def run_many(configs, jobs=1):
    """Run several games, in parallel processes when jobs > 1."""
    if jobs <= 1:
        return [run(config).summary() for config in configs]
    import multiprocessing

    with multiprocessing.get_context('spawn').Pool(jobs, initializer=_worker_init) as pool:
        return pool.map(_run_summary, configs, chunksize=1)


def _worker_init():
    import os
    import sys
    import tempfile

    # Discoveries and settings are written under HOME: keep them away from the player's
    home = tempfile.mkdtemp(prefix='bvb-sim-')
    os.environ['HOME'] = os.environ['USERPROFILE'] = home
    sys.argv = sys.argv[:1]
    random.seed(0)


def _run_summary(config):
    return run(config).summary()


__all__ = ['RunConfig', 'run', 'run_many', 'clock']
