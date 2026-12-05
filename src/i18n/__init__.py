"""Languages: the English texts of the game, said in the language chosen in SETTINGS > LANGUAGE.

The game is written in English; ``tr(text)`` gives a text in the language chosen.
Each language is a module of this package (``it.py``, ``ja.py``) with ``STRINGS``:
English text -> translation. A text with values in it is translated by a template
whose values are in braces: ``'{n} swaps': '{n} scambi'`` translates ``'3 swaps'``.
A text without a translation stays in English.

Wide characters (Japanese) take two cells on the screen: ``width`` and ``clip``
measure and cut texts by cells, the framebuffer gives them their second cell.
"""

import importlib
import re
import unicodedata

LANGUAGES = {'en': 'English', 'it': 'Italiano', 'ja': '日本語'}

_language = 'en'
_strings = {}
_templates = []  # (regex, translation)
_cache = {}


def language():
    return _language


def _setting():
    from src.core import state

    return getattr(getattr(state, 'settings', None), 'language', None)


def set_language(code):
    """Use the language ``code`` (one of LANGUAGES; anything else: English) until
    SETTINGS > LANGUAGE changes."""
    global _language, _strings, _templates
    code = code if code in LANGUAGES else 'en'
    _applied[0] = _setting()
    _language = code
    _cache.clear()
    if code == 'en':
        _strings, _templates = {}, []
        return
    module = importlib.import_module(f'src.i18n.{code}')
    _strings = dict(module.STRINGS)
    # The most specific template first: 'Wave {n} in {s}s' before 'Wave {n}'
    keys = sorted((k for k in _strings if '{' in k), key=lambda k: -len(re.sub(r'\{\w+\}', '', k)))
    _templates = [(_pattern(key), _strings[key]) for key in keys]


def cycle(step=1):
    """The next language (SETTINGS > LANGUAGE)."""
    sync()
    codes = list(LANGUAGES)
    code = codes[(codes.index(_language) + step) % len(codes)]
    set_language(code)
    _applied[0] = code  # the menu stores it in the setting right after
    return _language


def name():
    sync()
    return LANGUAGES[_language]


def _pattern(template):
    out, named = [], set()
    for part in re.split(r'(\{\w+\})', template):
        if re.fullmatch(r'\{\w+\}', part):
            name = part[1:-1]
            out.append(f'(?P={name})' if name in named else f'(?P<{name}>.+?)')
            named.add(name)
        else:
            out.append(re.escape(part))
    return re.compile(f"^{''.join(out)}$", re.S)


_applied = ['unset']  # the setting the language was set from
_record = None  # a set that collects every text asked for (tools/i18n_strings.py)


def system_language():
    """The computer's language when the game has it, else English."""
    import locale
    import os

    for value in (os.environ.get('LANGUAGE'), os.environ.get('LC_ALL'), os.environ.get('LANG')):
        if value:
            code = value.split(':')[0][:2].lower()
            return code if code in LANGUAGES else 'en'
    try:
        code = (locale.getlocale()[0] or '')[:2].lower()
    except ValueError:
        code = ''
    return code if code in LANGUAGES else 'en'


def sync():
    """Follow SETTINGS > LANGUAGE (state.settings.language; None: the computer's language)."""
    setting = _setting()
    if setting != _applied[0]:
        set_language(setting or system_language())


def tr(text):
    """``text`` in the language chosen (as it is when there is no translation)."""
    sync()
    if _record is not None and isinstance(text, str) and text.strip():
        _record.add(text)
    if _language == 'en' or not text or not isinstance(text, str):
        return text
    found = _cache.get(text)
    if found is not None:
        return found
    found = _strings.get(text)
    if found is None:
        # Keep the spaces around the text (menus pad their lines)
        core = text.strip()
        if core != text and core:
            inner = tr(core)
            found = text.replace(core, inner, 1) if inner != core else text
        else:
            found = text
            for regex, translation in _templates:
                match = regex.match(text)
                if match:
                    values = {k: tr(v) for k, v in match.groupdict().items()}
                    found = translation.format(**values)
                    break
    if len(_cache) > 5000:
        _cache.clear()
    _cache[text] = found
    return found


def is_wide(char):
    return unicodedata.east_asian_width(char) in ('W', 'F')


def width(text):
    """Cells ``text`` takes on the screen (a wide character takes two)."""
    text = str(text)
    if text.isascii():
        return len(text)
    return sum(2 if is_wide(c) else 1 for c in text)


def clip(text, cells):
    """``text`` cut to ``cells`` cells."""
    text = str(text)
    if text.isascii():
        return text[: max(0, cells)]
    out, used = [], 0
    for char in text:
        w = 2 if is_wide(char) else 1
        if used + w > cells:
            break
        out.append(char)
        used += w
    return ''.join(out)


def pad(text, cells):
    """``text`` cut or padded with spaces to ``cells`` cells."""
    text = clip(text, cells)
    return text + ' ' * (cells - width(text))


def center(text, cells):
    """``text`` centred in ``cells`` cells."""
    text = clip(text, cells)
    room = cells - width(text)
    return ' ' * (room // 2) + text + ' ' * (room - room // 2)


def wrap(text, cells):
    """``text`` in lines of ``cells`` cells at most: cut at spaces, or anywhere in a word
    too long for a line (Japanese has no spaces)."""
    lines, line = [], ''
    for word in str(text).split():
        while width(word) > cells:
            room = cells - (width(line) + 1 if line else 0)
            if room < 2:
                lines.append(line)
                line, room = '', cells
            head = clip(word, room)
            lines.append(f'{line} {head}' if line else head)
            line, word = '', word[len(head) :]
        if line and width(line) + 1 + width(word) > cells:
            lines.append(line)
            line = word
        elif word:
            line = f'{line} {word}' if line else word
    if line:
        lines.append(line)
    return lines
