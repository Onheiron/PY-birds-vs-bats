"""Release channels: canary, beta and release (docs/publishing.md).

The version says the channel (it comes from the git tag the build was made from):

- ``2.7.6.dev12``: canary, built from main after every green CI run (only the newest is kept);
- ``2.7.6b1`` (or ``rc1``): beta (only the newest is kept);
- ``2.7.6``: release (the three newest are kept);
- ``2.7.5a2``: alpha, the channel before canary (its builds update to the canary).

Each channel is an app of its own: its icon, its folder of saves, its leaderboards
(prefixed ``canary-`` / ``beta-``) and its own updates.
"""

import re

from src import __version__

CANARY, ALPHA, BETA, RELEASE = 'canary', 'alpha', 'beta', 'release'

# Rank of the pre-release kinds in a version: dev < a < b < rc < the release
_RANKS = {'dev': -1, 'a': 0, 'b': 1, 'rc': 2}
_VERSION = re.compile(r'(\d+(?:\.\d+){0,2})(?:\.?(dev|a|b|rc)(\d*))?')


def version_tuple(text):
    """'2.7.0' -> (2, 7, 0, 3, 0); '2.7.0a3' -> (2, 7, 0, 0, 3); '2.7.0.dev5' -> (2, 7, 0, -1, 5):
    dev, alpha, beta, rc, then the release."""
    match = _VERSION.match(str(text).strip().lstrip('vV'))
    if not match:
        return (0, 0, 0, 3, 0)
    numbers = [int(n) for n in match.group(1).split('.')][:3]
    numbers += [0] * (3 - len(numbers))
    pre, n = match.group(2), match.group(3)
    return (*numbers, _RANKS.get(pre, 3), int(n or 0) if pre else 0)


def of(version=__version__):
    """The channel of a version: canary, alpha, beta or release."""
    rank = version_tuple(version)[3]
    return {-1: CANARY, 0: ALPHA, 1: BETA, 2: BETA}.get(rank, RELEASE)


def prefix(version=__version__):
    """The prefix of the leaderboards of a version's channel: 'canary-', 'beta-', 'alpha-' or ''."""
    name = of(version)
    return '' if name == RELEASE else f'{name}-'


def save_dir_name(version=__version__):
    """The folder (in the home) of a channel's saves, profile and settings: .bvb, .bvb-canary..."""
    name = of(version)
    return '.bvb' if name == RELEASE else f'.bvb-{name}'


def icon_name(version=__version__):
    """The icon of a channel's builds (media/icons, tools/make_channel_icons.py)."""
    name = of(version)
    return {RELEASE: 'bvb', BETA: 'bvb_beta'}.get(name, 'bvb_canary')


def app_name(version=__version__):
    """The name of a channel's app: BVB, BVB Canary, BVB Beta."""
    name = of(version)
    return {RELEASE: 'BVB', BETA: 'BVB Beta'}.get(name, 'BVB Canary')
