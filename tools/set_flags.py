"""The feature flags and the season of a build (docs/publishing.md, "Seasons").

A build plays with the flags planned for its version, written into it as ``src/build_info.py``
(never in the repository, like the version: tools/set_version.py):

    FEATURES = {'new_thing': True, ...}   # merged into config.yml's features (src/core/constants.py)
    SEASON = 3                            # its leaderboards: <channel prefix>s3-... (src/core/season.py)

Where the flags come from (Firestore, written from the admin site, web/):
- ``versions/<version>``: ``flags`` {name: on} planned for that version, if any;
- else ``features/<name>``: each feature's default for the version's channel (canary/beta/release).

The season: the same rules (REPLAY_VERSION) and the same flags on as the channel's latest season
keep it; anything else opens the next one (``seasons/<channel>-<n>``).

    python tools/set_flags.py plan 2.7.7b1          # prints {"features": {...}, "season": N} (Firestore)
    python tools/set_flags.py write '<that json>' [checkout]   # writes src/build_info.py (no Firestore)
    python tools/set_flags.py register 2.7.7b1 '<that json>'   # records the published version (Firestore)
"""

import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def season_key(replay_version, features):
    """What makes a season: the rules version and the flags on."""
    on = sorted(name for name, value in features.items() if value)
    return hashlib.sha256(json.dumps([int(replay_version), on]).encode()).hexdigest()[:16]


def flags_for(channel_name, plan=None, catalogue=None):
    """{flag: on} of a build: its version's plan, else each feature's default for its channel."""
    if plan and isinstance(plan.get('flags'), dict):
        return {str(k): bool(v) for k, v in plan['flags'].items()}
    lane = 'canary' if channel_name == 'alpha' else channel_name
    return {name: bool((doc or {}).get(lane, False)) for name, doc in (catalogue or {}).items()}


def next_season(channel_name, key, seasons):
    """(number, is_new) of the season of a build: the channel's latest when the key is the same."""
    mine = [s for s in seasons if s.get('channel') == channel_name]
    latest = max(mine, key=lambda s: int(s.get('number', 0)), default=None)
    if latest and latest.get('key') == key:
        return int(latest['number']), False
    return (int(latest['number']) + 1 if latest else 1), True


def render(features, season):
    return (
        '"""Written by tools/set_flags.py for this build: never in the repository."""\n\n'
        f'FEATURES = {dict(sorted(features.items()))!r}\n'
        f'SEASON = {season!r}\n'
    )


def write(info, checkout=ROOT):
    path = Path(checkout) / 'src' / 'build_info.py'
    path.write_text(render(info.get('features') or {}, info.get('season')), encoding='utf-8')
    return path


def _client():
    import firebase_admin
    from firebase_admin import credentials, firestore

    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(json.loads(os.environ['FIREBASE_SERVICE_ACCOUNT'])))
    return firestore.client()


def _replay_version(checkout=ROOT):
    sys.path.insert(0, str(checkout))
    from src.engine import replays

    return replays.REPLAY_VERSION


def plan(version, db=None):
    from src.core import channel

    db = db or _client()
    name = channel.of(version)
    snap = db.collection('versions').document(version).get()
    planned = snap.to_dict() if snap.exists else None
    if planned and planned.get('season') is not None and planned.get('features') is not None:
        return {'features': planned['features'], 'season': planned['season']}  # built before: the same
    catalogue = {doc.id: doc.to_dict() for doc in db.collection('features').stream()}
    features = flags_for(name, planned, catalogue)
    seasons = [doc.to_dict() for doc in db.collection('seasons').where('channel', '==', name).stream()]
    number, _new = next_season(name, season_key(_replay_version(), features), seasons)
    return {'features': features, 'season': number}


def register(version, info, db=None, commit=''):
    """The published version, and its season (created when it is a new one)."""
    from src.core import channel

    db = db or _client()
    name = channel.of(version)
    now = datetime.datetime.now(datetime.timezone.utc)
    replay = _replay_version()
    season_id = f'{name}-{info["season"]}'
    ref = db.collection('seasons').document(season_id)
    snap = ref.get()
    old = snap.to_dict() if snap.exists else {}
    ref.set(
        {
            'channel': name,
            'number': int(info['season']),
            'key': season_key(replay, info['features']),
            'replay_version': replay,
            'flags_on': sum(1 for v in info['features'].values() if v),
            'started': old.get('started', now),
            'versions': sorted(set(old.get('versions', [])) | {version}),
        }
    )
    db.collection('versions').document(version).set(
        {
            'channel': name,
            'features': info['features'],
            'season': int(info['season']),
            'replay_version': replay,
            'commit': commit,
            'published': now,
        },
        merge=True,
    )


def main():
    command, *args = sys.argv[1:] or ['']
    sys.path.insert(0, str(ROOT))
    if command == 'plan':
        print(json.dumps(plan(args[0])))
    elif command == 'write':
        print(write(json.loads(args[0]), args[1] if len(args) > 1 else ROOT))
    elif command == 'register':
        register(args[0], json.loads(args[1]), commit=args[2] if len(args) > 2 else '')
        print(f'versions/{args[0]} and its season recorded')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
