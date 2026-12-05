"""Menu drawing: one box renderer for every screen of the menu tree.

The tree itself (screens, items, actions) lives in src/engine/menus.py. Here a
``MenuStyle`` describes where a menu sits and how wide its labels are, which
is all that differs between the pause menu (right panel) and the title screen
(centered overlay).
"""

from dataclasses import dataclass, replace

from src.core import constants, state
from src.engine import menus
from src.entities.sprites import YELLOW
from src.i18n import center, clip, pad, tr, wrap
from src.i18n import width as cells
from src.ui import pages
from src.ui.colors import MENU_ARROW_COLOR, MENU_BORDER_COLOR, MENU_NORMAL_COLOR, MENU_SELECTED_COLOR
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT, SIDE_PANEL_WIDTH, TOTAL_HEIGHT, TOTAL_WIDTH

# Templates: {action} becomes its label in the active control profile (src/ui/controls.py)
HINTS = {
    'change': "{navigate} Navigate  {change} Change  {select} Select",
    'select': "{navigate} Navigate  {select} Select  {back} Back",
    'controls': "{navigate} Navigate  {rebind} Rebind  {back} Back",
    'rebinding': "Press new key...  ESC Cancel",
    'root': "{navigate} Navigate  {select} Select",
    'page': "{scroll} Scroll  {select} or {back} Back",
    'formation': "{navigate} Lane  {select} Pick / swap  {change} Bird  {back} Back",
}


def hint_text(name):
    from src.ui import controls

    return controls.hint(HINTS[name])


@dataclass(frozen=True)
class MenuStyle:
    x: int
    y: int
    width: int
    label_width: int  # column where option values ("< ON >") start
    slot_separator: str  # between a slot name and its details
    empty_separator: str  # between a slot name and "(empty)"
    center_hint: bool


def pause_style():
    """Pause menu: fills the right panel below the level signs."""
    right_start = GAME_X_OFFSET + constants.layout.width
    return MenuStyle(
        x=right_start + 1,
        y=HEADER_HEIGHT + 8,
        width=SIDE_PANEL_WIDTH - 2,
        label_width=16,
        slot_separator=' ',
        empty_separator='  ',
        center_hint=False,
    )


def title_style(y):
    """Title screen submenus: a 30-column box centered under the logo."""
    width = 30
    return MenuStyle(
        x=(TOTAL_WIDTH - width) // 2,
        y=y,
        width=width,
        label_width=14,
        slot_separator=': ',
        empty_separator=': ',
        center_hint=True,
    )


def item_text(item, style):
    """The text of a menu line, laid out according to the item kind."""
    label = tr(item.name)
    if item.kind == 'option':
        name = label if cells(label) < style.label_width else clip(label, style.label_width - 2) + '…'
        return f"{pad(name, style.label_width)}< {tr(str(item.value()))} >"
    if item.kind == 'binding':
        return f"{pad(label, 16)}{item.value():>5}"
    if item.kind == 'slot':
        details = item.value()
        if details is None:
            return f"{label}{style.empty_separator}{tr('(empty)')}"
        level, date = details
        return f"{label}{style.slot_separator}Lv{level} {date}"
    return label


def screen_hint(screen):
    if screen.hint == 'controls' and state.ui.rebinding_control is not None:
        return hint_text('rebinding')
    return hint_text(screen.hint)


def _put_hint(fb, style, y, hint):
    if style.center_hint:
        fb.put_string(max(0, (TOTAL_WIDTH - cells(hint)) // 2), y, hint, MENU_BORDER_COLOR)
    else:
        fb.put_string(style.x, y, clip(hint, style.width), MENU_BORDER_COLOR)


def draw_box(fb, style, title, lines, selected, hint):
    """A bordered menu: title, one line per option (selected one marked), hint."""
    x, y, width = style.x, style.y, style.width
    inner = width - 2
    text_width = width - 4

    fb.put_string(x, y, "╔" + "═" * inner + "╗", MENU_BORDER_COLOR)
    y += 1
    fb.put(x, y, '║', MENU_BORDER_COLOR)
    fb.put_string(x + 1, y, center(tr(title), inner), YELLOW)
    fb.put(x + width - 1, y, '║', MENU_BORDER_COLOR)
    y += 1
    fb.put_string(x, y, "╠" + "═" * inner + "╣", MENU_BORDER_COLOR)
    y += 1

    for i, text in enumerate(lines):
        fb.put(x, y, '║', MENU_BORDER_COLOR)
        if i == selected:
            fb.put(x + 1, y, '>', MENU_ARROW_COLOR)
            fb.put_string(x + 2, y, pad(f" {text}", text_width + 1), MENU_SELECTED_COLOR)
        else:
            fb.put_string(x + 1, y, pad(f"  {text}", text_width + 2), MENU_NORMAL_COLOR)
        fb.put(x + width - 1, y, '║', MENU_BORDER_COLOR)
        y += 1

    fb.put_string(x, y, "╚" + "═" * inner + "╝", MENU_BORDER_COLOR)
    _put_hint(fb, style, y + 1, hint)


def _wrap_line(line, room):
    """A page line in lines that fit ``room`` cells, its indent kept (coloured lines as they are)."""
    if '\x1b[' in line or cells(line) <= room:
        return [line]
    indent = line[: len(line) - len(line.lstrip(' '))]
    return [indent + part for part in wrap(line, max(4, room - len(indent)))]


def draw_page(fb, style, content):
    """A text page (guide, Bird-Dex...), drawn wider than the menu it opens from."""
    page = pages.page(content)
    from src.ui import controls

    # Pages name controls as {action}: the labels of the active profile
    lines = [controls.hint(line) if '{' in line else tr(line) for line in page['lines']]

    in_panel = style.x >= GAME_X_OFFSET + constants.layout.width  # the pause menu, in the right panel
    width = style.width if in_panel else min(40, style.width + 10)
    x = style.x if in_panel else style.x - 5
    y = style.y
    inner = width - 2
    text_width = width - 4
    lines = [part for line in lines for part in _wrap_line(line, text_width)]

    # Long pages scroll: show what fits above the bottom of the screen
    visible = max(4, TOTAL_HEIGHT - y - 7)
    top = max(0, min(state.ui.page_scroll.get(content, 0), len(lines) - visible))
    state.ui.page_scroll[content] = top
    more_above, more_below = top > 0, top + visible < len(lines)
    lines = lines[top : top + visible]

    # Blank the area first so the menu underneath does not show through
    for clear_y in range(y, y + len(lines) + 9):
        fb.fill(x if in_panel else x - 2, clear_y, width if in_panel else width + 4)

    fb.put_string(x, y, "╔" + "═" * inner + "╗", MENU_BORDER_COLOR)
    y += 1
    fb.put(x, y, '║', MENU_BORDER_COLOR)
    fb.put_string(x + 1, y, center(tr(page['title']), inner), YELLOW)
    fb.put(x + width - 1, y, '║', MENU_BORDER_COLOR)
    y += 1
    fb.put_string(x, y, "╠" + "═" * inner + "╣", MENU_BORDER_COLOR)
    y += 1

    for line in lines:
        fb.put(x, y, '║', MENU_BORDER_COLOR)
        if '\x1b[' in line:
            # Coloured entries: their escape codes take no room on screen
            fb.put_string(x + 1, y, f" {line}", MENU_NORMAL_COLOR)
        else:
            fb.put_string(x + 1, y, pad(f" {line}", text_width + 1), MENU_NORMAL_COLOR)
        fb.put(x + width - 1, y, '║', MENU_BORDER_COLOR)
        y += 1

    fb.put_string(x, y, "╠" + "═" * inner + "╣", MENU_BORDER_COLOR)
    if more_above:
        fb.put(x + width - 1, style.y + 3, '▲', YELLOW)
    if more_below:
        fb.put(x + width - 1, y - 1, '▼', YELLOW)
    y += 1
    # The only option, always selected
    fb.put(x, y, '║', MENU_BORDER_COLOR)
    fb.put(x + 1, y, '>', MENU_ARROW_COLOR)
    fb.put_string(x + 2, y, pad(f" < {tr('BACK')}", text_width + 1), MENU_SELECTED_COLOR)
    fb.put(x + width - 1, y, '║', MENU_BORDER_COLOR)
    y += 1
    fb.put_string(x, y, "╚" + "═" * inner + "╝", MENU_BORDER_COLOR)
    fb.put_string(x, y + 1, clip(hint_text('page'), width), MENU_BORDER_COLOR)


def layout(style, items):
    """The style and the lines of a screen's items: option values share a column, and a line
    too wide for the box (an upgrade's name, level and cost) widens a centred box, or else
    shortens the names, so the values stay in view."""
    # Long option names push every option value of the screen to the same column
    longest = max((cells(tr(item.name)) + 1 for item in items if item.kind == 'option'), default=0)
    if longest > style.label_width:
        style = replace(style, label_width=longest)
    lines = [item_text(item, style) for item in items]
    longest_line = max((cells(line) for line in lines), default=0)
    if longest_line > style.width - 4:
        # Too wide for the box (an upgrade's name, level and cost): a centred box grows to fit;
        # one that cannot (the pause panel) shortens the names so the values stay in view
        if style.center_hint:
            width = min(longest_line + 4, TOTAL_WIDTH - 2)
            style = replace(style, width=width, x=(TOTAL_WIDTH - width) // 2)
        if longest_line > style.width - 4:
            cut = longest_line - (style.width - 4)
            style = replace(style, label_width=max(6, style.label_width - cut))
            lines = [item_text(item, style) for item in items]
    return style, lines


def draw_screen(fb, style, screen, selected):
    """Draw any screen of the menu tree with the given style."""
    if screen.content:
        draw_page(fb, style, screen.content)
        return
    style, lines = layout(style, screen.items())
    hint = menus.upgrade_hint(screen.id, selected) if screen.hint == 'upgrade' else screen_hint(screen)
    draw_box(fb, style, screen.title, lines, selected, hint)


def draw_pause_overlay(fb):
    """'PAUSED' over the playfield and the pause menu in the right panel."""
    if not state.game.paused:
        return

    pause_y = constants.layout.height // 2 + HEADER_HEIGHT
    pause_x = max(0, (constants.layout.width // 2) - 3)
    fb.put_string(GAME_X_OFFSET + pause_x, pause_y, tr("PAUSED"), YELLOW)

    style = pause_style()
    if menus.root() != menus.PAUSE:
        # Paused before the menu opened: show its first page
        draw_box(
            fb, style, 'PAUSED', [tr(item.name) for item in menus.SCREENS[menus.PAUSE].items()], 0, hint_text('root')
        )
        return

    screen = menus.current_screen()
    if menus.depth() == 1:
        lines = [tr(item.name) for item in screen.items()]
        draw_box(fb, style, screen.title, lines, menus.cursor(), hint_text('root'))
    else:
        draw_screen(fb, style, screen, menus.cursor())
