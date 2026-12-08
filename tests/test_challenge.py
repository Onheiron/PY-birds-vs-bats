"""CHALLENGE: the weekly challenge, the same world for everyone."""

import datetime
import gzip
import json

from src.engine import challenge, menus
from src.services import online
from tests.harness import Simulation

WEEK = {
    'id': '2026-W49',
    'title': 'First Flight',
    'theme': 'Fly far.',
    'seed': 49001,
    'difficulty': 2,
    'ends': '2026-12-07T00:00:00+00:00',
}


def test_a_challenge_game_has_the_weeks_seed_difficulty_and_mode(monkeypatch):
    monkeypatch.setattr(online, 'challenge', lambda which='current': dict(WEEK))
    # Still on, whatever today is (WEEK ended on 2026-12-07)
    monkeypatch.setattr(challenge, 'time_left', lambda c, now=None: '3d 2h')
    with Simulation(seed=1, key_rate=0) as sim:
        sim.state.ui.show_title = True
        items = menus._challenge_items()
        play = next(item for item in items if item.name == 'PLAY')
        assert any('FIRST FLIGHT' in item.name for item in items)
        play.on_enter()
        game = sim.state.game
        assert sim.state.game_seed == 49001 and sim.state.settings.difficulty == 2
        assert game.mode == 'challenge' and game.challenge == '2026-W49' and not sim.state.ui.show_title


def test_time_left_and_an_ended_challenge_cannot_be_played(monkeypatch):
    now = datetime.datetime(2026, 12, 4, 10, tzinfo=datetime.timezone.utc)
    assert challenge.time_left(WEEK, now) == '2d 14h'
    later = datetime.datetime(2026, 12, 8, tzinfo=datetime.timezone.utc)
    assert challenge.time_left(WEEK, later) == 'ended'
    monkeypatch.setattr(online, 'challenge', lambda which='current': dict(WEEK))
    monkeypatch.setattr(challenge, 'time_left', lambda c, now=None: 'ended')
    assert 'PLAY' not in [item.name for item in menus._challenge_items()]


def test_offline_there_is_no_challenge(monkeypatch):
    monkeypatch.setattr(online, 'challenge', lambda which='current': 'offline')
    assert menus._challenge_items()[0].name == 'NO CHALLENGE NOW'


def test_the_verifier_puts_a_challenge_game_only_on_its_weeks_board():
    from tools import verify_runs

    class Doc:
        def __init__(self, data):
            self.exists, self._data = data is not None, data

        def to_dict(self):
            return self._data

    class DB:
        def collection(self, name):
            assert name == 'challenges'
            return self

        def document(self, cid):
            self.cid = cid
            return self

        def get(self):
            return Doc(WEEK if self.cid == '2026-W49' else None)

    def raw(**fields):
        return gzip.compress(
            json.dumps(
                {'mode': 'challenge', 'challenge': '2026-W49', 'seed': 49001, 'difficulty': 2, **fields}
            ).encode()
        )

    assert verify_runs.challenge_boards(DB(), raw(), '2.7.0', 28) == ['r28-challenge-2026-W49']
    assert verify_runs.challenge_boards(DB(), raw(replay=27), '2.7.0a1') == ['alpha-r27-challenge-2026-W49']
    assert verify_runs.challenge_boards(DB(), raw(seed=5), '2.7.0') == []  # not that world
    assert verify_runs.recording_mode(raw()) == 'challenge'


def test_the_challenge_files_are_valid():
    from tools import publish_challenge

    for path in sorted(publish_challenge.FOLDER.glob('*-W*.yml')):
        data = publish_challenge.load(path.stem)
        assert data['ends'] > data['starts']


def test_a_challenge_can_set_the_starting_flock_and_the_birds_that_hatch(monkeypatch):
    from src.engine import cards
    from src.entities.bird_types import get_color_for_bird_type

    flock = ['BLUE', 'FROSTY', 'BLUE', 'FROSTY', 'YELLOW', 'FROSTY', 'BLUE', 'FROSTY', 'BLUE']
    week = dict(WEEK, birds={'frosty': 3, 'BLUE': 2}, flock=flock)
    monkeypatch.setattr(online, 'challenge', lambda which='current': week)
    with Simulation(seed=1, key_rate=0) as sim:
        challenge.start(week)
        assert sim.state.birds.colors == [get_color_for_bird_type(k) for k in flock]
        sim.state.birds.lost[0] = True  # a free slot: birds can hatch
        assert cards._bird_candidates('common') == {'BLUE': 2.0}  # Yellow, Red... not in the pool
        assert cards._bird_candidates('uncommon') == {'FROSTY': 3.0}
        assert cards._bird_candidates('rare') == {}


def test_a_replay_plays_by_the_rules_of_its_mode():
    from src.sim import runner

    with Simulation(seed=1, key_rate=0):
        data = {
            'seed': 7,
            'difficulty': 1,
            'config': None,
            'profile': {},
            'settings': {},
            'keys': [],
            'times': [],
            'init_time': 0.0,
            'start_time': 0.0,
            'mode': 'challenge',
            'challenge': '2026-W51',
            'challenge_rules': {'flock': ['RED'] * 9, 'birds': {'RED': 1}},
        }
        clock = runner._VirtualTime(0.0)
        runner.setup_replay(data, clock)
        from src.core import state
        from src.entities.bird_types import get_color_for_bird_type

        assert state.game.mode == 'challenge' and state.game.challenge_rules['birds'] == {'RED': 1}
        assert state.birds.colors == [get_color_for_bird_type('RED')] * 9
