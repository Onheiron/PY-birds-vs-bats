"""Recorded games replay the same with today's code (src/engine/replays.py).

A failure here means the code now makes the same keys give another game: raise
REPLAY_VERSION in src/engine/replays.py (and SINCE: the app version it starts from), then
make new reference recordings with tools/replay_goldens.py.
"""

import gzip
import json
from pathlib import Path

import pytest

from src.core import state
from src.engine import replays
from src.sim import runner

GOLDENS = sorted((Path(__file__).parent / 'data' / 'replays').glob('*.json.gz'))


def test_there_are_reference_recordings_of_the_current_replay_version():
    assert GOLDENS
    for path in GOLDENS:
        assert path.name.startswith(f'v{replays.REPLAY_VERSION}-'), (
            f'{path.name}: make the references again (tools/replay_goldens.py)'
        )


@pytest.mark.parametrize('path', GOLDENS, ids=lambda p: p.name)
def test_a_reference_recording_ends_as_it_did(path):
    data = json.loads(gzip.decompress(path.read_bytes()))
    runner.replay(data)
    got = {
        'level': state.game.level,
        'score': int(state.game.score),
        'miles': state.game.miles,
        'lives': state.game.lives,
        'birds': [bool(x) for x in state.birds.lost],
    }
    assert got == data['result'], (
        'the code changed what a recorded game does: raise REPLAY_VERSION in src/engine/replays.py '
        'and run tools/replay_goldens.py'
    )


def test_a_change_of_the_rules_raises_the_replay_version():
    # The leaderboards are kept per REPLAY_VERSION: new rules in the configuration need a new
    # one (raise REPLAY_VERSION, set SINCE and RULES_FINGERPRINT to the value below)
    assert replays.rules_fingerprint() == replays.RULES_FINGERPRINT, (
        f'the rules changed: raise REPLAY_VERSION, fingerprint {replays.rules_fingerprint()}'
    )


def test_texts_and_colours_are_not_rules(tmp_path):
    import shutil

    import yaml

    for name in replays.RULES_FILES:
        shutil.copy(name, tmp_path / name)
    data = yaml.safe_load((tmp_path / 'config.yml').read_text(encoding='utf-8'))
    data['colors'] = {'anything': 1}
    (tmp_path / 'config.yml').write_text(yaml.safe_dump(data), encoding='utf-8')
    assert replays.rules_fingerprint(tmp_path) == replays.RULES_FINGERPRINT
    data['timing'] = {'changed': 1}
    (tmp_path / 'config.yml').write_text(yaml.safe_dump(data), encoding='utf-8')
    assert replays.rules_fingerprint(tmp_path) != replays.RULES_FINGERPRINT


def test_leaderboards_are_named_after_their_rules():
    assert replays.board_prefix() == f'r{replays.REPLAY_VERSION}-'
    assert replays.board_prefix(27) == 'r27-'


def test_replay_versions_of_app_versions():
    assert replays.of_app_version('2.6.3') == 0
    assert replays.of_app_version('2.6.4') == 1
    assert replays.of_app_version('2.6.6') == 2
    assert replays.of_app_version('2.6.7') == 3
    assert replays.of_app_version('2.6.8') == 4
    assert replays.of_recording({'version': '2.6.4'}) == 1
    assert replays.of_recording({'version': '9.0.0', 'replay': 7}) == 7
    assert replays.playable(replays.REPLAY_VERSION)


def test_nothing_of_a_game_reaches_the_next_one():
    # A reference game that ends with a boss on the field: the next game, with its boss marked
    # beaten by hand, must not get that boss's pact (state.on_new_game resets what modules keep)
    from tests.harness import Simulation

    path = next(p for p in GOLDENS if 'level03' in p.name)
    runner.replay(json.loads(gzip.decompress(path.read_bytes())))
    with Simulation(seed=1, key_rate=0) as sim:
        sim.state.enemies.boss_spawned = sim.state.enemies.boss_defeated = True
        sim.run(5)
        assert sim.state.choice.active is None
