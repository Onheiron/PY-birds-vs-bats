"""Anonymous play statistics, sent to Google Analytics 4 (the Measurement Protocol).

Only with the player's consent (the ONLINE question at the first start, then
SETTINGS > ONLINE). Nothing personal is sent: a random id made on this computer
(~/.bvb/analytics.json, not the leaderboards' account), the version and the kind
of build, and what happens in the game:

    app_start          (first: the very first start on this computer)
    game_start         difficulty, continued
    level_reached      level, world
    game_end           reason (game_over / left), level, score, minutes, difficulty
    tutorial_skipped   tip (the one on screen when it was skipped)

The Measurement ID is in config.yml (``online.analytics.measurement_id``); the API
secret is written into the downloadable builds by the release workflow (the GitHub
secret GA_API_SECRET, as src/services/build_secrets.py, never in the repository).
Without it nothing is sent. Every call is made in the background and fails quietly.
The simulator, the bot and the tests never send anything (``online.disabled``).
"""

import json
import threading
import time
import uuid
from pathlib import Path

from src import __version__
from src.core import state

ENDPOINT = 'https://www.google-analytics.com/mp/collect'
TIMEOUT = 10
_session = {'id': None, 'started': None}


def _secret():
    try:
        from src.services import build_secrets
    except ImportError:
        return None
    return getattr(build_secrets, 'GA_API_SECRET', None) or None


def _measurement_id():
    from src.services import online

    node = online._cfg().get('analytics')
    node = node if isinstance(node, dict) else vars(node) if node is not None else {}
    return node.get('measurement_id')


def enabled():
    from src.services import online

    return (
        not online.disabled
        and getattr(state.settings, 'data_consent', None) is True
        and getattr(state.settings, 'online_enabled', True)
        and bool(_measurement_id())
        and bool(_secret())
    )


def _client_file():
    from src.services.save_manager import SAVE_DIR_NAME

    return Path.home() / SAVE_DIR_NAME / 'analytics.json'


def client_id():
    """(this computer's random id, True if it was made just now)."""
    path = _client_file()
    try:
        return json.loads(path.read_text(encoding='utf-8'))['client_id'], False
    except (OSError, ValueError, KeyError):
        pass
    cid = str(uuid.uuid4())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'client_id': cid}), encoding='utf-8')
    except OSError:
        pass
    return cid, True


def _build():
    from src.services import updater

    return updater.build() or 'source'


def payload(name, params, cid):
    """The Measurement Protocol body of one event."""
    if _session['id'] is None:
        _session['id'] = int(time.time())
        _session['started'] = time.monotonic()
    params = dict(params)
    params.setdefault('session_id', _session['id'])
    params.setdefault('engagement_time_msec', 100)
    return {
        'client_id': cid,
        'user_properties': {'build': {'value': _build()}, 'version': {'value': __version__}},
        'events': [{'name': name, 'params': params}],
    }


def _post(body):
    import urllib.request

    from src.services import net

    url = f'{ENDPOINT}?measurement_id={_measurement_id()}&api_secret={_secret()}'
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with net.urlopen(request, timeout=TIMEOUT):
            pass
    except Exception:  # offline, blocked: statistics are never worth an error
        pass


def event(name, **params):
    """Send one event in the background (nothing without consent, a secret or a network)."""
    if not enabled():
        return
    cid, _new = client_id()
    body = payload(name, {k: v for k, v in params.items() if v is not None}, cid)
    threading.Thread(target=_post, args=(body,), daemon=True).start()


def app_start():
    if not enabled():
        return
    _cid, new = client_id()
    event('app_start', first=new)


# ----------------------------------------------------------------------------- game events

_game = {'start': None}


def game_started(continued):
    _game['start'] = time.monotonic()
    names = ('peaceful', 'adventure', 'survival', 'legendary')
    event('game_start', difficulty=names[max(0, min(3, int(state.settings.difficulty)))], continued=bool(continued))


def game_ended():
    names = ('peaceful', 'adventure', 'survival', 'legendary')
    minutes = (time.monotonic() - _game['start']) / 60 if _game['start'] else None
    event(
        'game_end',
        reason='game_over' if state.game.lives <= 0 else 'left',
        level=int(state.game.level),
        score=int(state.game.score),
        minutes=round(minutes, 1) if minutes is not None else None,
        difficulty=names[max(0, min(3, int(state.settings.difficulty)))],
    )


def _on_level_up(level=None, **_fields):
    event('level_reached', level=int(level or state.game.level), world=int(state.game.level_group))


def subscribe():
    from src.engine import events

    events.on('level_up', _on_level_up)


def tutorial_skipped(tip_id):
    event('tutorial_skipped', tip=tip_id)
