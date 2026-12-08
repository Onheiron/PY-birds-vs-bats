"""Crash reports (src/services/crash_report.py): sent whatever the ONLINE choice, nothing personal."""

import os

import pytest

from src.services import crash_report, online

DSN = 'https://key@example.ingest.sentry.io/1'


@pytest.fixture
def with_dsn(monkeypatch):
    monkeypatch.setattr(crash_report, 'dsn', lambda: DSN)
    monkeypatch.setitem(crash_report._started, 'on', False)


def test_nothing_without_a_dsn(monkeypatch):
    monkeypatch.setattr(crash_report, 'dsn', lambda: None)
    monkeypatch.setattr(online, 'disabled', False)
    assert not crash_report.enabled() and not crash_report.start()


def test_never_from_the_simulator_the_bot_or_the_tests(with_dsn, monkeypatch):
    monkeypatch.setattr(online, 'disabled', True)
    assert not crash_report.start()


def test_sent_even_offline_and_without_consent(with_dsn, monkeypatch):
    import sentry_sdk

    from src.core import state

    seen = {}
    monkeypatch.setattr(online, 'disabled', False)
    monkeypatch.setattr(state.settings, 'online_enabled', False, raising=False)
    monkeypatch.setattr(state.settings, 'data_consent', False, raising=False)
    monkeypatch.setattr(sentry_sdk, 'init', lambda **options: seen.update(options))
    assert crash_report.start()
    assert seen['dsn'] == DSN
    assert seen['release'].startswith('birds-vs-bats@')
    assert seen['environment'] in ('canary', 'alpha', 'beta', 'release')
    assert seen['server_name'] == 'bvb'  # not the computer's name
    assert seen['data_collection'] == {'user_info': False, 'stack_frame_variables': False}
    assert seen['auto_session_tracking'] is False
    assert not crash_report.start()  # once


def test_the_home_folder_is_cut_out_of_the_paths():
    home = os.path.expanduser('~')
    frame = {'abs_path': os.path.join(home, 'games', 'bvb', 'game.py'), 'filename': 'game.py'}
    event = {'exception': {'values': [{'stacktrace': {'frames': [frame]}}]}, 'server_name': 'my-pc'}
    out = crash_report.scrub(event)
    assert out['exception']['values'][0]['stacktrace']['frames'][0]['abs_path'] == os.path.join(
        '~', 'games', 'bvb', 'game.py'
    )
    assert 'server_name' not in out


def test_the_build_secrets_writer(tmp_path, monkeypatch):
    from tools import write_build_secrets

    target = tmp_path / 'build_secrets.py'
    monkeypatch.setattr(write_build_secrets, 'TARGET', target)
    monkeypatch.setenv('SENTRY_DSN', DSN)
    monkeypatch.delenv('GA_API_SECRET', raising=False)
    write_build_secrets.main()
    values = {}
    exec(target.read_text(), values)
    assert values['SENTRY_DSN'] == DSN and values['GA_API_SECRET'] == ''
