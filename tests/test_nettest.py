"""NETWORK TEST: write to the Realtime Database, time the echo of a stream."""

import time

from src.services import nettest, online


def test_the_test_measures_writes_and_echoes_and_says_how_it_went(monkeypatch, tmp_path):
    monkeypatch.setattr(online, 'id_token', lambda: 'token')
    monkeypatch.setattr(online, 'account', lambda: {'uid': 'me'})
    monkeypatch.setattr(nettest, '_url', lambda: 'https://db.example')
    monkeypatch.setattr(nettest, '_log_file', lambda: tmp_path / 'nettest.txt')
    monkeypatch.setattr(nettest, 'SAMPLES', 4)
    monkeypatch.setattr(nettest.time, 'sleep', lambda s: None)
    holder = {}

    def listen(url, events, stop):
        holder['events'] = events

    class Writer:
        def __init__(self, url):
            assert url == 'https://db.example/ping/me.json?auth=token'

        def put(self, body):
            holder['events'][body['n']] = time.perf_counter() + 0.05  # back 50 ms later

        def close(self):
            pass

    monkeypatch.setattr(nettest, '_listen', listen)
    monkeypatch.setattr(nettest, '_writer', Writer)
    nettest._run()
    assert nettest.status['state'] == 'done'
    text = '\n'.join(nettest.page_lines())
    assert 'ECHO' in text and 'LOST  0 of 4' in text and 'GOOD' in text
    assert all(len(line) <= 26 for line in nettest.page_lines())
    assert 'ECHO' in (tmp_path / 'nettest.txt').read_text()


def test_offline_the_test_says_so(monkeypatch):
    monkeypatch.setattr(online, 'enabled', lambda: False)
    nettest.status.update(state='idle')
    nettest.start()
    assert nettest.status['state'] == 'error' and 'ONLINE' in nettest.page_lines()[0] + nettest.page_lines()[1]
