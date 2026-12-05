"""The home's panels: LEFT / RIGHT move between MAIN MENU, NEWS and LEADERBOARD.

- MAIN MENU: UP / DOWN pick an entry (on NEW GAME, LEFT / RIGHT still change the
  difficulty: move to another entry to reach the panels);
- NEWS: one page per version of CHANGELOG.md, the newest first; UP / DOWN scroll
  it, past its end the next (older) version;
- LEADERBOARD: UP / DOWN pick a game, ENTER replays it (the verified games are
  archived on GitHub: src/services/online.py).

Only what the screen shows lives here: nothing of it is saved.
"""

from src.core import state
from src.engine.notifications import notify

PANELS = ('menu', 'news', 'board')
BOARD_ROWS = 9  # games of the leaderboard listed on the home

focus = 'menu'
news_page = 0  # index in news pages (0: the newest)
news_scroll = 0  # first line of the page shown
board_cursor = 0


def reset():
    global focus, news_page, news_scroll, board_cursor
    focus, news_page, news_scroll, board_cursor = 'menu', 0, 0, 0


def news_pages():
    """[(version, [notes])] of CHANGELOG.md, the newest first (the version running first of all)."""
    from src import __version__
    from src.ui import news

    pages = list(news.all_sections().items())
    current = str(__version__).lstrip('vV')
    for i, (version, _notes) in enumerate(pages):
        if version == current:
            return pages[i:] + pages[:i] if i else pages
    return pages


def board_entries():
    """The games listed on the home's leaderboard (a list, empty when there are none)."""
    from src.services import online

    entries = online.board('week')
    return entries[:BOARD_ROWS] if isinstance(entries, list) else []


def _menu_value_item():
    """Is the main menu's entry one with a value LEFT / RIGHT change (NEW GAME's difficulty)?"""
    from src.engine import menus

    stack = state.ui.menu_stack
    items = menus.SCREENS[menus.TITLE].items()
    return bool(items[stack[0][1] % len(items)].on_change)


def handle_key(key, lines_shown=None):
    """A key on the home (no submenu open); True when it was used here."""
    global focus, news_page, news_scroll, board_cursor
    if key in ('LEFT', 'RIGHT'):
        if focus == 'menu' and _menu_value_item():
            return False  # NEW GAME: the difficulty
        step = 1 if key == 'RIGHT' else -1
        index = max(0, min(len(PANELS) - 1, PANELS.index(focus) + step))
        focus = PANELS[index]
        return True
    if focus == 'menu':
        return False
    if key == 'ESC':
        focus = 'menu'
        return True
    if focus == 'news':
        if key in ('UP', 'DOWN'):
            _scroll_news(1 if key == 'DOWN' else -1)
        return True
    # the leaderboard
    entries = board_entries()
    if key in ('UP', 'DOWN') and entries:
        board_cursor = (board_cursor + (1 if key == 'DOWN' else -1)) % len(entries)
    elif key == 'ENTER' and entries:
        watch(entries[min(board_cursor, len(entries) - 1)])
    return True


# Lines of the news page shown at once and the lines of the page now (set by the title screen)
news_view = {'rows': 10, 'lines': 0}


def _scroll_news(step):
    global news_page, news_scroll
    pages = news_pages()
    if not pages:
        return
    rows, lines = news_view['rows'], news_view['lines']
    if step > 0:
        if news_scroll + rows < lines:
            news_scroll += 1
        elif news_page + 1 < len(pages):
            news_page, news_scroll = news_page + 1, 0
    elif news_scroll > 0:
        news_scroll -= 1
    elif news_page > 0:
        news_page, news_scroll = news_page - 1, 0


def watch(entry):
    """Replay a game of the leaderboard (from the archive of the verified games)."""
    from src.engine import replay_view, replays
    from src.services import online

    if not replays.playable(replays.of_app_version(entry.get('version', '0'))):
        notify('Played with another version of the game: it cannot be replayed.', title='Replay:')
        return
    data = online.board_recording(entry, state.settings.difficulty)
    if data is None:
        notify('Not archived yet: verified games are, in a few minutes.', title='Replay:')
        return
    if not replays.playable(replays.of_recording(data)):
        notify('Played with another version of the game: it cannot be replayed.', title='Replay:')
        return
    name = str(entry.get('name', '?'))[:12]
    replay_view.request(data, f"{name} {int(entry.get('score', 0)):,}")
