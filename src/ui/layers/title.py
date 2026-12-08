"""Title screen: the home.

    logo                                                        v<version>
    ┌ MAIN MENU ┐ ┌ NEWS ──────────────┐ ┌ LEADERBOARD ───────┐
    │ entries   │ │ version, update,   │ │ this week, the     │
    │ ❖ feathers│ │ what's new         │ │ difficulty chosen  │
    └───────────┘ └────────────────────┘ └────────────────────┘
    ┌ FLOCK ───────────────────────────────────────────────────┐
    │ starting lanes            │ feathers, upgrades, birds    │
    └──────────────────────────────────────────────────────────┘

Every text is cut to its box: nothing ever runs out of it. Submenus open over
the home (src/ui/layers/menus.py).
"""

import time

from src import __version__, i18n
from src.core import state
from src.engine import home, menus, winter
from src.entities.sprites import GREEN, YELLOW
from src.ui import controls, terminal
from src.ui.colors import MENU_BORDER_COLOR, MENU_SELECTED_COLOR
from src.ui.framebuffer import get_framebuffer
from src.ui.layers.menus import draw_screen, title_style
from src.ui.layers.winter import snowflakes
from src.ui.layout import TOTAL_HEIGHT, TOTAL_WIDTH

# ASCII art logo for title screen
TITLE_LOGO = [
    "    ▄▄▄                                          ▄▄▄                 ",
    "   ██▀▀█▄            █▄                         ██▀▀█▄       █▄      ",
    "   ██ ▄█▀ ▀▀ ▄       ██                         ██ ▄█▀      ▄██▄     ",
    "   ██▀▀█▄ ██ ████▄▄████ ▄██▀█  ▀█▄ ██▀▄██▀█     ██▀▀█▄ ▄▀▀█▄ ██ ▄██▀█",
    " ▄ ██  ▄█ ██ ██   ██ ██ ▀███▄   ██▄██ ▀███▄   ▄ ██  ▄█ ▄█▀██ ██ ▀███▄",
    " ▀██████▀▄██▄█▀  ▄█▀████▄▄██▀    ▀█▀ █▄▄██▀   ▀██████▀▄▀█▄██▄███▄▄██▀",
]
DIM = '\033[38;5;244m'
TEXT = '\033[38;5;250m'
CYAN = '\033[38;5;80m'
FEATHER = '\033[1;38;5;223m'

LOGO_Y = 1
BOXES_Y = 9
BOXES_H = 15
MENU_X, MENU_W = 1, 31
NEWS_X, NEWS_W = 33, 42
BOARD_X, BOARD_W = 76, 40
STRIP_Y, STRIP_H = 25, 10


def text(fb, x, y, value, width, color=''):
    """``value`` at (x, y), cut to ``width`` columns."""
    if width > 0:
        fb.put_string(x, y, i18n.clip(i18n.tr(str(value)), width), color)


def box(fb, x, y, w, h, title, focused=False):
    """A framed box; the panel LEFT / RIGHT moved to (``focused``) is framed brighter."""
    border = MENU_SELECTED_COLOR if focused else MENU_BORDER_COLOR
    fb.put_string(x, y, '╔' + '═' * (w - 2) + '╗', border)
    for row in range(1, h - 1):
        fb.put(x, y + row, '║', border)
        fb.put_string(x + 1, y + row, ' ' * (w - 2))
        fb.put(x + w - 1, y + row, '║', border)
    fb.put_string(x, y + h - 1, '╚' + '═' * (w - 2) + '╝', border)
    if not focused and winter.theme_on():
        _candy_frame(fb, x, y, w, h)
    label = i18n.clip(f' {i18n.tr(title)} ', w - 4)
    fb.put_string(x + (w - i18n.width(label)) // 2, y, label, MENU_SELECTED_COLOR if focused else YELLOW)


# The Christmas theme (src/engine/winter.py): red and green frames, a red logo, snow
XMAS_RED = '\033[38;5;160m'
XMAS_GREEN = '\033[38;5;34m'


def _candy_frame(fb, x, y, w, h):
    """The frame of a box in red and green stretches, as a candy cane."""
    top = '╔' + '═' * (w - 2) + '╗'
    bottom = '╚' + '═' * (w - 2) + '╝'
    cells = [(x + i, y, top[i]) for i in range(w)] + [(x + w - 1, y + r, '║') for r in range(1, h - 1)]
    cells += [(x + w - 1 - i, y + h - 1, bottom[w - 1 - i]) for i in range(w)]
    cells += [(x, y + h - 2 - r, '║') for r in range(h - 2)]
    for n, (cx, cy, char) in enumerate(cells):
        fb.put(cx, cy, char, XMAS_RED if n // 3 % 2 == 0 else XMAS_GREEN)  # the title goes over it


def wrap(line, width):
    return i18n.wrap(line, width)


def render_title_screen():
    """Render the home: logo, main menu, news, leaderboard, flock, and any open submenu."""
    fb = get_framebuffer()
    fb.clear()
    festive = winter.theme_on()
    if festive:  # snow falling behind the boxes (they are drawn over it)
        snowflakes(fb, 0, 0, TOTAL_WIDTH, TOTAL_HEIGHT - 1, time.monotonic())

    logo_width = max(len(line) for line in TITLE_LOGO)
    logo_x = max(0, (TOTAL_WIDTH - logo_width) // 2)
    for i, line in enumerate(TITLE_LOGO):
        fb.put_string(logo_x, LOGO_Y + i, line, XMAS_RED if festive else YELLOW)
    _draw_version(fb, logo_x + logo_width, LOGO_Y + len(TITLE_LOGO))

    if menus.root() != menus.TITLE:
        menus.open_title()
    stack = state.ui.menu_stack
    selected = stack[0][1]
    _draw_main_menu(fb, selected)
    _draw_news(fb)
    _draw_board(fb)
    _draw_flock(fb)

    items = menus.SCREENS[menus.TITLE].items()
    if len(stack) == 1:
        # LEFT/RIGHT change NEW GAME's difficulty, else move between the panels
        if home.focus == 'news':
            hint = controls.hint("{navigate} Scroll the news  {change} Panels  {back} Menu")
        elif home.focus == 'board':
            hint = controls.hint("{navigate} Pick a game  {select} Watch its replay  {change} Panels")
        elif items[selected].on_change:
            hint = controls.hint("{navigate} Navigate  {change} Difficulty  {select} Start")
        else:
            hint = controls.hint("{navigate} Navigate  {change} News, leaderboard  {select} Select")
        text(fb, max(0, (TOTAL_WIDTH - i18n.width(hint)) // 2), TOTAL_HEIGHT - 1, hint, TOTAL_WIDTH, MENU_BORDER_COLOR)
    else:
        # Submenus open as an overlay on top of the home
        draw_screen(fb, title_style(BOXES_Y), menus.current_screen(), menus.cursor())

    terminal.write_frame(fb.render())


# --------------------------------------------------------------------------- the version


def version_line():
    """The version running, and where its update is (src/services/updater.py)."""
    from src.services import updater

    status = updater.status
    state_, version = status.get('state'), status.get('version')
    if state_ == 'available':
        return f'v{__version__}  ·  update {version} available', YELLOW
    if state_ == 'downloading':
        return f'v{__version__}  ·  downloading {version}: {int(status.get("progress", 0) * 100)}%', YELLOW
    if state_ == 'ready':
        return f'v{__version__}  ·  {version} ready: RESTART', YELLOW
    if state_ == 'failed':
        return f'v{__version__}  ·  update failed: {status.get("error") or ""}', MENU_BORDER_COLOR
    if state_ == 'check_failed':
        return f'v{__version__}  ·  no update check ({status.get("error") or "offline"})', MENU_BORDER_COLOR
    return f'v{__version__}', MENU_BORDER_COLOR


# The badge of a canary or beta build next to its version: which app this is, at a glance
CHANNEL_BADGES = {
    'canary': (' CANARY ', '\033[1;97;48;2;255;64;160m', '\033[38;2;255;64;160m'),  # the icon's magenta
    'alpha': (' CANARY ', '\033[1;97;48;2;255;64;160m', '\033[38;2;255;64;160m'),
    'beta': (' BETA ', '\033[1;30;48;2;0;160;210m', '\033[38;2;0;160;210m'),  # the icon's cyan
}


def _draw_version(fb, right, y):
    from src.core import channel

    value, color = version_line()
    value = i18n.tr(value)
    x = max(0, right - i18n.width(value))
    badge = CHANNEL_BADGES.get(channel.of())
    if badge:
        text, badge_color, version_color = badge
        if color == MENU_BORDER_COLOR:  # no update news: the version in the channel's colour
            color = version_color
        fb.put_string(max(0, x - len(text) - 1), y, text, badge_color)
    fb.put_string(x, y, value, color)


# --------------------------------------------------------------------------- the boxes


def _draw_main_menu(fb, selected):
    box(fb, MENU_X, BOXES_Y, MENU_W, BOXES_H, 'MAIN MENU', home.focus == 'menu')
    inner = MENU_W - 4
    items = menus.SCREENS[menus.TITLE].items()
    # More items than rows: the list scrolls with the cursor (arrows mark what is hidden)
    rows = BOXES_H - 4
    first = 0 if selected < rows else min(selected - rows + 1, len(items) - rows)
    if first > 0:
        fb.put_string(MENU_X + MENU_W - 3, BOXES_Y + 1, '▲', TEXT)
    if first + rows < len(items):
        fb.put_string(MENU_X + MENU_W - 3, BOXES_Y + rows, '▼', TEXT)
    for row, item in enumerate(items[first : first + rows]):
        i = first + row
        # A value with LEFT / RIGHT (NEW GAME's difficulty) is shown; others are in the submenus
        name = i18n.tr(item.name)
        label = f'{name}  < {i18n.tr(str(item.value()))} >' if item.value and item.on_change else name
        if item.value and not item.on_change and item.kind == 'option':
            label = f'{name}  {i18n.tr(str(item.value()))}'  # UPDATING 45%
        on = i == selected
        color = (MENU_SELECTED_COLOR if home.focus == 'menu' else YELLOW) if on else TEXT
        text(fb, MENU_X + 2, BOXES_Y + 1 + row, ('▶ ' if on else '  ') + label, inner - 1, color)
    feathers = (state.meta.profile or {}).get('gold', 0)
    text(fb, MENU_X + 2, BOXES_Y + BOXES_H - 2, f'❖ {feathers} feathers', inner, FEATHER)


def _bullet(note, width):
    parts = wrap(note, width - 2)
    return [('• ' if i == 0 else '  ') + part for i, part in enumerate(parts)]


def _draw_news(fb):
    """The update, then one page per version of the changelog (LEFT / RIGHT here, UP / DOWN scroll)."""
    from src.services import updater

    pages = home.news_pages()
    page = min(home.news_page, max(0, len(pages) - 1))
    title = f'NEWS {page + 1}/{len(pages)}' if len(pages) > 1 else 'NEWS'
    box(fb, NEWS_X, BOXES_Y, NEWS_W, BOXES_H, title, home.focus == 'news')
    inner = NEWS_W - 4
    status = updater.status
    lines = []
    if page == 0:
        if status.get('state') in ('available', 'downloading', 'ready'):
            lines.append((f"v{status['version']} is out: UPDATE", YELLOW))
            for note in status.get('notes') or []:
                lines += [(part, TEXT) for part in _bullet(note, inner)]
        else:
            lines.append((f'v{__version__} · up to date ✓' if updater.enabled() else f'v{__version__}', GREEN))
        lines.append(('', ''))
    if pages:
        version, notes = pages[page]
        lines.append((f"WHAT'S NEW IN {version}" if page else "WHAT'S NEW", YELLOW))
        for note in notes or ['-']:
            lines += [(part, TEXT) for part in _bullet(note, inner)]
    else:
        lines.append(('See CHANGELOG.md', TEXT))
    rows = BOXES_H - 2
    home.news_view.update(rows=rows, lines=len(lines))
    first = max(0, min(home.news_scroll, len(lines) - rows))
    for i, (value, color) in enumerate(lines[first : first + rows]):
        text(fb, NEWS_X + 2, BOXES_Y + 1 + i, value, inner, color)
    if first > 0:
        fb.put_string(NEWS_X + NEWS_W - 2, BOXES_Y + 1, '▲', TEXT)
    if first + rows < len(lines) or page + 1 < len(pages):
        fb.put_string(NEWS_X + NEWS_W - 2, BOXES_Y + rows, '▼', TEXT)


def _draw_board(fb):
    from src.engine.menus import DIFFICULTY_NAMES
    from src.services import online

    box(fb, BOARD_X, BOXES_Y, BOARD_W, BOXES_H, 'LEADERBOARD', home.focus == 'board')
    inner = BOARD_W - 4
    x, y = BOARD_X + 2, BOXES_Y + 1
    from src.core import season

    text(fb, x, y, f'{season.label()} · {DIFFICULTY_NAMES[state.settings.difficulty]}', inner, CYAN)
    entries = online.board()
    if entries == 'offline':
        text(fb, x, y + 2, 'Offline: no leaderboard.', inner, DIM)
        text(fb, x, y + 3, 'SETTINGS > ONLINE', inner, DIM)
        return
    if entries is None:
        text(fb, x, y + 2, 'Loading...', inner, DIM)
        return
    if not entries:
        text(fb, x, y + 2, 'Nobody yet this week:', inner, TEXT)
        text(fb, x, y + 3, 'be the first!', inner, TEXT)
        return
    from src.engine import replays
    from src.engine.menus import OLD_MARK

    mine = (online.account() or {}).get('uid')
    text(fb, x, y + 1, f"{'#':>3}  {'NAME':<12}{'SCORE':>10}  LV", inner, DIM)
    picked = min(home.board_cursor, len(entries[: home.BOARD_ROWS]) - 1) if home.focus == 'board' else None
    for rank, entry in enumerate(entries[: home.BOARD_ROWS], 1):
        me = entry.get('uid') == mine
        on = picked == rank - 1
        mark = '▶' if on else '>' if me else ' '
        row = f"{mark}{rank:>2}  {str(entry.get('name', '?'))[:11]:<12}"
        row += f"{int(entry.get('score', 0)):>10,}  {entry.get('level', '')}"
        if not replays.playable(replays.of_app_version(str(entry.get('version', '0')))):
            row = f'{row:<{inner - 1}}{OLD_MARK}'  # played with other rules: no replay (as in REPLAYS)
        color = MENU_SELECTED_COLOR if on else YELLOW if me else TEXT
        text(fb, x, y + 1 + rank, row, inner, color)
    best = next((i for i, e in enumerate(entries, 1) if e.get('uid') == mine), None)
    if best:
        text(fb, x, BOXES_Y + BOXES_H - 2, f"Your best: #{best} · {int(entries[best - 1]['score']):,}", inner, YELLOW)


def _draw_flock(fb):
    from src.engine import meta
    from src.entities.bird_types import BirdType, get_color_for_bird_type

    box(fb, MENU_X, STRIP_Y, TOTAL_WIDTH - 2, STRIP_H, 'FLOCK')
    profile = state.meta.profile or meta.new_profile()
    lanes = meta.formation() if state.meta.profile else None
    shown = lanes or meta.default_flock()
    text(fb, 3, STRIP_Y + 1, 'STARTING LANES' + ('' if lanes else ' · random'), 55, YELLOW)
    for lane, bird in enumerate(shown):
        x = 4 + lane * 6
        color = get_color_for_bird_type(bird)
        fb.put_string(x, STRIP_Y + 3, ' . ', color)
        fb.put_string(x, STRIP_Y + 4, '/W\\', color)
        fb.put_string(x, STRIP_Y + 6, f' {lane + 1}', DIM)
    text(fb, 3, STRIP_Y + 8, 'FLOCK > FORMATIONS to set them', 55, DIM)

    x, width = 58, TOTAL_WIDTH - 2 - 58 - 2
    last = profile.get('last_run')
    text(fb, x, STRIP_Y + 1, 'FEATHERS', width, YELLOW)
    text(fb, x, STRIP_Y + 2, f'❖ {profile.get("gold", 0)} to spend', width, FEATHER)
    if last:
        line = f"last run: +{last['reward']} (level {last['level']}, {last['bosses']} bosses, {last['bats']} bats)"
        text(fb, x, STRIP_Y + 3, line, width, TEXT)
    owned = top = 0
    bars = []
    for branch in menus._branches() if state.meta.profile else []:
        ids = menus._upgrade_ids(branch)
        have = sum(meta.level_of(u) for u in ids)
        most = sum(len(meta._as_dict(meta.upgrades()[u]).get('costs', [])) for u in ids)
        owned, top = owned + have, top + most
        filled = round(4 * have / most) if most else 0
        bars.append(f"{i18n.pad(i18n.tr(branch), 6)} {'█' * filled}{'▒' * (4 - filled)}")
    text(fb, x, STRIP_Y + 5, f'UPGRADES  {owned}/{top} levels', width, YELLOW)
    for row in range(0, min(len(bars), 8), 4):
        text(fb, x, STRIP_Y + 6 + row // 4, '  '.join(bars[row : row + 4]), width, TEXT)
    names = [n for n in dir(BirdType) if n.isupper()]
    found = sum(1 for n in names if getattr(BirdType, n) in set(state.discovery.birds))
    text(fb, x, STRIP_Y + 8, f'BIRDS  {found}/{len(names)} discovered', width, YELLOW)
