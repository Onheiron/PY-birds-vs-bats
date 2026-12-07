"""The gradual rollout of a channel: the Firestore document rollout/<channel> (docs/publishing.md).

    {version: '2.7.7', percent: 10, previous: '2.7.6'}

Every beta or release build reads its channel's document at the title (src/services/updater.py):
a computer whose bucket (0-99, from its random client id) is below ``percent`` updates to
``version``, the others to ``previous``. So:

- gradual rollout: the same version at 10, then 50, then 100;
- A/B test: two versions live at once, split by ``percent`` (analytics records each player's
  version);
- rollback: ``version`` set back to the old one at 100 (builds move down to it).

Canary builds do not read it: they always take the newest canary.

    python tools/rollout.py show beta
    python tools/rollout.py set beta 2.7.7b1 10              # previous: the doc's version before
    python tools/rollout.py set release 2.7.7 0 --previous 2.7.6

Writing needs FIREBASE_SERVICE_ACCOUNT (the service account's JSON, the GitHub secret); the
workflow Rollout runs it. Anyone may read the document (firestore.rules).
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core import channel  # noqa: E402

CHANNELS = (channel.BETA, channel.RELEASE)
VERSION = re.compile(r'^\d+\.\d+\.\d+(a\d+|b\d+|rc\d+)?$')


def client():
    import firebase_admin
    from firebase_admin import credentials, firestore

    info = json.loads(os.environ['FIREBASE_SERVICE_ACCOUNT'])
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(info))
    return firestore.client()


def next_doc(current, name, version, percent, previous=None):
    """The new rollout document of channel ``name``; ValueError when it is not valid.

    ``previous`` left out: the version the document had (when the version changes), else the
    previous it had."""
    version = version.lstrip('vV')
    if name not in CHANNELS:
        raise ValueError(f'channel {name!r}: only {", ".join(CHANNELS)} have a rollout')
    if not VERSION.match(version) or channel.of(version) != name:
        raise ValueError(f'{version!r} is not a {name} version')
    if not 0 <= int(percent) <= 100:
        raise ValueError('percent must be 0-100')
    current = current or {}
    if previous is None:
        if current.get('version') and current['version'] != version:
            previous = current['version']
        else:
            previous = current.get('previous') or ''
    previous = str(previous).lstrip('vV')
    if previous and (not VERSION.match(previous) or channel.of(previous) != name):
        raise ValueError(f'previous {previous!r} is not a {name} version')
    if previous == version:
        previous = ''
    return {'version': version, 'percent': int(percent), 'previous': previous}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    show = sub.add_parser('show', help='print the rollout document of a channel')
    show.add_argument('channel', choices=CHANNELS)
    put = sub.add_parser('set', help='write the rollout document of a channel')
    put.add_argument('channel', choices=CHANNELS)
    put.add_argument('version')
    put.add_argument('percent', type=int)
    put.add_argument('--previous', default=None, help="the other version ('' for none)")
    put.add_argument(
        '--if-missing-previous', default='', help='previous when the channel has no document yet (the workflow)'
    )
    args = parser.parse_args()

    ref = client().collection('rollout').document(args.channel)
    snapshot = ref.get()
    current = snapshot.to_dict() if snapshot.exists else None
    if args.command == 'show':
        print(json.dumps(current))
        return
    previous = args.previous
    if current is None and previous is None:
        previous = args.if_missing_previous
    try:
        doc = next_doc(current, args.channel, args.version, args.percent, previous)
    except ValueError as error:
        sys.exit(f'rollout: {error}')
    ref.set(doc)
    print(f'rollout/{args.channel}: {json.dumps(current)} -> {json.dumps(doc)}')


if __name__ == '__main__':
    main()
