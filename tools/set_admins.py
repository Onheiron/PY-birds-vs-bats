"""The admins of the admin site (web/): admins/<uid> for each e-mail of ADMIN_EMAILS.

    ADMIN_EMAILS="a@example.com,b@example.com" python tools/set_admins.py

The e-mails come from the GitHub secret ADMIN_EMAILS (never in the repository); each must have
signed in once on the site with Google (Firebase Auth). Admins not listed any more are removed.
Run by the workflow Online, action admins. Needs FIREBASE_SERVICE_ACCOUNT.
"""

import json
import os
import sys


def main():
    import firebase_admin
    from firebase_admin import auth, credentials, firestore

    emails = [e.strip() for e in os.environ.get('ADMIN_EMAILS', '').split(',') if e.strip()]
    if not emails:
        sys.exit('ADMIN_EMAILS is empty')
    if not firebase_admin._apps:
        firebase_admin.initialize_app(credentials.Certificate(json.loads(os.environ['FIREBASE_SERVICE_ACCOUNT'])))
    db = firestore.client()
    keep = set()
    for n, email in enumerate(emails, 1):
        try:
            user = auth.get_user_by_email(email)
        except auth.UserNotFoundError:
            print(f'admin {n}: not signed in on the site yet (sign in with Google once, then run this again)')
            continue
        db.collection('admins').document(user.uid).set({'admin': True})
        keep.add(user.uid)
        print(f'admin {n}: set')
    for doc in db.collection('admins').stream():
        if doc.id not in keep:
            doc.reference.delete()
            print('an admin not listed any more: removed')


if __name__ == '__main__':
    main()
