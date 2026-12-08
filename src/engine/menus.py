"""Menus: one declarative tree shared by the title screen and the pause menu.

Every screen is a ``Screen`` holding a list of ``Item``s. An item says what it
shows (a name, optionally a value) and what it does: open a submenu, go back,
run an action on ENTER, change a value with LEFT/RIGHT, or rebind a control.
The same tree drives both input (``handle_key``) and drawing
(``src.ui.layers.menus``), so adding an option is a single entry here.

Navigation is a stack kept in ``state.ui.menu_stack``: a list of
``[screen_id, cursor]`` pairs whose first entry is the root, ``'title'`` or
``'pause'``. Going back pops the stack, so the cursor comes back to the item
that opened the submenu.

The two roots share every submenu. They differ only where the context does:
settings changed on the title screen are saved as defaults straight away,
while in the pause menu they apply to the running game.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from src.core import constants, state
from src.engine.actions import handle_pause
from src.engine.notifications import notify
from src.services import save_manager
from src.services.sound import apply_music_setting

TITLE = 'title'
PAUSE = 'pause'

DIFFICULTY_NAMES = ('PEACEFUL', 'ADVENTURE', 'SURVIVAL', 'LEGENDARY')

# Controls that can be rebound, in the order the CONTROLS screen lists them
REBINDABLE_CONTROLS = (
    ('MOVE LEFT', 'MOVE_LEFT'),
    ('MOVE RIGHT', 'MOVE_RIGHT'),
    ('BOUNCE', 'BOUNCE'),
    ('SWAP', 'SWAP'),
)
_NAMED_KEYS = ('LEFT', 'RIGHT', 'UP', 'DOWN', 'SPACE', 'ENTER')
_KEY_SYMBOLS = {'LEFT': '←', 'RIGHT': '→', 'UP': '↑', 'DOWN': '↓', 'SPACE': 'SPC'}


@dataclass(frozen=True)
class Item:
    """One line of a menu.

    kind tells the view how to lay it out:
      'plain'   just the name
      'option'  name followed by "< value >" (toggles, cyclers)
      'binding' name followed by the key bound to a control
      'slot'    a save slot: name followed by its level and date, or "(empty)"
    """

    name: str
    kind: str = 'plain'
    value: Callable[[], object] | None = None
    opens: str | None = None  # submenu opened by ENTER
    back: bool = False  # ENTER goes back
    on_enter: Callable[[], None] | None = None
    on_change: Callable[[int], None] | None = None  # LEFT/RIGHT, delta -1/+1
    rebind: str | None = None  # control rebound by ENTER


@dataclass(frozen=True)
class Screen:
    """A menu screen. ``content`` names a text page instead of a list of items."""

    id: str
    title: str
    items: Callable[[], list] = field(default=list)
    hint: str = 'change'  # 'change', 'select' or 'controls'
    content: str | None = None


# =============================================================================
# CONTEXT
# =============================================================================


def root():
    """'title' or 'pause': which root the menu currently hangs from."""
    stack = state.ui.menu_stack
    return stack[0][0] if stack else None


def _settings_changed():
    """A setting changed (on the title or in the pause menu): it is the player's, saved for every
    game (a saved game brings back only its difficulty: save_manager.RUN_SETTINGS)."""
    save_manager.save_default_settings()


# =============================================================================
# ACTIONS
# =============================================================================


def _quit():
    state.game.quit_requested = True
    state.game.game_over = True


def _toggle(name, after=None):
    def change(_delta=0):
        setattr(state.settings, name, not getattr(state.settings, name))
        if after:
            after()
        _settings_changed()

    return change


def _toggle_music_live():
    # Starting or stopping the music only makes sense during a game
    if root() == PAUSE:
        apply_music_setting()


def _accessibility_changed():
    if state.settings.accessibility_enabled:
        # High-contrast mode: drop the scenery behind the playfield
        state.settings.background_enabled = False
        state.settings.parallax_enabled = False


def _cycle_difficulty(delta=1):
    if not state.ui.show_title:
        notify('A game keeps the difficulty it started with', title='Difficulty:')
        return
    state.settings.difficulty = (state.settings.difficulty + delta) % len(DIFFICULTY_NAMES)
    _settings_changed()


def _difficulty_name():
    from src.engine import meta

    name = DIFFICULTY_NAMES[state.settings.difficulty]
    return name if meta.difficulty_unlocked(name) else f'{name} ✗'


def _start_game(difficulty):
    """Fresh game state; the selected difficulty survives the reset."""
    state.init()
    save_manager.load_default_settings()
    state.settings.difficulty = difficulty
    state.ui.show_title = False


def _continue():
    """Load the most recent save, or start a new game when there is none."""
    most_recent = save_manager.get_most_recent_save()
    if most_recent is not None and save_manager.load_game(most_recent):
        state.ui.show_title = False
        return
    state.init()
    save_manager.load_default_settings()
    state.ui.show_title = False


def _new_game():
    from src.engine import meta

    selected = state.settings.difficulty
    name = DIFFICULTY_NAMES[selected]
    if not meta.difficulty_unlocked(name):
        notify(meta.unlock_goal(name), title=f'{name} is locked:')
        return
    constants.reload_for_difficulty(selected)
    _start_game(selected)


def _new_endless():
    """ENDLESS: a new game that never ends, tougher every loop (src/engine/endless.py)."""
    from src.engine import endless

    _new_game()
    if not state.ui.show_title:  # started (not a locked difficulty)
        endless.start(state.settings.difficulty)


def _change_new_game_difficulty(delta):
    # Picking the difficulty for one game is not a settings change
    state.settings.difficulty = (state.settings.difficulty + delta) % len(DIFFICULTY_NAMES)


def _restart():
    state.init()
    state.game.paused = False
    state.ui.menu_stack = []
    notify("New game!", title="Restart:")


def _main_menu():
    from src.engine import coop

    if coop.active() and state.coop.acting == 2:
        coop.second_player_leaves()  # the game goes on, the first player alone
        return
    state.game.paused = False
    state.ui.show_title = True
    state.ui.menu_stack = [[TITLE, 0]]
    state.game.game_over = True  # ends the session loop: back to the title screen


def _slot_info(slot):
    """(level text, date text) of a save slot, or None when it is empty."""
    info = save_manager.list_save_slots().get(slot, {})
    if not info.get('exists'):
        return None
    timestamp = info.get('timestamp', '')
    date = save_manager.format_timestamp_display(timestamp) if timestamp else '???'
    return info.get('level_display', '?'), date


def _save_to(slot):
    def save():
        if save_manager.save_game(slot):
            notify(f"Saved to Slot {slot}", title="Save:")
            close_submenus()
        else:
            notify("Save failed!", title="Error:")

    return save


def _load_from(slot):
    def load():
        if root() == TITLE:
            if save_manager.load_game(slot):
                state.ui.show_title = False
                close_submenus()
            return
        if _slot_info(slot) is None:
            notify("Slot is empty!", title="Error:")
        elif save_manager.load_game(slot):
            notify(f"Loaded {'Autosave' if slot == 0 else f'Slot {slot}'}", title="Load:")
            state.ui.menu_stack = [[PAUSE, 0]]
            state.game.paused = False
        else:
            notify("Load failed!", title="Error:")

    return load


def binding_display(control):
    """Text shown for a control's key (blinks while it is being rebound)."""
    if state.ui.rebinding_control == control:
        return "___" if (state.game.frame_count // 5) % 2 == 0 else "   "
    key = state.settings.key_bindings.get(control, '?')
    return _KEY_SYMBOLS.get(key, key)


def _rebind(key):
    """Assign ``key`` to the control waiting for one (ESC cancels)."""
    if key == 'ESC':
        state.ui.rebinding_control = None
        return
    if key in _NAMED_KEYS or (len(key) == 1 and key.isascii() and key.isalnum()):
        state.settings.key_bindings[state.ui.rebinding_control] = key.upper() if len(key) == 1 else key
        state.ui.rebinding_control = None
        _settings_changed()


# =============================================================================
# THE MENU TREE
# =============================================================================


def _back_item():
    return Item('< BACK', back=True)


def _update_items():
    """UPDATE / RESTART in the title menu, when a newer release of this build exists."""
    from src.services import updater

    updater.check_in_background()
    label = updater.menu_label()
    if label is None:
        return []
    name, value = label
    return [Item(name, 'option' if value else 'plain', (lambda v=value: v) if value else None, on_enter=updater.choose)]


_picked_lane = {'lane': None}  # FORMATIONS: the lane picked up, waiting for a second ENTER to swap
_editing = {'index': 0}  # FORMATIONS: the formation open in the editor


def _formation_list():
    """The bird of each lane of the formation being edited."""
    from src.engine import meta

    found = meta.formations()
    _editing['index'] = min(_editing['index'], len(found) - 1)
    return list(found[_editing['index']])


def _save_formation(birds):
    from src.engine import meta

    meta.formations(store=True)[_editing['index']] = list(birds)
    if _editing['index'] == 0:
        meta.profile()['formation_random'] = False  # lanes set: the start uses them
    save_manager.save_profile(meta.profile())


def _lane_enter(lane):
    """ENTER on a lane: pick it up, or swap it with the lane picked up before."""
    picked = _picked_lane['lane']
    if picked is None:
        _picked_lane['lane'] = lane
        return
    _picked_lane['lane'] = None
    if picked != lane:
        birds = _formation_list()
        birds[picked], birds[lane] = birds[lane], birds[picked]
        _save_formation(birds)


def _lane_change(lane, delta):
    """LEFT / RIGHT on a lane: another bird there. In the first (the starting birds) only the
    birds mastered, within the limits (src/engine/mastery.py)."""
    from src.engine import mastery, meta

    birds = _formation_list()
    if _editing['index'] == 0:
        options = mastery.start_choices(birds, lane)
        if len(options) <= 1:
            notify('Master a bird to start with it: FLOCK > MASTERY', title='Start')
            return
    else:
        options = meta.formation_choices()
    current = options.index(birds[lane]) if birds[lane] in options else 0
    birds[lane] = options[(current + delta) % len(options)]
    _save_formation(birds)


def _random_lanes():
    from src.engine import meta

    _picked_lane['lane'] = None
    random_now = meta.formation_random()
    meta.formations(store=True)
    meta.profile()['formation_random'] = not random_now
    save_manager.save_profile(meta.profile())


def _lane_value(lane, bird):
    mark = '◆ ' if _picked_lane['lane'] == lane else ''
    from src import i18n

    return f"{mark}{i18n.tr(str(bird).title())} ↔"


def _delete_formation():
    from src.engine import meta

    index = _editing['index']
    if index == 0:
        return
    found = meta.formations(store=True)
    del found[index]
    prof = meta.profile()
    chosen = prof.get('formation_selected', 0)
    prof['formation_selected'] = 0 if chosen == index else chosen - (chosen > index)
    _editing['index'] = 0
    save_manager.save_profile(prof)
    _back()


def _formation_items():
    from src.engine import meta

    birds = _formation_list()
    items = [
        Item(
            f'LANE {lane + 1}',
            'option',
            (lambda n=lane, b=bird: _lane_value(n, b)),
            on_enter=(lambda n=lane: _lane_enter(n)),
            on_change=(lambda delta, n=lane: _lane_change(n, delta)),
        )
        for lane, bird in enumerate(birds)
    ]
    if _editing['index'] == 0:
        status = 'ON' if meta.formation_random() else 'OFF'
        items.append(Item('RANDOM LANES', 'option', lambda: status, on_enter=_random_lanes))
    else:
        items.append(Item('DELETE', on_enter=_delete_formation))
    return [*items, _back_item()]


def _edit_formation(index):
    _editing['index'] = index
    _picked_lane['lane'] = None
    _open('formation')


def _new_formation():
    from src.engine import meta

    if not meta.formation_unlocked():
        notify('More formations with the FORMATIONS upgrade', title='Formations')
        return
    found = meta.formations(store=True)
    if len(found) >= meta.MAX_FORMATIONS:
        notify(f'{meta.MAX_FORMATIONS} formations at most', title='Formations')
        return
    found.append(list(found[0]))
    save_manager.save_profile(meta.profile())
    _edit_formation(len(found) - 1)


def _formation_summary(birds):
    """'4 Yellow · 3 Red · 2 Blue'"""
    counts = {}
    for bird in birds:
        counts[bird] = counts.get(bird, 0) + 1
    from src import i18n

    return ' · '.join(f'{n} {i18n.tr(str(bird).title())}' for bird, n in counts.items())


def _formations_items():
    """FLOCK > FORMATIONS: the first (the starting birds) and the player's others."""
    from src.engine import meta

    found = meta.formations()
    items = [
        Item(
            meta.formation_name(i),
            'option',
            (lambda b=birds: _formation_summary(b)),
            on_enter=(lambda n=i: _edit_formation(n)),
        )
        for i, birds in enumerate(found)
    ]
    if len(found) < meta.MAX_FORMATIONS:
        locked = '' if meta.formation_unlocked() else 'upgrade FORMATIONS'
        items.append(
            Item(
                'NEW FORMATION',
                'option' if locked else 'plain',
                (lambda: locked) if locked else None,
                on_enter=_new_formation,
            )
        )
    return [*items, _back_item()]


def _formation_target_text():
    from src.engine import meta

    return meta.formation_name(meta.selected_formation()).title()


def _cycle_formation_target(delta=1):
    """PAUSE > FORMATION: the formation ENTER ([Y]) puts the flock back in."""
    from src.engine import meta

    found = meta.formations()
    index = (meta.selected_formation() + (delta or 1)) % len(found)
    state.game.formation_target = index
    if meta.profile() is not None and not getattr(state, '_replaying', False):
        meta.profile()['formation_selected'] = index  # the next games aim at it too
        save_manager.save_profile(meta.profile())


def _flock_meta_items():
    """TITLE > FLOCK: the starting flock, the upgrades, the feathers, the birds."""
    return [
        Item('FORMATIONS', opens='formations'),
        Item('UPGRADES', value=_gold_text, opens='upgrades'),
        Item('FEATHERS', opens='page_feathers'),
        Item('BIRDS', opens='page_flock_birds'),
        Item('MASTERY', opens='page_flock_mastery'),
        Item('CURSOR', 'option', _cursor_name, opens='page_flock_cursors', on_change=_cycle_cursor),
        _back_item(),
    ]


def _cursor_name():
    from src.engine import cursors

    return cursors.chosen().title()


def _cycle_cursor(delta=1):
    """LEFT / RIGHT on FLOCK > CURSOR: the next unlocked cursor (the next runs start with it)."""
    from src.engine import cursors, meta

    prof = meta.profile()
    if prof is None:
        return
    found = [name for name in cursors.names() if cursors.unlocked(name)]
    if len(found) <= 1:
        notify('Unlock a cursor first: ENTER shows how', title='Cursor')
        return
    index = found.index(cursors.chosen()) if cursors.chosen() in found else 0
    prof['cursor'] = found[(index + delta) % len(found)]
    save_manager.save_profile(prof)


_board = {'mode': 'normal'}


def board_mode():
    """'normal' or 'endless': the leaderboards shown in LEADERBOARDS."""
    return _board['mode']


def _change_board_mode(_delta):
    modes = ('normal', 'endless', 'coop')
    _board['mode'] = modes[(modes.index(_board['mode']) + 1) % len(modes)]


def _leaderboard_items():
    from src.core import season

    return [
        Item(season.label(), opens='leaderboard_season'),
        Item('DIFFICULTY', 'option', _difficulty_name, on_change=_change_new_game_difficulty),
        Item('MODE', 'option', lambda: board_mode().upper(), on_change=_change_board_mode),
        _back_item(),
    ]


# ----------------------------------------------------------------------------- REPLAYS

REPLAY_ROWS = 12  # the newest games listed
_DIFFICULTY_SHORT = ('PEA', 'ADV', 'SUR', 'LEG')
_STATUS_MARK = {'verified': '✓', 'pending': '…'}
OLD_MARK = '-'  # played with an older replay version (src/engine/replays.py): cannot be watched


def _level_name(level):
    level = max(1, int(level))
    return f'{(level - 1) // 3 + 1}-{(level - 1) % 3 + 1}'


def replay_line(game):
    """One game of REPLAYS: date, difficulty, level, score, verified or not (26 columns)."""
    from src.services import online

    when = online.created_at(game).astimezone().strftime('%d/%m')
    difficulty = _DIFFICULTY_SHORT[max(0, min(3, int(game.get('difficulty', 1))))]
    mark = _STATUS_MARK.get(game.get('status'), ' ')
    return f"{when} {difficulty} {_level_name(game.get('level', 1)):>4} {int(game.get('score', 0)):>9,} {mark}"


def _watch(game):
    from src.engine import replay_view, replays
    from src.services import online

    data = online.recording_of(game)
    if data is None:
        notify('Not on this computer, and not archived yet: verified games are, in a few minutes.', title='Replay:')
        return
    if not replays.playable(replays.of_recording(data)):
        notify('Played with an older version of the game: it cannot be replayed.', title='Replay:')
        return
    replay_view.request(data, replay_line(game))


def _replay_items():
    from src.engine import replays
    from src.services import online

    games = online.my_games()
    if games == 'offline':
        rows = [Item('OFFLINE', 'info'), Item('(SETTINGS > ONLINE)', 'info')]
    elif games == 'refused':
        rows = [Item('CANNOT READ THEM NOW', 'info'), Item('(the server said no)', 'info')]
    elif games is None:
        rows = [Item('LOADING...', 'info')]
    elif not games:
        rows = [Item('NO GAMES SENT YET', 'info'), Item('(finished games appear', 'info')]
        rows.append(Item('here once sent)', 'info'))
    else:
        rows = []
        for game in games[:REPLAY_ROWS]:
            if replays.playable(replays.of_app_version(game.get('version', '0'))):
                rows.append(Item(replay_line(game), on_enter=lambda g=game: _watch(g)))
            else:
                rows.append(Item(replay_line(game)[:-1] + OLD_MARK, 'info'))
        rows.append(Item('', 'info'))
        rows.append(Item('✓ verified  … to verify', 'info'))
        if any(r.name.endswith(OLD_MARK) for r in rows):
            rows.append(Item(f'{OLD_MARK} older version: no replay', 'info'))
    return [*rows, _back_item()]


# ----------------------------------------------------------------------------- CHALLENGE


def _wrap(text, width=26):
    import textwrap

    return textwrap.wrap(str(text or ''), width) or ['']


def _play_challenge(which='current'):
    from src.engine import challenge

    current = challenge.current(which)
    if isinstance(current, dict) and challenge.time_left(current) != 'ended':
        challenge.start(current)


def _challenge_items(which='current'):
    from src.engine import challenge

    current = challenge.current(which)
    board = 'leaderboard_challenge' if which == 'current' else 'leaderboard_season_challenge'
    if current == 'offline':
        rows = [Item('NO CHALLENGE NOW', 'info'), Item('(it needs SETTINGS > ONLINE)', 'info')]
    elif current is None:
        rows = [Item('LOADING...', 'info')]
    else:
        left = challenge.time_left(current)
        rows = [Item(line, 'info') for line in _wrap(str(current.get('title', '')).upper())]
        rows += [Item(line, 'info') for line in _wrap(current.get('theme', ''))]
        rows.append(Item(f"{DIFFICULTY_NAMES[int(current.get('difficulty', 1))]}  ·  {left or 'this week'}", 'info'))
        rows.append(Item('', 'info'))
        if left != 'ended':
            rows.append(Item('PLAY', on_enter=lambda: _play_challenge(which)))
        rows.append(Item('LEADERBOARD', opens=board))
    return [*rows, _back_item()]


def _challenge_value(which='current'):
    from src.engine import challenge

    current = challenge.current(which)
    return challenge.time_left(current) if isinstance(current, dict) else ''


def _season_items():
    """SANTA'S FLOCK: the seasonal challenge (only while the flag christmas is on)."""
    from src.core import features

    if not features.on('christmas'):
        return []
    return [Item("SANTA'S FLOCK", 'option', lambda: _challenge_value('season'), opens='season_challenge')]


# ----------------------------------------------------------------------------- CO-OP


def _coop_local():
    """Two players on this machine: a new game (NEW GAME's difficulty) with a second cursor."""
    from src.engine import coop

    _new_game()
    if not state.ui.show_title:
        coop.start()


def _coop_items():
    return [
        Item('LOCAL', on_enter=_coop_local),
        Item('2nd player: a 2nd pad', 'info'),
        Item('(D-pad) or J L I K O', 'info'),
        Item('', 'info'),
        Item('ONLINE: CREATE ROOM', opens='coop_host'),
        Item('ONLINE: JOIN ROOM', opens='coop_join'),
        _back_item(),
    ]


def _coop_host_start():
    """The host starts the co-op game; the guest's starts from the same (src/engine/lockstep.py)."""
    from src.engine import lockstep, meta
    from src.services import coop_net

    if not coop_net.room['guest_here']:
        return
    name = DIFFICULTY_NAMES[state.settings.difficulty]
    if not meta.difficulty_unlocked(name):
        notify(meta.unlock_goal(name), title=f'{name} is locked:')
        return
    coop_net.start(lockstep.start_packet(state.settings.difficulty))
    lockstep.request('host')


def _coop_invite_start():
    """The friend is in: the game under way goes online, in lockstep (src/engine/lockstep.py)."""
    from src.engine import lockstep
    from src.services import coop_net

    if not coop_net.room['guest_here']:
        return
    coop_net.start(lockstep.start_packet(state.settings.difficulty, under_way=True))
    state.game.paused = False
    lockstep.request('host')


def _coop_invite_items():
    """Pause menu > INVITE ONLINE: a room for this game."""
    rows = _coop_host_items()
    return [Item('START CO-OP', on_enter=_coop_invite_start) if item.name == 'START' else item for item in rows]


def _coop_host_items():
    from src.services import coop_net

    room = coop_net.room
    if room['role'] != 'host':
        coop_net.create()
    if room['error']:
        rows = [Item('COULD NOT MAKE A ROOM', 'info'), *[Item(line, 'info') for line in _wrap(room['error'])]]
    elif not room['code']:
        rows = [Item('MAKING A ROOM...', 'info')]
    else:
        rows = [Item(f"ROOM CODE:  {room['code']}", 'info'), Item('', 'info')]
        if room['guest_here']:
            rows += [
                Item('PLAYER 2 IS HERE!', 'info'),
                Item('START', on_enter=_coop_host_start),
            ]
        else:
            rows += [Item('Waiting for player 2:', 'info'), Item('JOIN ROOM with the code', 'info')]
    return [*rows, _back_item()]


_join_code = ['A', 'A', 'A', 'A']


def _join_letter(index):
    def change(delta):
        from src.services import coop_net

        letters = coop_net.LETTERS
        _join_code[index] = letters[(letters.index(_join_code[index]) + delta) % len(letters)]

    return change


def _coop_join():
    from src.services import coop_net

    coop_net.join(''.join(_join_code))


def _coop_join_items():
    from src.services import coop_net

    room = coop_net.room
    rows = [Item(f'LETTER {i + 1}', 'option', lambda i=i: _join_code[i], on_change=_join_letter(i)) for i in range(4)]
    rows.append(Item('JOIN', on_enter=_coop_join))
    if room['role'] == 'guest':
        if room['error']:
            rows += [Item(line, 'info') for line in _wrap(room['error'])]
        elif room['status'] == 'joining':
            rows.append(Item('Joining...', 'info'))
        elif room['status'] == 'waiting':
            rows.append(Item('In! The host starts it', 'info'))
    return [*rows, _back_item()]


# ----------------------------------------------------------------------------- NETWORK TEST


def _nettest_items():
    from src.services import nettest

    return [
        *[Item(line, 'info') for line in nettest.page_lines()],
        Item('', 'info'),
        Item('RUN', on_enter=nettest.start),
        _back_item(),
    ]


# ----------------------------------------------------------------------------- CREDITS

LINKS = (
    ('ITCH.IO', 'https://onheiron.itch.io/birds-vs-bats'),
    ('GITHUB', 'https://github.com/Onheiron/PY-birds-vs-bats'),
    ('PYPI', 'https://pypi.org/project/birds-vs-bats/'),
    ('REPORT A BUG', 'https://github.com/Onheiron/PY-birds-vs-bats/issues'),
    ('PRIVACY', 'https://github.com/Onheiron/PY-birds-vs-bats/blob/main/docs/privacy.md'),
)


def _open_link(name, url):
    """Open a link in the browser (on a Steam Deck in Game Mode, over the game); the address
    is shown too, for when no browser opens."""
    import contextlib
    import webbrowser

    with contextlib.suppress(Exception):  # no browser: the address is on screen all the same
        webbrowser.open(url, new=2)
    notify(url.split('://', 1)[-1], title=f'{name}:')


def _credits_items():
    from src import __version__

    return [
        Item(f'BIRDS vs BATS  v{__version__}', 'info'),
        Item('by Onheiron', 'info'),
        Item('', 'info'),
        *[Item(name, on_enter=lambda n=name, u=url: _open_link(n, u)) for name, url in LINKS],
        Item('', 'info'),
        Item('Made with Python, pygame', 'info'),
        Item('and numpy', 'info'),
        Item('Music and sound: made', 'info'),
        Item('by the game as it plays', 'info'),
        _back_item(),
    ]


def _title_items():
    return [
        *_update_items(),
        # The difficulty of NEW GAME, ENDLESS and CO-OP (ENTER: the next one; kept as the default)
        Item('DIFFICULTY', 'option', _difficulty_name, on_enter=_cycle_difficulty),
        *([Item('CONTINUE', on_enter=_continue)] if save_manager.get_save_path(0).exists() else []),
        Item('NEW GAME', on_enter=_new_game),
        Item('ENDLESS', on_enter=_new_endless),
        Item('CHALLENGE', 'option', _challenge_value, opens='challenge'),
        *_season_items(),
        Item('CO-OP', opens='coop'),
        Item('LOAD', opens='load'),
        Item('FLOCK', value=_gold_text, opens='flock_meta'),
        Item('ACHIEVEMENTS', opens='achievements'),
        Item('LEADERBOARDS', opens='leaderboards'),
        Item('REPLAYS', opens='replays'),
        Item('BIRDPEDIA', opens='birdpedia'),
        Item('SETTINGS', opens='settings'),
        Item('CREDITS', opens='credits'),
        Item('QUIT', on_enter=_quit),
    ]


def _pause_items():
    from src.engine import coop

    # A second player from the middle of a game (no leaderboard for it any more)
    alone = not coop.active() and root() == PAUSE
    add = [Item('ADD PLAYER 2', on_enter=coop.add_local_player), Item('INVITE ONLINE', opens='coop_invite')]
    return [
        Item('RESUME', on_enter=handle_pause),
        Item('RESTART', on_enter=_restart),
        Item('SAVE', opens='save'),
        Item('LOAD', opens='load'),
        Item('BIRDPEDIA', opens='birdpedia'),
        Item('SETTINGS', opens='settings'),
        Item('FLOCK', opens='flock'),
        Item(
            'FORMATION',
            'option',
            _formation_target_text,
            on_enter=_cycle_formation_target,
            on_change=_cycle_formation_target,
        ),
        *(add if alone else []),
        Item('MAIN MENU', on_enter=_main_menu),
    ]


def _check_updates_item():
    from src.services import updater

    return Item('CHECK FOR UPDATES', 'option', updater.check_label, on_enter=updater.check_now)


def _language_name():
    from src import i18n

    return i18n.name()


def _cycle_language(step=1):
    from src import i18n

    state.settings.language = i18n.cycle(step)


def _settings_items():
    return [
        Item('SOUND', opens='sound'),
        Item('GRAPHICS', opens='graphics'),
        Item('CONTROLS', opens='controls'),
        Item('LANGUAGE', 'option', _language_name, on_enter=_cycle_language, on_change=_cycle_language),
        _option('ONLINE', 'online_enabled', _online_toggled),
        _option('TUTORIAL', 'tutorial', _tutorial_toggled),
        *([Item('NETWORK TEST', opens='nettest')] if state.ui.show_title else []),
        *([_check_updates_item()] if state.ui.show_title else []),  # an update installs from the title
        *([Item('WIPE SAVE', opens='wipe')] if state.ui.show_title else []),  # not during a game
        _back_item(),
    ]


CONSENT_LINES = (  # (25 characters at most: the width of the menu box)
    'Anonymous data is sent:',
    '- finished games, to',
    '  verify leaderboards',
    '- play statistics, to',
    '  improve the game',
    'No name, no email.',
    'Change it any time in',
    'SETTINGS > ONLINE.',
)


def _consent_items():
    return [
        Item('PLAY ONLINE', on_enter=lambda: _consent(True)),
        Item('PLAY OFFLINE', on_enter=lambda: _consent(False)),
        *(Item(line, 'info') for line in CONSENT_LINES),
        Item('ASK ME LATER', back=True),  # no answer: offline now, the question comes back
    ]


def _consent(given):
    """The ONLINE question of the first start, answered."""
    from src.services import analytics

    state.settings.data_consent = given
    state.settings.online_enabled = given
    save_manager.save_default_settings()
    state.ui.menu_stack = [[TITLE, 0]]
    if given:
        analytics.app_start()
        from src.services import online

        online.report_install()


def ask_consent():
    """At the title: the ONLINE question, once (not for the bot or the tests: they are offline)."""
    from src.services import online

    if state.settings.data_consent is None and not online.disabled:
        state.ui.menu_stack = [[TITLE, 0], ['consent', 0]]


def _online_toggled():
    """ONLINE turned on in SETTINGS is the player's consent."""
    if state.settings.online_enabled:
        state.settings.data_consent = True


def _tutorial_toggled():
    """TUTORIAL on again: every tip once more."""
    if state.settings.tutorial:
        from src.engine import tutorial

        if state.meta.profile is None:
            state.meta.profile = save_manager.load_profile()
        tutorial.reset()
        save_manager.save_profile(state.meta.profile)


def _wipe_items():
    return [
        Item('NO, KEEP EVERYTHING', back=True),  # where the cursor starts
        Item('YES, START OVER', on_enter=_wipe),
        _back_item(),
    ]


def _wipe():
    backup = save_manager.wipe_progress()
    state.ui.menu_stack = [[TITLE, 0]]
    notify(
        'Feathers, upgrades, achievements, saves and Birdpedia start over' if backup else 'Nothing to wipe',
        title='Wipe save:',
    )


def _option(name, setting, after=None):
    toggle = _toggle(setting, after)
    return Item(
        name,
        'option',
        lambda: 'ON' if getattr(state.settings, setting) else 'OFF',
        on_enter=toggle,
        on_change=toggle,
    )


def _sound_items():
    return [
        _option('SFX', 'sfx_enabled'),
        _option('MUSIC', 'music_enabled', _toggle_music_live),
        _back_item(),
    ]


def _theme_items():
    """THEME: the Christmas look on or off (only while the flag christmas is on)."""
    from src.core import features

    if not features.on('christmas'):
        return []
    toggle = _toggle('theme_enabled')
    value = lambda: 'CHRISTMAS' if state.settings.theme_enabled else 'OFF'  # noqa: E731
    return [Item('THEME', 'option', value, on_enter=toggle, on_change=toggle)]


def _graphics_items():
    return [
        _option('BACKGROUND', 'background_enabled'),
        _option('PARALLAX', 'parallax_enabled'),
        _option('ACCESSIBILITY', 'accessibility_enabled', _accessibility_changed),
        *_theme_items(),
        _back_item(),
    ]


def _controls_profile_name():
    from src.ui import controls

    return controls.profile_name()


def _cycle_controls(delta=1):
    from src.ui import controls

    controls.cycle_profile(delta)
    _settings_changed()


def _power_button_name():
    """Which button fires a rising bird's power."""
    return 'X / DOWN' if state.settings.power_button else 'A / UP'


def _toggle_power_button(_delta=1):
    state.settings.power_button = not state.settings.power_button
    _settings_changed()


def _controls_items():
    items = [
        Item(name, 'binding', (lambda control=control: binding_display(control)), rebind=control)
        for name, control in REBINDABLE_CONTROLS
    ]
    assists = [
        _option('BOUNCE ON ENTER', 'bounce_on_enter'),
        _option('TRIGGER ON ENTER', 'trigger_on_enter'),
        Item(
            'POWER BUTTON', 'option', _power_button_name, on_enter=_toggle_power_button, on_change=_toggle_power_button
        ),
        Item('BUTTON LABELS', 'option', _controls_profile_name, on_enter=_cycle_controls, on_change=_cycle_controls),
    ]
    return items + assists + [_back_item()]


def _save_items():
    slots = [
        Item(f'SLOT {slot}', 'slot', (lambda s=slot: _slot_info(s)), on_enter=_save_to(slot)) for slot in (1, 2, 3)
    ]
    return slots + [_back_item()]


def _load_items():
    slots = [
        Item('AUTO' if slot == 0 else f'SLOT {slot}', 'slot', (lambda s=slot: _slot_info(s)), on_enter=_load_from(slot))
        for slot in (0, 1, 2, 3)
    ]
    return slots + [_back_item()]


def _flock_items():
    """The FLOCK screen: a line per bird (its stat sheet) and the flock's stats."""
    from src.ui import flock_pages

    birds = [Item(flock_pages.bird_label(i), opens=f'flock_bird_{i}') for i in flock_pages.bird_slots()]
    return birds + [Item('FLOCK STATS', opens='flock_stats'), _back_item()]


def _birdpedia_items():
    return [
        Item('GUIDE', opens='guide'),
        Item('BIRD-DEX', opens='birdpedia_list'),
        Item('BAT-DEX', opens='batpedia_list'),
        Item('BIOMES', opens='biomes_list'),
        _back_item(),
    ]


def _guide_items():
    return [
        Item('HOW TO PLAY', opens='guide_howto'),
        Item('COMMANDS', opens='guide_commands'),
        Item('OBSTACLES', opens='guide_obstacles'),
        Item('ENEMIES', opens='guide_enemies'),
        _back_item(),
    ]


# =============================================================================
# META PROGRESSION: upgrades and achievements
# =============================================================================


def _profile():
    from src.engine import meta

    if state.meta.profile is None:
        state.meta.profile = save_manager.load_profile()
    return meta


def _gold_text():
    meta = _profile()
    return f"{meta.profile().get('gold', 0)} ❖"


def _branches():
    meta = _profile()
    out = []
    for entry in meta.upgrades().values():
        branch = (entry if isinstance(entry, dict) else vars(entry)).get('branch', 'Other')
        if branch not in out:
            out.append(branch)
    return out


def _upgrade_ids(branch):
    meta = _profile()
    return [
        uid for uid, e in meta.upgrades().items() if (e if isinstance(e, dict) else vars(e)).get('branch') == branch
    ]


def _upgrade_value(uid):
    meta = _profile()
    entry = meta.upgrades()[uid]
    entry = entry if isinstance(entry, dict) else vars(entry)
    top = len(entry.get('costs', []))
    level = meta.level_of(uid)
    if level >= top:
        return f'{level}/{top}  MAX'
    if meta.missing_requirements(uid):
        return f'{level}/{top}  ✗'
    return f'{level}/{top}  {meta.cost(uid)}❖'


def _buy(uid):
    def buy():
        meta = _profile()
        entry = meta.upgrades()[uid]
        from src.i18n import tr

        name = tr((entry if isinstance(entry, dict) else vars(entry)).get('name', uid))
        if meta.buy(uid):
            effect = meta.describe_upgrade(uid, meta.level_of(uid))
            notify(f'{name} {meta.level_of(uid)}: {effect}. {tr(_from_next_run())}', title='Upgrade!')
            return
        missing = meta.missing_requirements(uid)
        if missing:
            needs = ', '.join(f'{tr(_upgrade_name(m))} {lvl}' for m, lvl in missing.items())
            notify(tr(f'Needs {needs}'), title='Locked')
        elif meta.cost(uid) is None:
            notify(tr(f'{name} is at its maximum'), title='Upgrade')
        else:
            notify(tr(f'{name} costs {meta.cost(uid)} feathers ❖'), title='Not enough feathers')

    return buy


def _from_next_run():
    """Upgrades apply from the start of a new game: never to the one in progress (CONTINUE)."""
    if save_manager.get_save_path(0).exists():
        return 'From your next NEW game: not the one in progress'
    return 'From your next game'


def _upgrade_name(uid):
    meta = _profile()
    entry = meta.upgrades().get(uid, {})
    return (entry if isinstance(entry, dict) else vars(entry)).get('name', uid)


def upgrade_hint(screen_id, cursor):
    """The line under an upgrade screen: what the selected upgrade does next."""
    meta = _profile()
    SCREENS[screen_id].items()  # fills _UPGRADE_OF for this screen
    uid = _UPGRADE_OF.get((screen_id, cursor))
    if uid is None:
        from src.ui import controls

        when = '   New upgrades: from your next new game' if save_manager.get_save_path(0).exists() else ''
        return controls.hint(f"Feathers: {meta.profile().get('gold', 0)} ❖{when}   {{select}} Buy  {{back}} Back")
    from src.i18n import tr

    entry = meta.upgrades()[uid]
    desc = tr((entry if isinstance(entry, dict) else vars(entry)).get('desc', ''))
    missing = meta.missing_requirements(uid)
    if missing:
        return tr('Needs {n}').replace('{n}', ', '.join(f'{tr(_upgrade_name(m))} {lvl}' for m, lvl in missing.items()))
    nxt = meta.describe_upgrade(uid) if meta.cost(uid) is not None else tr('maximum reached')
    return f'{desc}: {nxt}'


_UPGRADE_OF = {}


def _branch_items(branch):
    def items():
        out = []
        for n, uid in enumerate(_upgrade_ids(branch)):
            _UPGRADE_OF[(f'upgrades_{branch}', n)] = uid
            out.append(
                Item(_upgrade_name(uid).upper(), 'option', (lambda u=uid: _upgrade_value(u)), on_enter=_buy(uid))
            )
        return out + [_back_item()]

    return items


def _upgrades_items():
    meta = _profile()
    items = []
    for branch in _branches():
        ids = _upgrade_ids(branch)
        owned = sum(meta.level_of(u) for u in ids)
        top = sum(
            len(
                (meta.upgrades()[u] if isinstance(meta.upgrades()[u], dict) else vars(meta.upgrades()[u])).get(
                    'costs', []
                )
            )
            for u in ids
        )
        items.append(Item(branch.upper(), 'option', (lambda o=owned, t=top: f'{o}/{t}'), opens=f'upgrades_{branch}'))
    return items + [_back_item()]


def _achievements_items():
    from src.ui.pages import achievement_page_label, achievement_pages

    items = []
    for content in achievement_pages():
        label, count = achievement_page_label(content)
        items.append(Item(label, 'option', (lambda c=count: c), opens=f'page_{content}'))
    return items + [_back_item()]


def _page(screen_id, content):
    return Screen(screen_id, '', lambda: [_back_item()], content=content)


SCREENS = {
    screen.id: screen
    for screen in (
        Screen(TITLE, '', _title_items),
        Screen(PAUSE, 'PAUSED', _pause_items),
        Screen('settings', 'SETTINGS', _settings_items),
        Screen('sound', 'SOUND', _sound_items),
        Screen('wipe', 'WIPE SAVE?', _wipe_items, hint='select'),
        Screen('consent', 'ONLINE?', _consent_items, hint='select'),
        Screen('graphics', 'GRAPHICS', _graphics_items),
        Screen('controls', 'CONTROLS', _controls_items, hint='controls'),
        Screen('save', 'SAVE GAME', _save_items, hint='select'),
        Screen('load', 'LOAD GAME', _load_items, hint='select'),
        Screen('birdpedia', 'BIRDPEDIA', _birdpedia_items, hint='select'),
        Screen('flock', 'FLOCK', _flock_items, hint='select'),
        _page('flock_stats', 'flock_stats'),
        *[_page(f'flock_bird_{i}', f'flock_bird_{i}') for i in range(constants.layout.num_balls)],
        Screen('guide', 'GUIDE', _guide_items, hint='select'),
        _page('guide_howto', 'howto'),
        _page('guide_commands', 'commands'),
        _page('guide_obstacles', 'obstacles'),
        _page('guide_enemies', 'enemies'),
        _page('birdpedia_list', 'birds'),
        _page('batpedia_list', 'bats'),
        _page('biomes_list', 'biomes'),
        Screen('upgrades', 'UPGRADES', _upgrades_items, hint='select'),
        Screen('formations', 'FORMATIONS', _formations_items, hint='select'),
        Screen('formation', 'FORMATION', _formation_items, hint='formation'),
        Screen('flock_meta', 'FLOCK', _flock_meta_items, hint='select'),
        _page('page_feathers', 'feathers'),
        _page('page_flock_birds', 'flock_birds'),
        _page('page_flock_mastery', 'flock_mastery'),
        _page('page_flock_cursors', 'flock_cursors'),
        Screen('leaderboards', 'LEADERBOARDS', _leaderboard_items, hint='select'),
        _page('leaderboard_season', 'board_season'),
        Screen('achievements', 'ACHIEVEMENTS', _achievements_items, hint='select'),
        Screen('replays', 'REPLAYS', _replay_items, hint='select'),
        Screen('challenge', 'WEEKLY CHALLENGE', _challenge_items, hint='select'),
        _page('leaderboard_challenge', 'board_challenge'),
        Screen('season_challenge', "SANTA'S FLOCK", lambda: _challenge_items('season'), hint='select'),
        _page('leaderboard_season_challenge', 'board_season_challenge'),
        Screen('credits', 'CREDITS', _credits_items, hint='select'),
        Screen('nettest', 'NETWORK TEST', _nettest_items, hint='select'),
        Screen('coop', 'CO-OP', _coop_items),
        Screen('coop_host', 'CO-OP ROOM', _coop_host_items, hint='select'),
        Screen('coop_invite', 'INVITE A FRIEND', _coop_invite_items, hint='select'),
        Screen('coop_join', 'JOIN A ROOM', _coop_join_items),
    )
}


def _add_meta_screens():
    """One screen per upgrade branch and per achievement page (they come from the config)."""
    from src.ui.pages import achievement_pages

    for branch in _branches():
        sid = f'upgrades_{branch}'
        SCREENS[sid] = Screen(sid, branch.upper(), _branch_items(branch), hint='upgrade')
    for content in achievement_pages():
        SCREENS[f'page_{content}'] = _page(f'page_{content}', content)


# The configuration is loaded when constants is imported: build them now too
_add_meta_screens()


# =============================================================================
# NAVIGATION
# =============================================================================


def open_title():
    """Show the title menu with the cursor on its first item."""
    from src.engine import home

    state.ui.menu_stack = [[TITLE, 0]]
    state.ui.rebinding_control = None
    home.reset()


def ensure_pause_root():
    """Make sure the menu hangs from the pause root (keeping its cursor)."""
    if root() != PAUSE:
        state.ui.menu_stack = [[PAUSE, 0]]


def current_screen():
    return SCREENS[state.ui.menu_stack[-1][0]]


def cursor():
    return state.ui.menu_stack[-1][1]


def depth():
    """1 at the root, more inside submenus."""
    return len(state.ui.menu_stack)


def close_submenus():
    del state.ui.menu_stack[1:]


def _open(screen_id):
    if screen_id not in SCREENS:
        _add_meta_screens()
    if screen_id == 'replays':
        from src.services import online

        online.refresh_my_games()  # a game may have been verified meanwhile
    state.ui.menu_stack.append([screen_id, 0])
    _skip_info(state.ui.menu_stack[-1], SCREENS[screen_id].items(), 1)


def _skip_info(entry, items, step):
    """Move the cursor off text lines ('info'): they cannot be chosen."""
    if not items:
        return
    entry[1] %= len(items)
    for _ in range(len(items)):
        if items[entry[1]].kind != 'info':
            break
        entry[1] = (entry[1] + step) % len(items)


def _back():
    stack = state.ui.menu_stack
    if len(stack) <= 1:
        return
    leaving = stack.pop()[0]
    if leaving in ('coop_host', 'coop_join', 'coop_invite'):
        from src.services import coop_net

        coop_net.leave()  # the room is no more (the host's) / we are out of it (the guest)
    if leaving == 'settings':
        # Leaving the settings: they are the player's from now on
        _settings_changed()


def _activate(item):
    if item.back:
        _back()
    elif item.opens:
        _open(item.opens)
    elif item.rebind:
        state.ui.rebinding_control = item.rebind
    elif item.on_enter:
        item.on_enter()


def handle_key(key):
    """Apply one key press to the open menu."""
    if key == 'QUIT':
        _quit()
        return
    if state.ui.rebinding_control is None:
        from src.services import sound

        sound.menu_key(key)
    if state.ui.rebinding_control is not None:
        _rebind(key)
        return

    if root() == TITLE and depth() == 1:
        from src.engine import home

        if home.handle_key(key):
            return  # the home's NEWS and LEADERBOARD panels (LEFT / RIGHT)

    entry = state.ui.menu_stack[-1]
    screen = SCREENS[entry[0]]
    items = screen.items()

    if screen.content and key in ('UP', 'DOWN'):
        # Text pages scroll (the view keeps the offset within the page)
        scroll = state.ui.page_scroll
        scroll[screen.content] = max(0, scroll.get(screen.content, 0) + (1 if key == 'DOWN' else -1))
        return
    if key in ('UP', 'DOWN'):
        step = 1 if key == 'DOWN' else -1
        entry[1] = (entry[1] + step) % len(items)
        _skip_info(entry, items, step)
    elif key in ('LEFT', 'RIGHT'):
        item = items[entry[1]]
        if item.on_change:
            item.on_change(1 if key == 'RIGHT' else -1)
    elif key == 'ENTER':
        _activate(items[entry[1]])
    elif depth() > 1:
        if key == 'ESC':
            _back()
    elif root() == PAUSE and key in ('ESC', 'p', 'P'):
        handle_pause()  # resume
