#!/usr/bin/env python3
"""Write the version of a build into src/__init__.py (the release workflow, from the git tag):

    python3 tools/set_version.py 2.7.6.dev12 [checkout]

The code on main carries the version of the next release as a canary (``X.Y.Z.dev0``); every
build takes its own from the tag it is made from (v2.7.6.dev12, v2.7.6b1, v2.7.6), so one
commit can be a canary, a beta and the release (src/core/channel.py).
"""

import re
import sys
from pathlib import Path

VERSION = re.compile(r'^\d+\.\d+\.\d+(\.dev\d+|a\d+|b\d+|rc\d+)?$')


def main(argv):
    if not argv or not VERSION.match(argv[0]):
        sys.exit('usage: set_version.py X.Y.Z[.devN|aN|bN|rcN] [checkout]')
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    path = root / 'src' / '__init__.py'
    text = path.read_text(encoding='utf-8')
    new, count = re.subn(r'^__version__ = .*$', f'__version__ = "{argv[0]}"', text, flags=re.M)
    if count != 1:
        sys.exit(f'{path}: no __version__ line')
    path.write_text(new, encoding='utf-8')
    print(f'{path}: {argv[0]}')


if __name__ == '__main__':
    main(sys.argv[1:])
