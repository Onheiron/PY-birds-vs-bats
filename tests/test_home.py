"""The home's panels: LEFT / RIGHT between MAIN MENU, NEWS and LEADERBOARD."""

import pytest

from src.core import state
from src.engine import home, menus
from tests.harness import Simulation


def _index(name):
    return [item.name for item in menus.SCREENS[menus.TITLE].items()].index(name)


@pytest.fixture
def title():
    with Simulation(seed=1):
        menus.open_title()
        state.ui.show_title = True
        state.ui.menu_stack[0][1] = _index('FLOCK')
        yield
        menus.open_title()


def test_left_right_move_between_the_panels(title):
    menus.handle_key('RIGHT')
    assert home.focus == 'news'
    menus.handle_key('RIGHT')
    assert home.focus == 'board'
    menus.handle_key('RIGHT')
    assert home.focus == 'board'
    menus.handle_key('LEFT')
    menus.handle_key('ESC')
    assert home.focus == 'menu'


def test_left_right_on_new_game_move_to_the_panels_not_the_difficulty(title):
    for name in ('NEW GAME', 'ENDLESS', 'DIFFICULTY'):
        menus.open_title()
        state.ui.menu_stack[0][1] = _index(name)
        before = state.settings.difficulty
        menus.handle_key('RIGHT')
        assert home.focus == 'news'
        assert state.settings.difficulty == before
        menus.handle_key('LEFT')


def test_news_scroll_down_into_the_older_versions(title):
    pages = home.news_pages()
    assert len(pages) > 1
    from src import __version__
    from src.ui import news

    assert pages[0][0] == news.section_of(__version__)  # a canary's: its release's section
    home.focus = 'news'
    home.news_view.update(rows=5, lines=6)
    menus.handle_key('DOWN')
    assert (home.news_page, home.news_scroll) == (0, 1)
    menus.handle_key('DOWN')
    assert (home.news_page, home.news_scroll) == (1, 0)
    menus.handle_key('UP')
    assert home.news_page == 0


def test_enter_on_the_leaderboard_replays_the_game(title, monkeypatch):
    from src.engine import replay_view, replays
    from src.services import online

    entries = [{'name': 'A', 'score': 10, 'level': 3, 'version': '0', 'date': '2026-12-01'}] * 2
    monkeypatch.setattr(online, 'board', lambda *a, **k: entries)
    monkeypatch.setattr(replays, 'playable', lambda version: True)
    monkeypatch.setattr(online, 'board_recording', lambda entry, difficulty: {'seed': 1})
    seen = []
    monkeypatch.setattr(replay_view, 'request', lambda data, title='': seen.append((data, title)))
    home.focus = 'board'
    menus.handle_key('DOWN')
    assert home.board_cursor == 1
    menus.handle_key('ENTER')
    assert seen == [({'seed': 1}, 'A 10')]


def test_old_board_entries_are_found_in_the_week_archive(monkeypatch):
    from src.services import online

    asked = []

    class Response:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    import json

    def urlopen(request, timeout):
        asked.append(request.full_url)
        assets = [{'name': 'adventure-000000010-XYZ.json.gz', 'browser_download_url': 'https://x/a.gz'}]
        return Response(json.dumps({'assets': assets}).encode())

    from src.services import net

    monkeypatch.setattr(online, 'disabled', False)
    monkeypatch.setattr(net, 'urlopen', urlopen)
    monkeypatch.setattr(online, '_download_recording', lambda url: {'url': url})
    data = online.board_recording({'score': 10, 'date': '2026-12-01'}, 1)
    assert data == {'url': 'https://x/a.gz'}
    assert asked[0].endswith('recordings-2026-W49')
    data = online.board_recording({'score': 10, 'date': '2026-12-01', 'sid': 'S1'}, 1)
    assert data['url'].endswith('recordings-2026-W49/adventure-000000010-S1.json.gz')


def test_leaderboard_marks_the_games_that_cannot_be_replayed(title, monkeypatch):
    from src import __version__
    from src.services import online
    from src.ui.layers import title as title_layer

    entries = [
        {'name': 'NOW', 'score': 20, 'level': 3, 'version': __version__},
        {'name': 'OLD', 'score': 10, 'level': 3, 'version': '2.6.8'},
    ]
    monkeypatch.setattr(online, 'board', lambda *a, **k: entries)
    rows = {}

    class Frame:
        def put_string(self, x, y, value, color=''):
            rows[y] = rows.get(y, '') + value

        def __getattr__(self, name):
            return lambda *a, **k: None

    title_layer._draw_board(Frame())
    now = next(r for r in rows.values() if 'NOW' in r)
    old = next(r for r in rows.values() if 'OLD' in r)
    assert not now.rstrip().endswith('-')
    assert old.rstrip().endswith('-')
