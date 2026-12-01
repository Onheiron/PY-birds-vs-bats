"""Firebase's Realtime Database, over its REST API: writes on a kept-open connection, a stream
(server-sent events) that brings every change as it happens.

The official SDKs keep one WebSocket for both ways; Python has no client SDK, so the game
keeps two connections open instead: ``Writer`` (keep-alive HTTPS: one round trip a write)
and ``Stream`` (a long-lived GET the database pushes into). Every request carries the
player's anonymous Firebase token (src/services/online.py). Used by CO-OP online
(src/services/coop_net.py) and the network test (src/services/nettest.py).
"""

import http.client
import json
import ssl
import threading
import urllib.error
import urllib.parse
import urllib.request

from src import __version__

TIMEOUT = 10


def base_url():
    from src.services import online

    return (online._firebase().get('rtdb_url') or '').rstrip('/')


def _token():
    from src.services import online

    return online.id_token()


def _query(path):
    return f'/{path.strip("/")}.json?' + urllib.parse.urlencode({'auth': _token()})


class Writer:
    """Writes over one connection kept open: after the first, a write costs one round trip."""

    def __init__(self, url=None):
        from src.services import net

        self.host = urllib.parse.urlsplit(url or base_url()).hostname
        self.connection = None
        self._lock = threading.Lock()
        self._contexts = (net.context(), ssl.create_default_context())

    def _connect(self):
        # The certifi certificates, else the system's (a network with its own: as net.urlopen)
        for context in self._contexts:
            connection = http.client.HTTPSConnection(self.host, timeout=TIMEOUT, context=context)
            try:
                connection.connect()
                return connection
            except ssl.SSLError:
                connection.close()
        raise OSError('no TLS connection to the database')

    def request(self, method, path, body=None):
        """PUT / PATCH / POST / DELETE ``path`` (relative, e.g. 'rooms/KQZM/guest'); the answer as data."""
        data = None if body is None else json.dumps(body).encode()
        headers = {'Content-Type': 'application/json', 'User-Agent': f'BVB/{__version__}', 'Connection': 'keep-alive'}
        with self._lock:
            for attempt in (0, 1):  # a connection the server closed: once more on a new one
                if self.connection is None:
                    self.connection = self._connect()
                try:
                    self.connection.request(method, _query(path), body=data, headers=headers)
                    response = self.connection.getresponse()
                    payload = response.read()
                except (http.client.HTTPException, OSError):
                    self.close()
                    if attempt:
                        raise
                    continue
                if response.status >= 400:
                    raise urllib.error.HTTPError(
                        path, response.status, payload.decode('utf-8', 'replace')[:200], response.headers, None
                    )
                return json.loads(payload or b'null')
        return None

    def put(self, path, body):
        return self.request('PUT', path, body)

    def post(self, path, body):
        """Add a child with a time-ordered key (its name is returned)."""
        return (self.request('POST', path, body) or {}).get('name')

    def get(self, path):
        return self.request('GET', path)

    def delete(self, path):
        return self.request('DELETE', path)

    def close(self):
        if self.connection is not None:
            self.connection.close()
            self.connection = None


class Stream:
    """Listen to ``path``: every change comes to ``on_event(kind, path, data)`` from a thread
    (kind 'put' or 'patch', path relative to the one listened to). ``stop()`` ends it."""

    def __init__(self, path, on_event):
        self.path = path
        self.on_event = on_event
        self.stopped = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        from src.services import net

        url = base_url() + _query(self.path)
        headers = {'Accept': 'text/event-stream', 'User-Agent': f'BVB/{__version__}'}
        request = urllib.request.Request(url, headers=headers)
        kind = None
        try:
            with net.urlopen(request, timeout=TIMEOUT * 6) as response:
                for raw in response:
                    if self.stopped.is_set():
                        return
                    line = raw.decode('utf-8', 'replace').strip()
                    if line.startswith('event:'):
                        kind = line[6:].strip()
                    elif line.startswith('data:') and kind in ('put', 'patch'):
                        try:
                            data = json.loads(line[5:].strip())
                        except ValueError:
                            continue
                        if isinstance(data, dict):
                            self.on_event(kind, data.get('path', '/'), data.get('data'))
                    elif kind in ('cancel', 'auth_revoked'):
                        self.error = kind
                        return
        except Exception as error:  # the connection dropped: the caller sees .error
            self.error = f'{type(error).__name__}: {error}'[:80]

    def stop(self):
        self.stopped.set()
