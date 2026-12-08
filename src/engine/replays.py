"""Which recorded games this code can replay.

A recording (src/engine/recorder.py) holds the seed, the configuration and every key of a
game: replaying it runs the game again with the code at hand. The configuration comes with
the recording, so a change of numbers in config.yml never spoils a replay; a change in the
code that makes the same keys give another game does (bats moving another way, a new
random draw, a power working differently...).

``REPLAY_VERSION`` counts those changes. The recordings in tests/data/replays are played
again by the tests at every change (tests/test_replays.py): when one of them no longer ends
as it did, the code changed what a game does, and the change must come with a new
REPLAY_VERSION (with the app version it starts from in ``SINCE``) and new reference
recordings (tools/replay_goldens.py). Games of an older replay version can no longer be
watched; all the others can, whatever app version played them.

It is also the version of the rules: the leaderboards are kept per REPLAY_VERSION
(src/services/online.py board_id, tools/verify_runs.py boards_of), so games played with
other rules never meet. A change of the rules in the configuration (config.yml and the
difficulty files, except the sections in NOT_RULES) raises it too, although such a game still
replays: ``RULES_FINGERPRINT`` is the fingerprint of those rules, and tests/test_replays.py
fails when they change and it does not (then raise REPLAY_VERSION, set SINCE and the new
fingerprint).
"""

import hashlib
import json
from pathlib import Path

from src import __version__

REPLAY_VERSION = 28
# Replay version -> the first app version that plays games of it
# 2: a jumpscare's scream turns rising birds back; 3: smaller waves, frozen bats stand still;
# 4: the momentum gain by difficulty and world; 5: defense is armor, and shots meet armor;
# 6: Blue sprint and Yellow slow last 2 game seconds; 7: one Blue sprint per ascent;
# 8: the Patchwork takes its neighbours' best stats; 9: swamp flowers on half the obstacles;
# 10: the Purple charges only while UP is held on its lane; 11: the Purple's new shot;
# 12: the afflicters' rework; 13: frozen bats move slowly and stay on the field;
# 14: afflicters start at 30%, Berserk's frenzy crits; 15: virulent poison;
# 16: it corrodes 2 armor a second; 17: the Rock's inertia and stepped fall;
# 18: the Rock pushes only with inertia; 19: +10 speed an inertia;
# 20: +8 speed and +25% damage an inertia; 21: a new Cookie starts with no crumbs;
# 22: a Twister's tailwind counts in damage; 23: Twister damage 10;
# 24: Twister speed_damage 2.2; 25: the Stealth's power in game time; 26: Gold prestige 10;
# 27: ENTER puts the flock back in formation, a tip for every new kind of bird
# 28: an obstacle is gone when its bottom row reaches the starting line (any height); specialist cards
SINCE = {
    1: '2.6.4',
    2: '2.6.6',
    3: '2.6.7',
    4: '2.6.8',
    5: '2.7.1a1',
    6: '2.7.1a2',
    7: '2.7.1a3',
    8: '2.7.1a4',
    9: '2.7.1a5',
    10: '2.7.1a6',
    11: '2.7.1a7',
    12: '2.7.1a8',
    13: '2.7.1a9',
    14: '2.7.1a10',
    15: '2.7.1a11',
    16: '2.7.1a12',
    17: '2.7.1a13',
    18: '2.7.1a14',
    19: '2.7.1a15',
    20: '2.7.1a16',
    21: '2.7.1a17',
    22: '2.7.1a18',
    23: '2.7.1a19',
    24: '2.7.1a20',
    25: '2.7.1a21',
    26: '2.7.1a23',
    27: '2.7.3a1',
    28: '2.7.5a2',
}


# The configuration files with the rules (the weekly challenges have a leaderboard each)
RULES_FILES = ('config.yml', 'config_easy.yml', 'config_hard.yml', 'config_hell.yml', 'hardmode.yml')
# Sections of those files that are not rules: drawing, texts, online, rewards outside a game;
# and the feature flags with the sections of their own (FLAG_SECTIONS): code behind a flag that is
# off changes nothing, so REPLAY_VERSION is the game with every flag off. The flags on, with their
# sections, make the season of a channel instead (tools/set_flags.py, season_key)
FLAG_SECTIONS = ('christmas',)  # a flag's numbers: the config section named after it
NOT_RULES = (
    'background',
    'colors',
    'notifications',
    'game_over',
    'online',
    'achievements',
    'run_reward',
    'features',
    *FLAG_SECTIONS,
)
# The rules of the current REPLAY_VERSION (rules_fingerprint())
RULES_FINGERPRINT = '6b8937730d06db49'


def rules_fingerprint(root=None):
    """A fingerprint of the rules in the configuration (values only: comments and layout of
    the files do not count)."""
    import yaml

    root = Path(root) if root else Path(__file__).resolve().parents[2]
    rules = {}
    for name in RULES_FILES:
        data = yaml.safe_load((root / name).read_text(encoding='utf-8')) or {}
        rules[name] = {key: value for key, value in data.items() if key not in NOT_RULES}
    text = json.dumps(rules, sort_keys=True, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def board_prefix(rules=REPLAY_VERSION):
    """The part of a leaderboard's name that keeps its rules: r<REPLAY_VERSION>-."""
    return f'r{int(rules)}-'


def _tuple(version):
    from src.services.updater import version_tuple

    return version_tuple(version)


def of_app_version(app_version):
    """The replay version of the games an app version plays (0: before replay versions)."""
    found = 0
    for replay, first in sorted(SINCE.items()):
        if _tuple(app_version) >= _tuple(first):
            found = replay
    return found


def of_recording(data):
    """The replay version of a recording (its own field, else from its app version)."""
    return int(data.get('replay') or of_app_version(data.get('version', '0')))


def playable(replay_version):
    return int(replay_version) == REPLAY_VERSION


assert of_app_version(__version__) == REPLAY_VERSION, 'SINCE must name the app version of the current REPLAY_VERSION'
