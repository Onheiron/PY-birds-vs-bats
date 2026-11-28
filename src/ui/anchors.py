"""Where some things are drawn on screen this frame (for the tutorial's pointers).

Layers mark what they draw (``mark('gear', x, y, w, h)``); the tutorial layer, drawn
last, points at it.
"""

ANCHORS = {}


def mark(name, x, y, w=1, h=1):
    ANCHORS[name] = (x, y, w, h)


def get(name):
    return ANCHORS.get(name)


def clear(name):
    ANCHORS.pop(name, None)
