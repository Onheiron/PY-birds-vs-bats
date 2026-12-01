"""REPLAYS: the player's games on Firebase, watched again; CREDITS."""

import gzip
import json
from pathlib import Path

from src import __version__
from src.core import state
from src.engine import menus, replay_view, replays, timing
from src.services import analytics, online, save_manager
from src.ui import terminal

GOLDEN = sorted((Path(__file__).parent / 'data' / 'replays').glob('*level01.json.gz'))[0]


def golden():
    return json.loads(gzip.decompress(GOLDEN.read_bytes()))


def game(**fields):
    base = {
        'sid': 'u-1',
        'version': __version__,  # a game of this build: playable
        'difficulty': 1,
        'score': 12340,
        'level': 5,
        'status': 'verified',
        'created': '2026-11-29T12:00:00.123456789Z',
    }
    return {**base, **fields}


def test_the_list_shows_the_games_and_marks_the_old_ones(monkeypatch):
    monkeypatch.setattr(online, 'my_games', lambda: [game(), game(sid='u-2', version='2.5.0', status='pending')])
    items = menus._replay_items()
    assert items[0].kind == 'plain' and '2-2' in items[0].name and '12,340' in items[0].name
    assert items[0].name.endswith('✓') and len(items[0].name) <= 26
    assert items[1].kind == 'info' and items[1].name.endswith(menus.OLD_MARK)
    assert items[-1].back
    monkeypatch.setattr(online, 'my_games', lambda: 'offline')
    assert menus._replay_items()[0].name == 'OFFLINE'
    monkeypatch.setattr(online, 'my_games', lambda: 'refused')
    assert menus._replay_items()[0].name == 'CANNOT READ THEM NOW'
    monkeypatch.setattr(online, 'my_games', list)
    assert menus._replay_items()[0].name == 'NO GAMES SENT YET'


def test_a_verified_game_not_on_this_computer_comes_from_the_archive(monkeypatch):
    url = online.archive_url(game(sid='abc-17'))
    assert url == (
        'https://github.com/Onheiron/PY-birds-vs-bats/releases/download/'
        'recordings-2026-W48/adventure-000012340-abc-17.json.gz'
    )
    assert online.archive_url(game(status='pending')) is None


def test_watching_a_game_shows_it_and_gives_everything_back(monkeypatch):
    monkeypatch.setattr(terminal, 'write_frame', lambda output: None)
    monkeypatch.setattr(timing.FrameClock, 'wait', lambda self: None)
    sent = []
    monkeypatch.setattr(analytics, '_post', lambda body: sent.append(body))
    data = golden()
    assert replays.playable(replays.of_recording(data))

    state.init()
    save_manager.load_default_settings()
    state.meta.profile = {'gold': 777, 'upgrades': {'sharp_talons': 1}}
    profile = json.dumps(state.meta.profile, sort_keys=True)
    seen = {}
    keys = iter([['+'], ['+'], ['+'], ['+']])

    def read_keys(text=False):
        if state.game.level > 1:
            seen['level'] = state.game.level
            seen['replaying'] = state._replaying
        return next(keys, [])

    monkeypatch.setattr(replay_view, 'read_keys', read_keys)
    real_run = replay_view.Viewer.run

    def run(self):
        # leave at the end of the recording (any key)
        original = self.step

        def step():
            more = original()
            if not more:
                self.leave = True
            return more

        self.step = step
        return real_run(self)

    monkeypatch.setattr(replay_view.Viewer, 'run', run)
    replay_view.watch(data, 'test')
    assert seen['level'] >= 2 and seen['replaying'] is True
    assert json.dumps(state.meta.profile, sort_keys=True) == profile
    assert state._replaying is False and state.ui.show_title is True
    assert not sent
    assert replay_view.back_to_list() is True and replay_view.back_to_list() is False


def test_the_viewer_keys():
    viewer = replay_view.Viewer(golden())
    viewer.handle('RIGHT')
    viewer.handle('RIGHT')
    assert viewer.speed == 4
    viewer.handle('LEFT')
    assert viewer.speed == 2
    viewer.handle('ENTER')
    assert viewer.paused
    viewer.handle('ESC')
    assert viewer.leave


def test_credits_list_the_links():
    names = [item.name for item in menus._credits_items() if item.kind != 'info' and not item.back]
    assert names == ['ITCH.IO', 'GITHUB', 'PYPI', 'REPORT A BUG', 'PRIVACY']
    assert dict(menus.LINKS)['ITCH.IO'] == 'https://onheiron.itch.io/birds-vs-bats'
    titles = [item.name for item in menus._title_items()]
    assert 'REPLAYS' in titles and 'CREDITS' in titles
