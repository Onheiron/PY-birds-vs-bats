#!/usr/bin/env python3
"""Cut the Japanese font to the characters the game uses (src/i18n/ja.py).

    pip install fonttools
    python3 tools/subset_cjk_font.py NotoSansMonoCJKjp-Regular.otf

The full font (Noto Sans Mono CJK JP, SIL Open Font License, from
github.com/notofonts/noto-cjk) is 16 MB; the game ships only the kana, the
punctuation and the kanji its translations use, in
media/fonts/NotoSansMonoCJKjp-subset.otf. Run it again after changing ja.py.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'media' / 'fonts' / 'NotoSansMonoCJKjp-subset.otf'


def characters():
    from src.i18n import LANGUAGES, ja

    chars = set()
    for text in [*ja.STRINGS.values(), *LANGUAGES.values()]:
        chars.update(c for c in text if ord(c) > 0x2E7F)
    ranges = ((0x3000, 0x30FF), (0xFF01, 0xFF60))  # punctuation, hiragana, katakana, full-width forms
    for low, high in ranges:
        chars.update(chr(c) for c in range(low, high + 1))
    return chars


def main():
    from fontTools import subset

    source = sys.argv[1]
    chars = characters()
    options = subset.Options()
    options.layout_features = []
    options.name_IDs = ['*']
    options.notdef_outline = True
    font = subset.load_font(source, options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=[ord(c) for c in chars])
    subsetter.subset(font)
    subset.save_font(font, str(OUT), options)
    print(f'{len(chars)} characters, {OUT.stat().st_size // 1024} KB: {OUT}')


if __name__ == '__main__':
    main()
