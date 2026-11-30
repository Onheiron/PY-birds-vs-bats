#!/usr/bin/env python3
"""Publish the weekly challenge to Firebase (run by .github/workflows/challenge.yml).

    python3 tools/publish_challenge.py            # this week's file, challenges/<YYYY-Www>.yml
    python3 tools/publish_challenge.py 2026-W50   # a given week
    python3 tools/publish_challenge.py --check    # every file valid, nothing published

Writes challenges/<week> and challenges/current (what the game reads). Needs firebase-admin
and the service account in FIREBASE_SERVICE_ACCOUNT, like tools/verify_runs.py.
"""

import argparse
import datetime
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'challenges'
FIELDS = {'title': str, 'theme': str, 'seed': int, 'difficulty': int}


def week_id(when=None):
    when = when or datetime.datetime.now(datetime.timezone.utc)
    year, week, _day = when.isocalendar()
    return f'{year}-W{week:02d}'


def week_bounds(week):
    """(start, end) of an ISO week, UTC: Monday 00:00 to the next Monday 00:00."""
    year, number = week.split('-W')
    start = datetime.datetime.fromisocalendar(int(year), int(number), 1).replace(tzinfo=datetime.timezone.utc)
    return start, start + datetime.timedelta(days=7)


def load(week):
    """The challenge of a week as Firebase gets it; raises ValueError when the file is wrong."""
    path = FOLDER / f'{week}.yml'
    data = yaml.safe_load(path.read_text(encoding='utf-8')) or {}
    for name, kind in FIELDS.items():
        if not isinstance(data.get(name), kind):
            raise ValueError(f'{path.name}: {name} must be {kind.__name__}')
    if not 0 <= data['difficulty'] <= 3:
        raise ValueError(f'{path.name}: difficulty is 0-3')
    unknown = set(data) - set(FIELDS)
    if unknown:
        raise ValueError(f'{path.name}: unknown fields {sorted(unknown)}')
    start, end = week_bounds(week)
    return {**data, 'id': week, 'starts': start.isoformat(), 'ends': end.isoformat()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('week', nargs='?', help='YYYY-Www (default: this week)')
    parser.add_argument('--check', action='store_true', help='validate every file, publish nothing')
    args = parser.parse_args(argv)
    if args.check:
        for path in sorted(FOLDER.glob('*-W*.yml')):
            load(path.stem)
            print(f'{path.name}: ok')
        return 0
    week = args.week or week_id()
    if not (FOLDER / f'{week}.yml').exists():
        print(f'no challenge for {week}: last week stays (ended)')
        return 0
    challenge = load(week)
    sys.path.insert(0, str(ROOT / 'tools'))
    from verify_runs import client

    db = client()
    db.collection('challenges').document(week).set(challenge)
    db.collection('challenges').document('current').set(challenge)
    print(f'published {week}: {challenge["title"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
