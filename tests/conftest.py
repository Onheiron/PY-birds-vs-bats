"""Test setup: an isolated home directory and a predictable environment.

The game reads its configuration at import time and stores saves under the
user's home, so both are pinned down before any game module is imported.
"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_home = tempfile.mkdtemp(prefix='bvb-test-home-')
os.environ['HOME'] = _home
os.environ['USERPROFILE'] = _home
os.environ['BVB_OFFLINE'] = '1'  # never reach the online leaderboards
os.environ.pop('COLORTERM', None)
os.environ.pop('BVB_THEME_PATH', None)

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


import copy  # noqa: E402

import pytest  # noqa: E402

_APP_STATE = {}  # the application's state (not a game's) as it was before the first test


@pytest.fixture(autouse=True)
def _fresh_application(tmp_path, monkeypatch):
    """Every test starts as a fresh install: its own home (saves, settings, recordings) and
    the application's state at its defaults, whatever the tests before it did."""
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setenv('USERPROFILE', str(home))
    from src.core import state

    names = ('settings', 'ui', 'meta', 'discovery')
    if not _APP_STATE:
        _APP_STATE.update({name: copy.deepcopy(vars(getattr(state, name))) for name in names})
    for name in names:
        namespace = vars(getattr(state, name))
        namespace.clear()
        namespace.update(copy.deepcopy(_APP_STATE[name]))
    yield
