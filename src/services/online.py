"""Online: an anonymous account, sending finished games, reading the leaderboards (Firebase).

Only the public web key of the Firebase project is in the game (``online`` in
config.yml); nothing here can write a score. How it works:

- **Account**: the first time, Firebase Auth makes an anonymous user (an uid);
  its refresh token is kept in ~/.bvb/account.json and gives a fresh ID token
  (valid one hour) at every start. No password, no e-mail.
- **Sending a game**: at game over the recording of the game (seed, version,
  every key: src/engine/recorder.py) goes to Firestore as a *submission*,
  its bytes cut in ``parts`` of at most PART_BYTES. The rules
  (firestore.rules) let a player only add submissions and parts with their
  own uid, and set their own name in ``players``.
- **Verification**: a GitHub Actions workflow (tools/verify_runs.py), started
  by a Cloudflare Worker when a game waits, replays every new submission with the code of its version; only
  the games whose replay ends with the score sent enter the leaderboards.
- **Leaderboards**: one per season (src/core/season.py), mode and difficulty: documents
  ``boards/<channel prefix>s<season>-[<mode>-]<difficulty>`` with the best runs, written by
  the verifier only; everyone can read them.

Every call is made in the background (src/services/background.py) and fails
quietly: offline, the game plays as usual. ``disabled`` (the simulator, the
bot, the tests) or SETTINGS > ONLINE off stop all of it.
"""

import base64
import contextlib
import datetime
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from src import __version__
from src.core import constants, state
from src.engine import replays

PART_BYTES = 700_000  # bytes of a recording per Firestore document (the limit is 1 MiB)
TIMEOUT = 15
BOARD_TTL = 120  # seconds a leaderboard read is kept

disabled = bool(os.environ.get('BVB_OFFLINE'))  # set by the simulator, the bot and the tests
_lock = threading.Lock()
_token = {'id': None, 'expires': 0.0}
_boards = {}  # board id -> (time read, entries or None)
last_status = None  # what happened to the last game sent (shown at game over)
_sending = []  # threads sending a game: the game waits for them before it closes


def _cfg():
    node = getattr(constants, 'online', None)
    return node if isinstance(node, dict) else vars(node) if node is not None else {}


def _firebase():
    node = _cfg().get('firebase')
    return node if isinstance(node, dict) else vars(node) if node is not None else {}


def enabled():
    cfg = _cfg()
    return (
        not disabled
        and bool(cfg.get('enabled', False))
        and bool(_firebase().get('api_key'))
        and getattr(state.settings, 'online_enabled', True)
        and getattr(state.settings, 'data_consent', None) is True  # asked at the first start
    )


def _project():
    return _firebase().get('project_id', '')


def _docs_url(path=''):
    return f'https://firestore.googleapis.com/v1/projects/{_project()}/databases/(default)/documents{path}'


def _account_file():
    from src.services.save_manager import SAVE_DIR_NAME

    return Path.home() / SAVE_DIR_NAME / 'account.json'


def _request(url, body=None, token=None, form=False, method=None):
    headers = {'User-Agent': f'BVB/{__version__}'}
    data = None
    if body is not None:
        if form:
            data = urllib.parse.urlencode(body).encode()
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        else:
            data = json.dumps(body).encode()
            headers['Content-Type'] = 'application/json'
    if token:
        headers['Authorization'] = f'Bearer {token}'
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    from src.services import net

    with net.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read() or b'{}')


# --------------------------------------------------------------------------- the account


def account():
    """{'uid', 'refresh_token'} of this player, or None before the first sign-in."""
    try:
        return json.loads(_account_file().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _save_account(uid, refresh_token):
    path = _account_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'uid': uid, 'refresh_token': refresh_token}), encoding='utf-8')


def id_token():
    """A valid Firebase ID token for this player (signing in anonymously the first time)."""
    with _lock:
        if _token['id'] and time.time() < _token['expires'] - 60:
            return _token['id']
        key = _firebase()['api_key']
        known = account()
        if known:
            reply = _request(
                f'https://securetoken.googleapis.com/v1/token?key={key}',
                {'grant_type': 'refresh_token', 'refresh_token': known['refresh_token']},
                form=True,
            )
            token, uid, refresh, expires = (
                reply['id_token'],
                reply['user_id'],
                reply['refresh_token'],
                reply['expires_in'],
            )
        else:
            reply = _request(
                f'https://identitytoolkit.googleapis.com/v1/accounts:signUp?key={key}', {'returnSecureToken': True}
            )
            token, uid, refresh, expires = reply['idToken'], reply['localId'], reply['refreshToken'], reply['expiresIn']
        _save_account(uid, refresh)
        _token.update(id=token, expires=time.time() + int(expires))
        return token


# --------------------------------------------------------------------------- installs

_reported = []


def install_write(uid, project):
    """The Firestore write of installs/<uid>: this build's version and channel, seen now."""
    from src.core import channel

    return {
        'update': {
            'name': f'projects/{project}/databases/(default)/documents/installs/{uid}',
            'fields': {'version': {'stringValue': __version__}, 'channel': {'stringValue': channel.of()}},
        },
        'updateTransforms': [{'fieldPath': 'seen', 'setToServerValue': 'REQUEST_TIME'}],
    }


def report_install():
    """Once per start, in the background: the version this computer runs (installs/<uid>,
    one document per anonymous account: no personal data). The admin site counts them to
    show how far a rollout really is."""
    if _reported or not enabled():
        return
    _reported.append(True)

    def send():
        try:
            token = id_token()
            uid = (account() or {}).get('uid')
            if uid:
                _request(_docs_url(':commit'), {'writes': [install_write(uid, _project())]}, token=token)
        except (urllib.error.URLError, OSError, ValueError, KeyError):
            pass

    threading.Thread(target=send, daemon=True).start()


# --------------------------------------------------------------------------- Firestore values


def _value(v):
    if isinstance(v, bool):
        return {'booleanValue': v}
    if isinstance(v, int):
        return {'integerValue': str(v)}
    if isinstance(v, float):
        return {'doubleValue': v}
    if isinstance(v, bytes):
        return {'bytesValue': base64.b64encode(v).decode()}
    if isinstance(v, dict):
        return {'mapValue': {'fields': {k: _value(x) for k, x in v.items()}}}
    if isinstance(v, list | tuple):
        return {'arrayValue': {'values': [_value(x) for x in v]}}
    if v is None:
        return {'nullValue': None}
    return {'stringValue': str(v)}


def _plain(v):
    """A Firestore value as plain Python."""
    if 'mapValue' in v:
        return {k: _plain(x) for k, x in v['mapValue'].get('fields', {}).items()}
    if 'arrayValue' in v:
        return [_plain(x) for x in v['arrayValue'].get('values', [])]
    if 'integerValue' in v:
        return int(v['integerValue'])
    for kind in ('stringValue', 'doubleValue', 'booleanValue', 'timestampValue'):
        if kind in v:
            return v[kind]
    return None


def _fields(data):
    return {'fields': {k: _value(v) for k, v in data.items()}}


# --------------------------------------------------------------------------- sending a game


def submission(recording_path, name):
    """(document, [parts]) of a finished game: the recording's bytes cut in parts."""
    raw = Path(recording_path).read_bytes()  # the recording as saved: gzip of JSON
    parts = [raw[i : i + PART_BYTES] for i in range(0, len(raw), PART_BYTES)] or [b'']
    game = state.game
    document = {
        'name': (name or 'Anonymous').strip()[:20],
        'version': __version__,
        'difficulty': int(state.settings.difficulty),
        'score': int(game.score),
        'level': int(game.level),
        'parts': len(parts),
        'status': 'pending',
    }
    return document, parts


def send_game(recording_path, name):
    """Send a finished game for verification (background thread); quiet when offline."""
    global last_status
    if not enabled() or not recording_path:
        return False
    try:
        token = id_token()
        uid = account()['uid']
        document, parts = submission(recording_path, name)
        document['uid'] = uid
        sid = f'{uid}-{int(time.time() * 1000)}'
        for n, chunk in enumerate(parts):
            _request(
                _docs_url(f'/parts?documentId={sid}-{n}'),
                _fields({'uid': uid, 'submission': sid, 'n': n, 'data': chunk}),
                token,
            )
        _request(_docs_url(f'/submissions?documentId={sid}'), _fields(document), token)
        _remember_sent(sid, recording_path)
        if name and name.strip():
            _request(_docs_url(f'/players/{uid}'), _fields({'name': name.strip()[:20]}), token, method='PATCH')
        last_status = 'sent: on the leaderboards once verified (a few minutes)'
        return True
    except (urllib.error.URLError, OSError, KeyError, ValueError) as error:
        last_status = f'not sent ({type(error).__name__}): offline?'
        return False


def send_in_background(recording_path, name):
    """send_game in a thread the game waits for when it closes (wait_for_sending)."""
    thread = threading.Thread(target=send_game, args=(recording_path, name), daemon=True)
    _sending.append(thread)
    thread.start()


def wait_for_sending(timeout=20.0):
    """Let the games being sent arrive before the game closes (at most ``timeout`` seconds)."""
    end = time.monotonic() + timeout
    for thread in _sending:
        thread.join(max(0.0, end - time.monotonic()))


# --------------------------------------------------------------------------- the player's games (REPLAYS)

GAMES_TTL = 60  # seconds the list of the player's games is kept
_games = {'read_at': 0.0, 'entries': None}
ARCHIVE = 'https://github.com/{repository}/releases/download/recordings-{week}/{name}'


def _sent_file():
    from src.engine import recorder

    return recorder.recordings_dir() / 'sent.json'


def _remember_sent(sid, recording_path):
    """The local recording of a game sent (sid -> file name): REPLAYS plays it from disk."""
    path = _sent_file()
    try:
        known = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        known = {}
    known[sid] = Path(recording_path).name
    with contextlib.suppress(OSError):
        path.write_text(json.dumps(known), encoding='utf-8')


def my_games():
    """This player's games on Firebase, newest first: [{sid, version, difficulty, score, level,
    status, reason, created}]; None while not read, 'offline' without a network, 'refused' when
    Firebase does not give them."""
    if not enabled():
        return 'offline'
    if time.time() - _games['read_at'] > GAMES_TTL:
        _games['read_at'] = time.time()
        threading.Thread(target=_read_my_games, daemon=True).start()
    return _games['entries']


def refresh_my_games():
    _games['read_at'] = 0.0


def _read_my_games():
    try:
        token = id_token()
        uid = account()['uid']
        query = {
            'structuredQuery': {
                'from': [{'collectionId': 'submissions'}],
                'where': {'fieldFilter': {'field': {'fieldPath': 'uid'}, 'op': 'EQUAL', 'value': {'stringValue': uid}}},
                'limit': 300,
            }
        }
        rows = _request(_docs_url(':runQuery'), query, token)
        entries = []
        for row in rows if isinstance(rows, list) else []:
            doc = row.get('document')
            if not doc:
                continue
            data = _plain({'mapValue': {'fields': doc.get('fields', {})}})
            data['sid'] = doc['name'].rsplit('/', 1)[-1]
            data['created'] = doc.get('createTime', '')
            entries.append(data)
        entries.sort(key=lambda e: e['created'], reverse=True)
    except urllib.error.HTTPError:
        entries = 'refused'  # online, but Firebase said no (its rules)
    except (urllib.error.URLError, OSError, KeyError, ValueError, TypeError):
        entries = 'offline'
    _games['entries'] = entries


def _local_recording(game):
    """The file of a game on this computer: from the games sent, else by its score and level."""
    from src.engine import recorder

    folder = recorder.recordings_dir()
    try:
        name = json.loads(_sent_file().read_text(encoding='utf-8')).get(game.get('sid'))
    except (OSError, ValueError):
        name = None
    if name and (folder / name).exists():
        return folder / name
    level = int(game.get('level', -1))
    for path in sorted(folder.glob(f'*-L{level}.json.gz'), reverse=True):
        try:
            data = recorder.load(path)
        except (OSError, ValueError):
            continue
        result = data.get('result') or {}
        if (
            data.get('version') == game.get('version')
            and int(data.get('difficulty', -1)) == int(game.get('difficulty', -2))
            and int(result.get('score', -1)) == int(game.get('score', -2))
        ):
            return path
    return None


def created_at(game):
    """When a game was sent (UTC; Firestore gives up to nanoseconds: the seconds are enough)."""
    try:
        return datetime.datetime.fromisoformat(game.get('created', '')[:19]).replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return datetime.datetime.fromtimestamp(0, datetime.timezone.utc)


def archive_url(game):
    """Where the verifier archived a verified game (tools/verify_runs.py), or None."""
    from src.services.updater import REPOSITORY

    created = game.get('created', '')
    if game.get('status') != 'verified' or not created:
        return None
    year, week, _day = created_at(game).isocalendar()
    names = ('peaceful', 'adventure', 'survival', 'legendary')
    difficulty = names[max(0, min(3, int(game.get('difficulty', 1))))]
    name = f"{difficulty}-{int(game.get('score', 0)):09d}-{game['sid']}.json.gz"
    return ARCHIVE.format(repository=REPOSITORY, week=f'{year}-W{week:02d}', name=name)


def recording_of(game):
    """The recording (as recorder.load gives it) of one of the player's games, or None.
    From this computer when it is here, else from the verified games' archive on GitHub."""
    import gzip

    from src.engine import recorder

    path = _local_recording(game)
    if path is not None:
        try:
            return recorder.load(path)
        except (OSError, ValueError):
            pass
    url = archive_url(game)
    if url is None or disabled:
        return None
    from src.services import net

    try:
        request = urllib.request.Request(url, headers={'User-Agent': f'BVB/{__version__}'})
        with net.urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(gzip.decompress(response.read()))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return data if data.get('format') == recorder.FORMAT else None


RELEASE_API = 'https://api.github.com/repos/{repository}/releases/tags/recordings-{week}'
DIFFICULTY_FILES = ('peaceful', 'adventure', 'survival', 'legendary')


def _download_recording(url):
    import gzip

    from src.engine import recorder
    from src.services import net

    try:
        request = urllib.request.Request(url, headers={'User-Agent': f'BVB/{__version__}'})
        with net.urlopen(request, timeout=TIMEOUT) as response:
            data = json.loads(gzip.decompress(response.read()))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get('format') == recorder.FORMAT else None


def board_recording(entry, difficulty):
    """The recording of a game of a leaderboard (from the verified games' archive on GitHub), or None.

    Entries name their game (``sid``) since 2.7.5; older ones are found among the
    archived games of their week by difficulty and score."""
    from src.services import net
    from src.services.updater import REPOSITORY

    if disabled:
        return None
    try:
        day = datetime.date.fromisoformat(str(entry.get('date', ''))[:10])
    except ValueError:
        return None
    year, week, _day = day.isocalendar()
    week = f'{year}-W{week:02d}'
    prefix = f"{DIFFICULTY_FILES[max(0, min(3, int(difficulty)))]}-{int(entry.get('score', 0)):09d}-"
    if entry.get('sid'):
        name = f"{prefix}{entry['sid']}.json.gz"
        return _download_recording(ARCHIVE.format(repository=REPOSITORY, week=week, name=name))
    try:
        request = urllib.request.Request(
            RELEASE_API.format(repository=REPOSITORY, week=week),
            headers={'User-Agent': f'BVB/{__version__}', 'Accept': 'application/vnd.github+json'},
        )
        with net.urlopen(request, timeout=TIMEOUT) as response:
            assets = json.loads(response.read()).get('assets', [])
    except (urllib.error.URLError, OSError, ValueError, AttributeError):
        return None
    for asset in assets:
        if str(asset.get('name', '')).startswith(prefix):
            data = _download_recording(asset.get('browser_download_url', ''))
            if data is not None:
                return data
    return None


# --------------------------------------------------------------------------- leaderboards


def board_id(difficulty, mode='normal', season=None):
    """The document of this build's leaderboard of a difficulty: s<season>-adventure (ENDLESS
    games: s<season>-endless-adventure), after the channel's prefix. Without a season (the
    sources): the ALL TIME leaderboard of the rules, r<REPLAY_VERSION>-all-adventure."""
    from src.core import season as seasons

    name = ('PEACEFUL', 'ADVENTURE', 'SURVIVAL', 'LEGENDARY')[max(0, min(3, int(difficulty)))].lower()
    if mode in ('endless', 'coop'):
        name = f'{mode}-{name}'
    season = seasons.number() if season is None else season
    if season is None:
        return f'{channel_prefix()}{replays.board_prefix()}all-{name}'
    return f'{channel_prefix()}s{int(season)}-{name}'


def channel_prefix(version=__version__):
    """'canary-' / 'beta-' for the games of a canary / beta build (src/core/channel.py): their
    leaderboards are their own ('alpha-' for the alpha builds before the canary)."""
    from src.core import channel

    return channel.prefix(version)


def board(difficulty=None, mode='normal'):
    """The entries of a leaderboard ([{name, score, level, ...}], best first); None while not read,
    'offline' when it cannot be read. Reads in the background and keeps it BOARD_TTL seconds."""
    if difficulty is None:
        difficulty = state.settings.difficulty
    bid = board_id(difficulty, mode=mode)
    read_at, entries = _boards.get(bid, (0, None))
    if time.time() - read_at > BOARD_TTL and enabled():
        _boards[bid] = (time.time(), entries)
        threading.Thread(target=_read_board, args=(bid,), daemon=True).start()
    if not enabled():
        return 'offline'
    return entries


CHALLENGE_TTL = 600  # seconds the challenge of the week is kept
# 'current': the weekly challenge; 'season': the seasonal one (tools/publish_challenge.py --season)
_challenges = {}


def challenge(which='current'):
    """The weekly challenge (src/engine/challenge.py), or with ``which='season'`` the seasonal
    one, as a dict; None while not read, 'offline' when it cannot be read (or there is none)."""
    if not enabled():
        return 'offline'
    entry = _challenges.setdefault(which, {'read_at': 0.0, 'value': None})
    if time.time() - entry['read_at'] > CHALLENGE_TTL:
        entry['read_at'] = time.time()
        threading.Thread(target=_read_challenge, args=(which,), daemon=True).start()
    return entry['value']


def _read_challenge(which='current'):
    try:
        doc = _request(_docs_url(f'/challenges/{which}'))
        value = _plain({'mapValue': {'fields': doc.get('fields', {})}})
        if not value.get('id') or value.get('seed') is None:
            value = 'offline'
    except (urllib.error.URLError, OSError, ValueError):
        value = 'offline'
    _challenges.setdefault(which, {'read_at': time.time(), 'value': None})['value'] = value


def challenge_board_id(challenge_id):
    """The leaderboard of a weekly challenge: challenge-<id> (alpha builds: alpha-challenge-<id>)."""
    return f'{channel_prefix()}{replays.board_prefix()}challenge-{challenge_id}'


def challenge_board(challenge_id):
    """The entries of a challenge's leaderboard (as board())."""
    bid = challenge_board_id(challenge_id)
    read_at, entries = _boards.get(bid, (0, None))
    if time.time() - read_at > BOARD_TTL and enabled():
        _boards[bid] = (time.time(), entries)
        threading.Thread(target=_read_board, args=(bid,), daemon=True).start()
    if not enabled():
        return 'offline'
    return entries


def _read_board(bid):
    try:
        doc = _request(_docs_url(f'/boards/{bid}'))
        entries = _plain({'mapValue': {'fields': doc.get('fields', {})}}).get('entries', [])
    except urllib.error.HTTPError as error:
        entries = [] if error.code == 404 else 'offline'  # 404: nobody on it yet
    except (urllib.error.URLError, OSError, ValueError):
        entries = 'offline'
    _boards[bid] = (time.time(), entries)
