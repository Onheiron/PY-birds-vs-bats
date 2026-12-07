"""Online leaderboards: what is sent, the leaderboard names, the pages (no network: BVB_OFFLINE)."""

import gzip
import json

from src.engine import replays
from src.services import online
from src.ui import pages
from tests.harness import Simulation


def test_values_go_to_firestore_and_back():
    data = {'name': 'Bob', 'score': 12, 'ok': True, 'parts': [1, 2], 'x': {'y': 1.5}}
    fields = online._fields(data)['fields']
    assert fields['score'] == {'integerValue': '12'}
    assert online._plain({'mapValue': {'fields': fields}}) == data
    assert online._value(b'\x00\x01') == {'bytesValue': 'AAE='}


def test_a_game_is_cut_in_parts(tmp_path, monkeypatch):
    monkeypatch.setattr(online, 'PART_BYTES', 10)
    path = tmp_path / 'game.json.gz'
    path.write_bytes(gzip.compress(json.dumps({'keys': list(range(50))}).encode()))
    with Simulation(seed=1, key_rate=0):
        document, parts = online.submission(path, '  Ann  ')
    assert b''.join(parts) == path.read_bytes() and document['parts'] == len(parts) > 1
    assert document['status'] == 'pending' and document['name'] == 'Ann'


def test_leaderboard_names_and_pages(monkeypatch):
    from src.core import season

    prefix = online.channel_prefix()  # 'canary-' / 'beta-' / ''
    # The sources have no season: the ALL TIME leaderboard of their rules
    assert season.number() is None and season.label() == 'ALL TIME'
    assert online.board_id(1) == prefix + f'r{replays.REPLAY_VERSION}-all-adventure'
    # A build's season (tools/set_flags.py)
    assert online.board_id(3, season=4) == prefix + 's4-legendary'
    assert online.board_id(1, 'endless', season=4) == prefix + 's4-endless-adventure'
    assert not online.enabled()  # the tests never go online
    with Simulation(seed=1, key_rate=0):
        assert 'Offline' in pages.leaderboard_page()['lines'][0]
        monkeypatch.setattr(
            online,
            'board',
            lambda difficulty=None, mode='normal': [{'uid': 'u', 'name': 'Ann', 'score': 1234, 'level': 7}],
        )
        page = pages.leaderboard_page()
        assert page['title'].startswith('ALL TIME')
        lines = page['lines']
        assert 'Ann' in lines[1] and '1,234' in lines[1]


def test_nothing_goes_online_without_the_players_consent(monkeypatch):
    from src.core import state
    from src.services import analytics, online

    monkeypatch.setattr(online, 'disabled', False)
    monkeypatch.setattr(analytics, '_secret', lambda: 'secret')
    state.settings.online_enabled = True
    try:
        state.settings.data_consent = None
        assert not online.enabled() and not analytics.enabled()
        state.settings.data_consent = False
        assert not online.enabled() and not analytics.enabled()
        state.settings.data_consent = True
        assert analytics.enabled()
    finally:
        state.settings.data_consent = None


def test_the_consent_question_comes_once_and_its_answer_sticks(monkeypatch):
    from src.core import state
    from src.engine import menus
    from src.services import online, save_manager

    monkeypatch.setattr(online, 'disabled', False)
    monkeypatch.setattr(save_manager, 'save_default_settings', lambda: None)
    state.settings.data_consent = None
    try:
        menus.open_title()
        menus.ask_consent()
        assert state.ui.menu_stack[-1][0] == 'consent'
        menus.handle_key('DOWN')  # PLAY OFFLINE
        menus.handle_key('DOWN')  # the text lines are passed over: ASK ME LATER
        assert menus.SCREENS['consent'].items()[state.ui.menu_stack[-1][1]].name == 'ASK ME LATER'
        menus.handle_key('UP')
        menus.handle_key('ENTER')
        assert state.settings.data_consent is False and state.settings.online_enabled is False
        menus.ask_consent()
        assert state.ui.menu_stack[-1][0] != 'consent'  # asked once
    finally:
        state.settings.data_consent = None
        state.settings.online_enabled = True


def test_a_game_sends_level_summaries_and_events_within_ga4_limits(monkeypatch):
    from src.core import state
    from src.services import analytics
    from tests.harness import Simulation

    sent = []
    monkeypatch.setattr(analytics, 'enabled', lambda: True)
    monkeypatch.setattr(analytics, 'client_id', lambda: ('test', False))
    monkeypatch.setattr(
        analytics.threading,
        'Thread',
        lambda target, args, daemon: type('T', (), {'start': lambda self: sent.append(args[0]['events'][0])})(),
    )
    analytics.subscribe()
    try:
        with Simulation(seed=3, level=4, key_rate=0.35) as sim:
            analytics.game_started(continued=False)
            sim.run(3000)
            state.game.lives = 0
            analytics.game_ended()
    finally:
        from src.engine import events

        for name in (
            'level_up',
            'gear_changed',
            'swap',
            'loot_dropped',
            'loot_collected',
            'loot_expired',
            'bird_hatched',
            'bird_lost',
            'bat_killed',
            'bat_hit',
            'bat_ability',
            'boss_waiting',
            'power_fired',
            'choice_made',
            'choice_rerolled',
            'boss_spawned',
            'boss_defeated',
        ):
            for handler in list(events._handlers.get(name, ())):
                if getattr(handler, '__module__', '') == analytics.__name__ or handler.__qualname__.startswith(
                    'subscribe'
                ):
                    events.off(name, handler)
    names = [e['name'] for e in sent]
    assert names[0] == 'game_start' and names[-1] == 'game_end'
    summary = [e for e in sent if e['name'] == 'level_summary'][-1]['params']
    for key in ('swaps', 'eggs_dropped', 'eggs_taken', 'eggs_lost', 'gear_max', 'gear_avg', 'seconds', 'bat_abilities'):
        assert key in summary
    for e in sent:
        assert len(e['name']) <= 40 and len(e['params']) <= 25, e['name']


def test_wave_bats_hits_to_ko_life_and_the_backlog_at_the_boss(monkeypatch):
    from src.core import state
    from src.services import analytics
    from tests.harness import Simulation

    sent = []
    monkeypatch.setattr(analytics, 'event', lambda name, **params: sent.append((name, params)))
    with Simulation(seed=3, level=3, key_rate=0) as sim:
        analytics._new_level()
        now = analytics._now()
        bat = {'wave': 1, 'spawn_ts': now - 20.0}
        for _ in range(4):
            analytics._on_bat_hit(bat=bat)
        analytics._on_bat_killed(bat=bat)
        monkeypatch.setattr('src.engine.logic.waves.bats_left', lambda: 7)
        analytics._on_boss_waiting()
        monkeypatch.setattr('src.engine.logic.waves.bats_left', lambda: 2)
        analytics._on_boss_waiting()  # only the first stop counts
        analytics._on_boss_spawned(boss_type='normal')
        analytics._level_summary(ended='level_up')
        assert sim.state is state
    boss = dict(sent)['boss_reached']
    assert boss['backlog'] == 7 and boss['wait'] >= 0
    summary = dict(sent)['level_summary']
    assert summary['bat_hits'] == 4.0 and summary['bat_life'] >= 20.0 and summary['bats_killed'] == 1


def test_the_install_report_says_only_the_version_and_channel():
    from src import __version__
    from src.core import channel

    write = online.install_write('uid1', 'proj')
    assert write['update']['name'].endswith('/documents/installs/uid1')
    assert write['update']['fields'] == {
        'version': {'stringValue': __version__},
        'channel': {'stringValue': channel.of()},
    }
    assert write['updateTransforms'] == [{'fieldPath': 'seen', 'setToServerValue': 'REQUEST_TIME'}]
    online.report_install()  # offline in the tests: nothing is sent
    assert not online._reported
