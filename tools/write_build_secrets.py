#!/usr/bin/env python3
"""Write src/services/build_secrets.py from the release workflow's secrets (never committed).

    GA_API_SECRET=... SENTRY_DSN=... python3 tools/write_build_secrets.py

GA_API_SECRET: the analytics (src/services/analytics.py); SENTRY_DSN: the crash reports
(src/services/crash_report.py). A secret that is not set is written empty: that part sends nothing.
"""

import json
import os
from pathlib import Path

NAMES = ('GA_API_SECRET', 'SENTRY_DSN')
TARGET = Path(__file__).resolve().parent.parent / 'src' / 'services' / 'build_secrets.py'


def main():
    TARGET.write_text(''.join(f'{name} = {json.dumps(os.environ.get(name, ""))}\n' for name in NAMES))
    print('build secrets:', ', '.join(f'{n} {"set" if os.environ.get(n) else "empty"}' for n in NAMES))


if __name__ == '__main__':
    main()
