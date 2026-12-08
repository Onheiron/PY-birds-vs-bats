#!/usr/bin/env python3
"""Verify the games players sent and keep the leaderboards (run by .github/workflows/online.yml).

    python3 tools/verify_runs.py verify          # every pending submission
    python3 tools/verify_runs.py wipe --yes       # delete every document (a fresh start)

Needs firebase-admin and the service account of the Firebase project in the
environment variable FIREBASE_SERVICE_ACCOUNT (its JSON): the GitHub secret.
It never runs in the game.

Every verified recording is also archived as an asset of the GitHub pre-release
``recordings-YYYY-Www`` (its week), named <difficulty>-<score>-<id>.json.gz:
tools/fit_community.py fits the 'top' bot from the best of them. Needs GH_TOKEN
with contents: write (the workflow's).

A submission (src/services/online.py) is a recording of a whole game. It is
replayed with the code of the version it was played with (the git tag
v<version>, checked out in a worktree): only when the replay ends with the
level and score the player sent does the game enter the leaderboards
``boards/<period>-<difficulty>`` (period all, month-YYYY-MM, week-YYYY-Www),
each keeping a player's best run, the best BOARD_SIZE in all. The submission
is then marked verified or rejected (with the reason) and its parts deleted.
"""

import argparse
import datetime
import gzip
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core import channel  # noqa: E402 (after the path)
from src.engine import replays  # noqa: E402

sys.path.insert(0, str(ROOT / 'tools'))
import set_flags  # noqa: E402

BOARD_SIZE = 100
MIN_VERSION = (2, 3, 0)  # the first version that sends games
DIFFICULTIES = ('peaceful', 'adventure', 'survival', 'legendary')


def version_tuple(text):
    return channel.version_tuple(text)


def client():
    import firebase_admin
    from firebase_admin import credentials, firestore

    info = json.loads(os.environ['FIREBASE_SERVICE_ACCOUNT'])
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(info))
    return firestore.client()


def boards_of(created, difficulty, version='', mode='normal', rules=None, season=None):
    """The leaderboards a verified game enters: its season's (s<season>-[<mode>-]<difficulty>,
    after its channel's prefix: canary-, beta-). A game of a build without a season (before
    2.7.7, or the sources): those of its rules r<REPLAY_VERSION>-, ALL TIME, month and week."""
    when = created.astimezone(datetime.timezone.utc)
    year, week, _day = when.isocalendar()
    name = DIFFICULTIES[max(0, min(3, int(difficulty)))]
    if mode in ('endless', 'coop'):
        name = f'{mode}-{name}'
    prefix = channel.prefix(version) if version else ''
    if season is not None:
        return [f'{prefix}s{int(season)}-{name}']
    boards = [f'all-{name}', f'month-{when.year}-{when.month:02d}-{name}', f'week-{year}-W{week:02d}-{name}']
    prefix += replays.board_prefix(replays.REPLAY_VERSION if rules is None else rules)
    return [prefix + board for board in boards]


def build_of(db, version, cache={}):  # noqa: B006 (a cache on purpose)
    """{'features', 'season'} the build of a version was made with (tools/set_flags.py), or None
    (before 2.7.7, or the sources)."""
    if version not in cache:
        snap = db.collection('versions').document(version).get() if db is not None and version else None
        doc = (snap.to_dict() or {}) if snap is not None and snap.exists else {}
        cache[version] = (
            {'features': doc['features'], 'season': doc['season']}
            if doc.get('season') is not None and isinstance(doc.get('features'), dict)
            else None
        )
    return cache[version]


def worktree(version, cache={}, build=None):  # noqa: B006 (a cache on purpose)
    """A checkout of the tag v<version> (made once per run), with its build's flags and season."""
    if version not in cache:
        path = Path(tempfile.mkdtemp(prefix=f'bvb-{version}-'))
        tag = f'v{version}'
        known = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '-q', '--verify', f'refs/tags/{tag}'], check=False)
        if known.returncode != 0:  # released after this checkout was made
            subprocess.run(['git', '-C', str(ROOT), 'fetch', '-q', 'origin', 'tag', tag], check=True)
        subprocess.run(['git', '-C', str(ROOT), 'worktree', 'add', '--detach', str(path), tag], check=True)
        # The version comes from the tag, as in the build (tools/set_version.py): a canary, a beta
        # and the release made from one commit play by their own channel
        subprocess.run([sys.executable, str(ROOT / 'tools' / 'set_version.py'), version, str(path)], check=True)
        if build is not None:  # the flags it was built with (tools/set_flags.py)
            set_flags.write(build, path)
        cache[version] = path
    return cache[version]


def replay(version, raw, build=None):
    """(level, score) the game reaches when its recording is replayed with its version's code."""
    tree = worktree(version, build=build)
    with tempfile.NamedTemporaryFile(suffix='.json.gz', delete=False) as f:
        f.write(raw)
        path = f.name
    script = (
        'import json, os, sys, tempfile\n'
        "os.environ['HOME'] = os.environ['USERPROFILE'] = tempfile.mkdtemp()\n"
        "os.environ['BVB_OFFLINE'] = '1'\n"
        "os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')\n"
        'sys.path.insert(0, os.getcwd())\n'
        'from src.core import state\n'
        'from src.engine import recorder\n'
        'from src.sim import runner\n'
        f'data = recorder.load({path!r})\n'
        # The configuration is the version's own, never the one the recording carries
        "data['config'] = None\n"
        'runner.replay(data)\n'
        "print(json.dumps({'level': state.game.level, 'score': int(state.game.score)}))\n"
    )
    done = subprocess.run(
        [sys.executable, '-c', script], cwd=tree, capture_output=True, text=True, timeout=600, check=False
    )
    os.unlink(path)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip().splitlines()[-1] if done.stderr.strip() else 'replay failed')
    result = json.loads(done.stdout.strip().splitlines()[-1])
    return result['level'], result['score']


def check(doc, raw, build=None):
    """None when the submission is a true game, else why not."""
    version = doc.get('version', '')
    if version_tuple(version) < MIN_VERSION:
        return f'version {version} does not send games'
    try:
        data = json.loads(gzip.decompress(raw))
    except (OSError, ValueError):
        return 'unreadable recording'
    if data.get('version') != version or int(data.get('difficulty', -1)) != int(doc.get('difficulty', -2)):
        return 'the recording does not match the submission'
    try:
        level, score = replay(version, raw, build)
    except Exception as error:
        return f'replay failed: {error}'[:200]
    if (level, score) != (int(doc.get('level', -1)), int(doc.get('score', -1))):
        return f'replay ends at level {level} with {score}, not {doc.get("level")} / {doc.get("score")}'
    return None


def challenge_boards(db, raw, version, rules=None):
    """A weekly challenge game: its challenge's leaderboard, if it was played with that
    challenge's seed and difficulty (else none: it was not that challenge)."""
    data = json.loads(gzip.decompress(raw))
    cid = str(data.get('challenge') or '')
    snap = db.collection('challenges').document(cid).get() if cid else None
    challenge = (snap.to_dict() or {}) if snap is not None and snap.exists else {}
    if not challenge or int(challenge.get('seed', -1)) != int(data.get('seed', -2)):
        return []
    if int(challenge.get('difficulty', 1)) != int(data.get('difficulty', -1)):
        return []
    from src.engine.challenge import rules_of

    if rules_of(challenge) != (data.get('challenge_rules') or {}):
        return []  # played with other rules (eggs, flock, season) than that challenge's
    prefix = channel.prefix(version) if version else ''
    prefix += replays.board_prefix(replays.of_recording(data) if rules is None else rules)
    return [f'{prefix}challenge-{cid}']


def recording_mode(raw):
    """'normal', 'endless', 'challenge' or 'coop': what the recording says it was (older: normal)."""
    try:
        data = json.loads(gzip.decompress(raw))
    except (OSError, ValueError):
        return 'normal'
    return 'coop' if data.get('coop') else data.get('final_mode') or data.get('mode') or 'normal'


def add_to_board(db, board, entry):
    ref = db.collection('boards').document(board)
    snap = ref.get()
    entries = (snap.to_dict() or {}).get('entries', []) if snap.exists else []
    best = {e['uid']: e for e in entries}
    old = best.get(entry['uid'])
    if old is None or entry['score'] > old['score']:
        best[entry['uid']] = entry
    ranked = sorted(best.values(), key=lambda e: (-e['score'], e['date']))[:BOARD_SIZE]
    ref.set({'entries': ranked, 'updated': datetime.datetime.now(datetime.timezone.utc)})


def archive(files):
    """Upload verified recordings to their week's pre-release (made when missing)."""
    if not files or not os.environ.get('GH_TOKEN'):
        return
    by_week = {}
    for path, week in files:
        by_week.setdefault(week, []).append(str(path))
    for week, paths in by_week.items():
        tag = f'recordings-{week}'
        if subprocess.run(['gh', 'release', 'view', tag], capture_output=True, check=False).returncode != 0:
            subprocess.run(
                [
                    'gh',
                    'release',
                    'create',
                    tag,
                    '--prerelease',
                    '--title',
                    f'Verified games {week}',
                    '--notes',
                    'Verified games of the online leaderboards (tools/verify_runs.py).',
                ],
                check=True,
            )
        subprocess.run(['gh', 'release', 'upload', tag, *paths, '--clobber'], check=True)
        print(f'archived {len(paths)} game(s) in {tag}')


def verify(db):
    from google.cloud.firestore_v1.base_query import FieldFilter

    keep = Path(tempfile.mkdtemp(prefix='bvb-verified-'))
    to_archive = []

    pending = list(db.collection('submissions').where(filter=FieldFilter('status', '==', 'pending')).stream())
    print(f'{len(pending)} submission(s) to verify')
    for snap in pending:
        doc = snap.to_dict()
        parts = [db.collection('parts').document(f'{snap.id}-{n}').get() for n in range(int(doc.get('parts', 0)))]
        if not all(p.exists for p in parts):
            age = datetime.datetime.now(datetime.timezone.utc) - snap.create_time
            if age > datetime.timedelta(hours=1):
                snap.reference.update({'status': 'rejected', 'reason': 'incomplete upload'})
            continue
        raw = b''.join(p.to_dict()['data'] for p in parts)
        build = build_of(db, doc.get('version', ''))
        reason = check(doc, raw, build)
        if reason:
            snap.reference.update({'status': 'rejected', 'reason': reason})
            print(f'{snap.id}: rejected, {reason}')
        else:
            player = db.collection('players').document(doc['uid']).get()
            name = (player.to_dict() or {}).get('name') if player.exists else None
            entry = {
                'uid': doc['uid'],
                'name': (name or doc.get('name') or 'Anonymous')[:20],
                'score': int(doc['score']),
                'level': int(doc['level']),
                'version': doc['version'],
                'date': snap.create_time.strftime('%Y-%m-%d'),
                'sid': snap.id,  # the home replays it from the archive (recordings-<week>)
            }
            mode = recording_mode(raw)
            rules = replays.of_recording(json.loads(gzip.decompress(raw)))
            season = build['season'] if build else None
            boards = boards_of(snap.create_time, doc['difficulty'], doc.get('version', ''), mode, rules, season)
            if mode == 'challenge':
                boards = challenge_boards(db, raw, doc.get('version', ''), rules)
            for board in boards:
                add_to_board(db, board, entry)
            snap.reference.update({'status': 'verified'})
            when = snap.create_time.astimezone(datetime.timezone.utc)
            year, week, _day = when.isocalendar()
            name = f"{DIFFICULTIES[int(doc['difficulty'])]}-{int(doc['score']):09d}-{snap.id}.json.gz"
            (keep / name).write_bytes(raw)
            to_archive.append((keep / name, f'{year}-W{week:02d}'))
            print(f'{snap.id}: verified, {entry["score"]} at level {entry["level"]}')
        for p in parts:
            p.reference.delete()
    archive(to_archive)


def wipe(db):
    """Delete every document of every collection, subcollections included (a fresh start)."""
    for collection in db.collections():
        print(f'deleting {collection.id}...', flush=True)
        db.recursive_delete(collection)  # in batches (BulkWriter): no long reads
    print('done')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action', choices=('verify', 'wipe'))
    parser.add_argument('--yes', action='store_true', help='needed by wipe')
    args = parser.parse_args()
    db = client()
    if args.action == 'wipe':
        if not args.yes:
            raise SystemExit('wipe deletes everything: add --yes')
        wipe(db)
    else:
        verify(db)


if __name__ == '__main__':
    main()
