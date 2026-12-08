"""The Christmas look (src/engine/winter.py): falling snowflakes, the snow piled on the floor.

Drawing never uses the game's random numbers (a replay must play the same): the flakes come
from a hash of their column and of the time.
"""

from src.core import constants, state
from src.engine import clock, winter
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT

SNOW = '\033[38;5;231m'
FLAKE = '\033[38;5;255m'
FLAKES = ('*', '·', '+', '.')


def _hash(*values):
    h = 2166136261
    for v in values:
        h = ((h ^ (int(v) & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    return h


def snowflakes(fb, x0, y0, width, height, t, density=0.04, color=FLAKE, skip=None):
    """Flakes drifting down over a box (x0, y0, width, height) at time ``t`` (s); cells where
    ``skip(x, y)`` is true are left as they are."""
    step = int(t * 4)  # a row every quarter of a second
    for x in range(width):
        seed = _hash(x0 + x, 7)
        if seed % 1000 >= density * 1000 * 4:
            continue
        speed = 1 + seed % 2
        for k in range(1 + seed % 3):
            y = (seed // 7 + k * (height // 3 + 1) + step * speed // 2) % height
            if skip and skip(x0 + x, y0 + y):
                continue
            fb.put(x0 + x, y0 + y, FLAKES[(seed + k) % len(FLAKES)], color)


def draw_snow(fb):
    """In the Christmas challenge: the flakes of a snowfall, the snow piled on each lane."""
    if not winter.active():
        return
    if winter.snowing():
        snowflakes(fb, GAME_X_OFFSET, HEADER_HEIGHT, constants.layout.width, constants.layout.height, clock.now())
    snow = state.hazards.snow or []
    positions = constants.layout.lane_positions
    gap = (positions[1] - positions[0]) if len(positions) > 1 else 4
    floor = constants.layout.height - 1
    for lane in range(len(snow)):
        left = positions[lane] - gap // 2
        for k in range(winter.snow_rows(lane)):  # exactly the rows that raise the floor
            fb.put_string(GAME_X_OFFSET + left, floor - k + HEADER_HEIGHT, '█' * gap, SNOW)
