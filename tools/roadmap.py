"""The roadmap of the admin site (web/, tab Roadmap): the Firestore collection roadmap/<id>.

    python tools/roadmap.py seed docs/roadmap.json   # add the cards of the file, by their id
    python tools/roadmap.py show

``seed`` writes each card of the file as roadmap/<id>. A card already there keeps its column (it
may have been moved on the site); its other fields take the file's. Writing needs
FIREBASE_SERVICE_ACCOUNT (the workflow Online, action roadmap).
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.rollout import client  # noqa: E402

COLUMNS = ('ideas', 'proposed', 'approved', 'dev', 'beta', 'released', 'cleanup')
KINDS = ('feature', 'balance', 'bug', 'infra')
FIELDS = ('title', 'description', 'kind', 'priority', 'column', 'flag', 'target', 'notes')


def card_doc(card, existing=None):
    """The document of ``card`` (a dict of the file), keeping the column of ``existing``."""
    if card.get('column', 'ideas') not in COLUMNS or card.get('kind', 'feature') not in KINDS:
        raise ValueError(f"card {card.get('id')}: bad column or kind")
    doc = {key: card.get(key, '') for key in FIELDS}
    doc['kind'] = doc['kind'] or 'feature'
    doc['column'] = (existing or {}).get('column') or doc['column'] or 'ideas'
    doc['priority'] = int(card.get('priority', 2))
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    seed = sub.add_parser('seed')
    seed.add_argument('file')
    sub.add_parser('show')
    args = parser.parse_args()

    from google.cloud.firestore import SERVER_TIMESTAMP

    db = client()
    if args.command == 'show':
        for snap in db.collection('roadmap').stream():
            data = snap.to_dict()
            print(f"{data.get('column', '?'):<9} {snap.id:<24} {data.get('title', '')}")
        return
    cards = json.loads(Path(args.file).read_text(encoding='utf-8'))
    for card in cards:
        ref = db.collection('roadmap').document(card['id'])
        snap = ref.get()
        doc = card_doc(card, snap.to_dict() if snap.exists else None)
        doc['updated'] = SERVER_TIMESTAMP
        if not snap.exists:
            doc['created'] = SERVER_TIMESTAMP
        ref.set(doc, merge=True)
        print(f"{'updated' if snap.exists else 'added':<8} {doc['column']:<9} {card['id']}")


if __name__ == '__main__':
    main()
