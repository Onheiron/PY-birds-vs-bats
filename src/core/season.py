"""The season of this build: its leaderboards (docs/publishing.md, "Seasons").

A season is a set of rules (REPLAY_VERSION) and of feature flags; a build gets its number
when it is made (tools/set_flags.py writes src/build_info.py). Games played with the sources
(no build_info) have no season: their leaderboards are those of their rules, ALL TIME.
"""

try:
    from src import build_info as _build
except ImportError:  # the sources
    _build = None


def number():
    """This build's season (1, 2...), or None."""
    value = getattr(_build, 'SEASON', None)
    return int(value) if value is not None else None


def build_features():
    """{flag: on} written into this build, or None (the sources: config.yml's)."""
    value = getattr(_build, 'FEATURES', None)
    return dict(value) if isinstance(value, dict) else None


def label():
    """What the leaderboards are called: SEASON 3 (or ALL TIME, from the sources)."""
    n = number()
    return f'SEASON {n}' if n is not None else 'ALL TIME'
