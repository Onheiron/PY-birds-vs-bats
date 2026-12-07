"""Game loops: title screen and play session.

The loop renders at a fixed 60 FPS so input stays responsive, while physics
and game logic advance every N frames, N shrinking as the gear goes up.
"""

import copy
import time

from src.core import state
from src.engine import (
    clock,
    coop,
    events,
    input_handler,
    lockstep,
    menus,
    meta,
    progression,
    recorder,
    replay_view,
    systems,
    tutorial,
)
from src.engine.timing import FrameClock, frames_per_update
from src.entities.bird_types import get_bird_type_by_color
from src.services import analytics, coop_net, save_manager, sound
from src.ui import game_over, render
from src.ui.keyboard import read_keys
from src.ui.layers.title import render_title_screen

# Seconds between automatic saves to slot 0
AUTOSAVE_INTERVAL = 60

# Side effects that react to game events
sound.subscribe()
meta.subscribe()
tutorial.subscribe()
coop.subscribe()
analytics.subscribe()
_started = {'app': False}


class Session:
    """Advances the simulation of one play session, frame by frame."""

    def __init__(self):
        self.frame = 0

    def step(self):
        """Advance one render frame: miles always, physics/logic every N frames."""
        game = state.game
        now = time.time()
        sound.follow_pause(game.paused)  # the music holds while paused

        if game.paused or state.choice.active is not None or state.ui.tip is not None:
            # Neither miles nor game time advance while paused or choosing a card
            if game.last_mile_update is not None:
                clock.hold(now - game.last_mile_update)
            game.last_mile_update = now
            return

        # Miles depend on real time and current gear
        if game.last_mile_update is not None:
            if progression.update_miles(now - game.last_mile_update):
                events.emit('level_up', level=game.level)
        game.last_mile_update = now

        if self.frame % frames_per_update(game.speed) == 0:
            systems.run_tick()
            game.frame_count += 1  # game-time counter (spawn timing, effects)

        self.frame += 1


def _discover_current_birds():
    """Record every bird type of the starting flock in the Birdpedia."""
    for color in state.birds.colors:
        bird_type = get_bird_type_by_color(color)
        if bird_type:
            save_manager.discover_bird(bird_type)


class KeyGuard:
    """Keys pressed just as egg cards or a tutorial tip come up were meant for the game (a
    swap mashed with B, a bounce): for GRACE_SECONDS they are dropped, so a card is never
    skipped (or the tutorial left) by mistake. Dropped before the recorder sees them: a
    replay never meets them."""

    GRACE_SECONDS = 1.2
    ALWAYS = ('QUIT', 'p', 'P')  # quitting and pausing are never a mistake to drop

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.since = None
        self.shown = None  # what is on screen: a new card offer or tip starts the wait again

    def filter(self, keys):
        choice, tip = state.choice.active, state.ui.tip
        if choice is None and tip is None:
            self.since = self.shown = None
            return keys
        shown = (id(choice), (tip or {}).get('id'))
        if shown != self.shown:
            self.shown, self.since = shown, self.clock()
        if self.clock() - self.since < self.GRACE_SECONDS:
            return [k for k in keys if k in self.ALWAYS]
        return keys


def run_title_screen():
    """Show the title screen until a game starts. Returns False if the user quit."""
    state.ui.show_title = True
    menus.open_title()
    if replay_view.back_to_list():
        menus._open('replays')
    menus.ask_consent()
    if not _started['app']:
        _started['app'] = True
        analytics.app_start()  # (with consent; asked now, it is sent when given)
        from src.services import online

        online.report_install()
    sound.play_screen_music('title')

    clock = FrameClock()
    try:
        while state.ui.show_title and not state.game.quit_requested:
            for key in read_keys():
                input_handler.process_input(key)
            if coop_net.room['role'] == 'guest' and coop_net.room['status'] == 'playing' and coop_net.room['start']:
                lockstep.request('guest')  # the host started: the same game, here
            render_title_screen()
            clock.wait()
    except KeyboardInterrupt:
        return False
    return not state.game.quit_requested


def run_session():
    """Play until game over, quit or return to the title screen."""
    # Game state was initialised by the title menu (NEW GAME, CONTINUE or LOAD)
    if state.meta.profile is None:
        state.meta.profile = save_manager.load_profile()
    init_time = state.game.start_time  # when state.init dealt the flock
    state.ui.tip = None
    tutorial._started['frame'] = None  # the tips' clock starts with the session
    profile = copy.deepcopy(state.meta.profile)
    analytics.game_started(continued=getattr(state.game, 'meta_applied', False))
    meta.start_run()

    # One instant per frame (see src/engine/recorder.py): what makes a replay exact
    real_time = time.time
    frame_time = recorder.FrameTime(real_time)
    time.time = frame_time
    state.game.start_time = state.game.last_mile_update = frame_time.tick()
    record = recorder.Recorder(init_time, state.game.start_time, profile)

    save_manager.load_discovery()
    _discover_current_birds()
    sound.start_session_music()

    session = Session()
    clock = FrameClock()
    last_autosave = time.time()

    def send_so_far(**_fields):
        """The end of the sixth world, going on in ENDLESS: the game as it stands, to the leaderboard."""
        from src.engine.notifications import notify
        from src.services import online

        path = record.save()
        if path and online.enabled() and state.game.ranked is not None:
            online.send_in_background(path, (state.meta.profile or {}).get('player_name', ''))
            notify('Your result is on its way to the leaderboard.', title='The six worlds:')

    events.on('run_complete', send_so_far)

    guard = KeyGuard()
    try:
        while not state.game.game_over and not lockstep.handing_over():
            held = state.game.paused or state.choice.active is not None
            now = frame_time.tick(held)
            keys = guard.filter(coop.local_keys(read_keys()))
            record.frame(now, keys, held)
            for key in keys:
                input_handler.process_input(key)

            session.step()

            if not state.game.paused and time.time() - last_autosave >= AUTOSAVE_INTERVAL:
                save_manager.save_game(0)  # Slot 0 = autosave
                last_autosave = time.time()

            render.render_game()
            clock.wait()
    except KeyboardInterrupt:
        # Ctrl+C is a deliberate exit
        state.game.quit_requested = True
    finally:
        time.time = real_time
        events.off('run_complete', send_so_far)
        if not lockstep.handing_over():  # handed over: the game goes on online, from the state it sent
            _end_session(record)


def _end_session(record):
    """The session is over (game over, quit, back to the title): save or drop the game, pay the run."""
    if state.game.lives <= 0 or getattr(state.game, 'won', False):
        if save_manager.checkpoints_enabled:  # never in headless runs (the bot, the tests)
            save_manager.delete_save(0)  # a lost (or finished) game cannot be continued
    else:
        # Quit or back to the title: keep the game for CONTINUE
        was_title = state.ui.show_title
        state.ui.show_title = False
        save_manager.checkpoint()
        state.ui.show_title = was_title
    # Game over, quit or back to the title: the run's gold goes to the profile
    meta.end_run()
    analytics.game_ended()
    state.ui.last_recording = record.save()


def run_game():
    """Run one full cycle: title screen, session, game over screen.

    Returns 'retry' to start over from the title screen, 'exit' or 'quit' to stop.
    """
    if not run_title_screen():
        return 'exit'

    replay = replay_view.take()
    if replay is not None:  # TITLE > REPLAYS: watch a recorded game, then back to the list
        replay_view.watch(*replay)
        return 'quit' if state.game.quit_requested else 'retry'
    role = lockstep.pending()
    if role is not None:  # CO-OP online: both play the same game, in beats
        lockstep.run(role)
        if state.game.quit_requested:
            return 'quit'
        ended_alive = state.game.lives > 0 and not getattr(state.game, 'won', False)
        if role == 'guest' or not state.game.game_over or ended_alive:
            return 'retry'  # the guest sends nothing: the host's recording has both
        sound.stop_music()
        return game_over.show()

    run_session()
    if lockstep.handing_over():  # pause menu > INVITE ONLINE: the same game, now with a friend
        lockstep.run(lockstep.pending())
        if state.game.quit_requested:
            return 'quit'
        if not state.game.game_over or (state.game.lives > 0 and not state.game.won):
            return 'retry'
        sound.stop_music()
        return game_over.show()

    # Stop the music but keep the mixer running for the game over jingle
    sound.stop_music()
    real_game_over = state.game.game_over and not state.game.quit_requested and not state.ui.show_title
    if real_game_over and sound.get_audio() is not None and not getattr(state.game, 'won', False):
        if state.settings.sfx_enabled:
            sound.play_sfx('game_over')  # the sad trombone...
        sound.play_screen_music('game_over')  # ...then the game over phrase and its calm loop
        time.sleep(1.5)

    if state.game.quit_requested:
        return 'quit'
    if state.ui.show_title:
        # Returning to the main menu
        return 'retry'
    return game_over.show()
