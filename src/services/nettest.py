"""NETWORK TEST (SETTINGS > NETWORK TEST): how fast the Realtime Database answers from here.

Online co-op would send the second player's keys to the host and the game's state back
through Firebase's Realtime Database. Before building it, this measures what that would
cost on the player's own network: ``SAMPLES`` times, a small value is written to
``ping/<uid>`` (the player's own place: database.rules.json) while a stream listens to it.

- write: the time a write takes to be confirmed (a round trip to the database);
- echo: from the write to the stream bringing it back (what the other player would see).

Results (min / median / max, in milliseconds) are shown on the page and kept in
~/.bvb/logs/nettest.txt, to send to the developer.
"""

import json
import statistics
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from src import __version__

SAMPLES = 15
TIMEOUT = 10
status = {'state': 'idle', 'lines': [], 'error': None}
_lock = threading.Lock()


def _url():
    from src.services import online

    return (online._firebase().get('rtdb_url') or '').rstrip('/')


def _log_file():
    from src.services.save_manager import SAVE_DIR_NAME

    return Path.home() / SAVE_DIR_NAME / 'logs' / 'nettest.txt'


def start():
    """Run the test in the background (once at a time)."""
    from src.services import online

    with _lock:
        if status['state'] == 'running':
            return
        if not online.enabled() or not _url():
            status.update(state='error', lines=[], error='needs SETTINGS > ONLINE')
            return
        status.update(state='running', lines=['Measuring...'], error=None)
    threading.Thread(target=_run, daemon=True).start()


def _listen(url, events, stop):
    """Read the server-sent events of ``url``; every value written goes into ``events`` with its time."""
    from src.services import net

    request = urllib.request.Request(url, headers={'Accept': 'text/event-stream', 'User-Agent': f'BVB/{__version__}'})
    try:
        with net.urlopen(request, timeout=TIMEOUT * 3) as response:
            for raw in response:
                if stop.is_set():
                    return
                line = raw.decode('utf-8', 'replace').strip()
                if line.startswith('data:'):
                    try:
                        data = json.loads(line[5:].strip())
                    except ValueError:
                        continue
                    value = (data or {}).get('data') if isinstance(data, dict) else None
                    if isinstance(value, dict) and 'n' in value:
                        events[int(value['n'])] = time.perf_counter()
    except Exception:  # the stream ends when the test is over, or fails: the waits time out
        return


class Writer:
    """Writes over one connection kept open (keep-alive): after the first, a write costs one round
    trip, not a new TCP and TLS handshake each time (what co-op would do)."""

    def __init__(self, url):
        import http.client
        import ssl
        import urllib.parse

        from src.services import net

        parts = urllib.parse.urlsplit(url)
        self.path = parts.path + ('?' + parts.query if parts.query else '')
        # The certifi certificates, else the system's (a network with its own: as net.urlopen)
        for context in (net.context(), ssl.create_default_context()):
            self.connection = http.client.HTTPSConnection(parts.hostname, timeout=TIMEOUT, context=context)
            try:
                self.connection.connect()
                break
            except ssl.SSLError:
                self.connection.close()

    def put(self, body):
        data = json.dumps(body).encode()
        headers = {'Content-Type': 'application/json', 'User-Agent': f'BVB/{__version__}', 'Connection': 'keep-alive'}
        self.connection.request('PUT', self.path, body=data, headers=headers)
        response = self.connection.getresponse()
        response.read()
        if response.status >= 400:
            raise urllib.error.HTTPError(self.path, response.status, response.reason, response.headers, None)

    def close(self):
        self.connection.close()


def _put(url, body):
    from src.services import net

    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={'Content-Type': 'application/json', 'User-Agent': f'BVB/{__version__}'},
        method='PUT',
    )
    with net.urlopen(request, timeout=TIMEOUT):
        pass


def _writer(url):
    return Writer(url)


def summary(values):
    """'41 / 55 / 120' (min / median / max, ms) of a list of seconds ('-' when empty)."""
    if not values:
        return '-'
    ms = [v * 1000 for v in values]
    return f'{min(ms):.0f} / {statistics.median(ms):.0f} / {max(ms):.0f}'


def _run():
    from src.services import online

    try:
        token = online.id_token()
        uid = online.account()['uid']
        url = f'{_url()}/ping/{uid}.json?auth={token}'
        events, stop = {}, threading.Event()
        listener = threading.Thread(target=_listen, args=(url, events, stop), daemon=True)
        listener.start()
        time.sleep(1.5)  # the stream's first answer (the value there now)
        writes, echoes, lost = [], [], 0
        # The first write opens the connection: measured apart, not with the others
        first = time.perf_counter()
        writer = _writer(url)
        writer.put({'n': -1, 'sent': time.time()})
        opening = time.perf_counter() - first
        for n in range(SAMPLES):
            sent = time.perf_counter()
            writer.put({'n': n, 'sent': time.time()})
            writes.append(time.perf_counter() - sent)
            deadline = time.perf_counter() + 3
            while n not in events and time.perf_counter() < deadline:
                time.sleep(0.002)
            if n in events:
                echoes.append(events[n] - sent)
            else:
                lost += 1
            time.sleep(0.2)
        stop.set()
        writer.close()
        lines = [
            f'CONNECT {opening * 1000:.0f} ms (once)',
            'ms: min / median / max',
            f'WRITE {summary(writes)}',
            f'ECHO  {summary(echoes)}',
            f'LOST  {lost} of {SAMPLES}',
            '',
            _verdict(echoes),
        ]
        _save(lines)
        with _lock:
            status.update(state='done', lines=lines, error=None)
    except urllib.error.HTTPError as error:
        with _lock:
            status.update(state='error', lines=[], error=f'the database said {error.code} (its rules?)')
    except Exception as error:  # offline, no account...
        with _lock:
            status.update(state='error', lines=[], error=f'{type(error).__name__}: {error}'[:60])


def _verdict(echoes):
    if not echoes:
        return 'No echo came back: co-op could not work like this.'
    median = statistics.median(echoes) * 1000
    if median < 120:
        return 'GOOD: co-op would feel close to local.'
    if median < 250:
        return 'PLAYABLE: the second player feels a small delay.'
    return 'SLOW: the second player feels a clear delay.'


def _save(lines):
    path = _log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime('%Y-%m-%d %H:%M:%S')
        with path.open('a', encoding='utf-8') as f:
            f.write(f'{stamp}  BVB {__version__}\n' + '\n'.join(lines) + '\n\n')
    except OSError:
        pass


def page_lines():
    """What SETTINGS > NETWORK TEST shows."""
    with _lock:
        state, lines, error = status['state'], list(status['lines']), status['error']
    import textwrap

    if state == 'idle':
        text = ['RUN measures how fast', 'Firebase answers here.']
    elif state == 'error':
        text = [f'Could not test: {error}']
    elif state == 'running':
        text = ['Measuring... (about', '10 seconds)']
    else:
        text = [*lines, '', f'Saved: ~/{_folder()}/logs/', 'nettest.txt']
    return [part for line in text for part in (textwrap.wrap(line, 26) or [''])]


def _folder():
    from src.services.save_manager import SAVE_DIR_NAME

    return SAVE_DIR_NAME
