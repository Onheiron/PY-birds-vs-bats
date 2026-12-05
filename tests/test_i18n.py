"""Languages (src/i18n): translations, templates, wide characters."""

import pytest

from src import i18n
from src.core import state
from src.ui.framebuffer import WIDE_TAIL, FrameBuffer


@pytest.fixture(autouse=True)
def english_after():
    yield
    state.settings.language = 'en'
    i18n.set_language('en')


def test_english_is_the_text_itself():
    i18n.set_language('en')
    assert i18n.tr('NEW GAME') == 'NEW GAME'


def test_italian_texts_and_templates():
    i18n.set_language('it')
    assert i18n.tr('NEW GAME') == 'NUOVA PARTITA'
    assert i18n.tr('  NEW GAME') == '  NUOVA PARTITA'  # menus pad their lines
    assert i18n.tr('Wave 3 in 2s') == 'Ondata 3 tra 2s'  # the most specific template wins
    assert i18n.tr('Wave 3') == 'Ondata 3'
    assert i18n.tr('THIS WEEK · ADVENTURE') == 'QUESTA SETTIMANA · AVVENTURA'  # values translated too
    assert i18n.tr('+12.8% damage') == '+12.8% danni'
    assert i18n.tr('Something new') == 'Something new'  # no translation: English


def test_the_setting_picks_the_language():
    state.settings.language = 'ja'
    assert i18n.tr('NEW GAME') == 'はじめから'
    state.settings.language = 'it'
    assert i18n.tr('NEW GAME') == 'NUOVA PARTITA'


def test_every_language_has_the_same_templates_as_its_text():
    import re

    from src.i18n import it, ja

    for strings in (it.STRINGS, ja.STRINGS):
        for key, value in strings.items():
            assert set(re.findall(r'\{\w+\}', key)) == set(re.findall(r'\{\w+\}', value)), key


def test_wide_characters_take_two_cells():
    assert i18n.width('設定') == 4
    assert i18n.clip('はじめから', 5) == 'はじ'
    assert i18n.pad('設定', 6) == '設定  '
    assert i18n.wrap('鳥は落ちてくる。カーソル', 8) == ['鳥は落ち', 'てくる。', 'カーソル']
    fb = FrameBuffer(6, 1)
    fb.put_string(0, 0, 'a設定')
    assert [c[0] for c in fb.current[0][:5]] == ['a', '設', WIDE_TAIL, '定', WIDE_TAIL]
    fb.put_string(0, 0, '設定語')  # the third does not fit whole
    assert [c[0] for c in fb.current[0]] == ['設', WIDE_TAIL, '定', WIDE_TAIL, '語', WIDE_TAIL]


def test_the_font_has_every_japanese_character():
    from pathlib import Path

    font = Path(__file__).resolve().parent.parent / 'media' / 'fonts' / 'NotoSansMonoCJKjp-subset.otf'
    fontTools = pytest.importorskip('fontTools.ttLib')
    cmap = fontTools.TTFont(str(font)).getBestCmap()
    from src.i18n import LANGUAGES, ja

    missing = {c for text in [*ja.STRINGS.values(), *LANGUAGES.values()] for c in text if i18n.is_wide(c)}
    missing = {c for c in missing if ord(c) not in cmap}
    assert not missing, f'run tools/subset_cjk_font.py: {"".join(sorted(missing))}'
