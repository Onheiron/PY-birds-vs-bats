"""The tutorial tip drawn over the playfield (src/engine/tutorial.py), and blinking pointers
at what it talks about (the cursor, a bird, an obstacle, the gear, the wave card...)."""

import time

from src import i18n
from src.core import constants, state
from src.entities.sprites import YELLOW
from src.ui import controls
from src.ui.colors import MENU_BORDER_COLOR
from src.ui.layers.choice import _wrap
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT

TEXT = '\033[38;5;250m'
DIM = '\033[38;5;244m'


POINTER = '\033[1;38;5;226m'


def _targets(focus):
    """Screen boxes (x, y, w) the tip points at."""
    from src.ui import anchors

    if not focus:
        return []
    kind, *args = focus
    lanes = constants.layout.lane_positions
    birds = state.birds
    floor_y = constants.layout.height + HEADER_HEIGHT

    def bird_box(i):
        if i is None or i >= len(birds.colors) or birds.lost[i]:
            return None
        return (GAME_X_OFFSET + lanes[birds.random_lanes[i]] - 1, int(birds.y[i]) + HEADER_HEIGHT, 3)

    if kind == 'cursor':
        return [(GAME_X_OFFSET + lanes[state.player.lane] - 1, floor_y + 1, 3)]
    if kind == 'bird':
        return [b for b in [bird_box(args[0])] if b]
    if kind == 'birds':
        return [b for b in (bird_box(i) for i in args[0]) if b]
    if kind == 'grade':
        i = args[0]
        if birds.lost[i]:
            return []
        return [(GAME_X_OFFSET + lanes[birds.random_lanes[i]] - 1, floor_y + 2, 3)]
    if kind == 'obstacle':
        for o in state.enemies.obstacles:
            if id(o) == args[0]:
                width = int(o.get('sprite_width', 3) or 3)
                return [(GAME_X_OFFSET + lanes[o['lane']] - width // 2, int(o['y_pos']) + HEADER_HEIGHT, width)]
        return []
    if kind == 'anchor':
        box = anchors.get(args[0])
        if box:
            x, y, w, h = box
            return [(x, y + h // 2, w)]
    return []


def draw_pointers(fb, tip):
    """▶ ◀ either side of what the tip is about, blinking (real time: the game is held)."""
    if int(time.monotonic() * 3) % 2:
        return
    for x, y, w in _targets(tip.get('focus')):
        if x - 2 >= 0:
            fb.put_string(x - 2, y, '▶', POINTER)
        fb.put_string(x + w + 1, y, '◀', POINTER)


def draw_tip(fb):
    tip = state.ui.tip
    if tip is None or state.game.paused:
        return
    width = min(constants.layout.width - 2, 60)
    x = GAME_X_OFFSET + (constants.layout.width - width) // 2
    lines = _wrap(controls.hint(tip['text']), width - 4)
    footer = controls.hint('{ok} got it   {skip} skip the tutorial')
    height = len(lines) + 5
    # Out of the way of what it points at: low when that is high, high otherwise
    targets = _targets(tip.get('focus'))
    if any(t[1] < HEADER_HEIGHT + constants.layout.height // 2 for t in targets):
        y = HEADER_HEIGHT + constants.layout.height - height - 2
    else:
        y = HEADER_HEIGHT + 1
    for row in range(y, y + height):
        fb.put_string(x, row, ' ' * width)
    fb.put_string(x, y, '╔' + '═' * (width - 2) + '╗', MENU_BORDER_COLOR)
    rows = [(i18n.center(i18n.tr(tip['title'].upper()), width - 2), YELLOW), ('', TEXT)]
    rows += [(f' {line}', TEXT) for line in lines]
    rows += [(i18n.center(footer, width - 2), DIM)]
    for n, (text, color) in enumerate(rows, start=1):
        fb.put(x, y + n, '║', MENU_BORDER_COLOR)
        fb.put_string(x + 1, y + n, i18n.pad(text, width - 2), color)
        fb.put(x + width - 1, y + n, '║', MENU_BORDER_COLOR)
    fb.put_string(x, y + len(rows) + 1, '╚' + '═' * (width - 2) + '╝', MENU_BORDER_COLOR)
    draw_pointers(fb, tip)  # over everything, the box included
