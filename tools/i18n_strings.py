#!/usr/bin/env python3
"""The texts of the game a language does not translate yet (src/i18n).

    python3 tools/i18n_strings.py it            # the texts src/i18n/it.py lacks
    python3 tools/i18n_strings.py ja --all      # every text found, translated or not

Texts are found by asking the game for them: every screen of the menus, the home,
the cards, the tutorial, the game over screen and a short game played by the bot
are drawn, and every text the drawing asks ``tr`` for is collected (a text with a
number in it is shown once per number: it wants a template, '{n} swaps').
"""

import argparse
import contextlib
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def collect():
    os.environ['HOME'] = os.environ['USERPROFILE'] = tempfile.mkdtemp(prefix='bvb-i18n-')
    os.environ['BVB_OFFLINE'] = '1'
    os.chdir(ROOT)
    from src import i18n
    from src.core import state
    from src.engine import cards, loop, menus, tutorial
    from src.sim import runner
    from src.ui import controls, terminal
    from src.ui.framebuffer import get_framebuffer
    from src.ui.layers import title
    from src.ui.layers.menus import HINTS, draw_screen, title_style

    seen = set()
    i18n._record = seen
    terminal.write_frame = lambda frame: None

    # A short game: notifications, cards, the HUD, the pause menu
    original_step = loop.Session.step
    count = [0]

    def step(session):
        result = original_step(session)
        count[0] += 1
        if count[0] % 15 == 0:
            from src.ui.render import render_game

            render_game()
        return result

    loop.Session.step = step
    try:
        from src.sim.bot import PROFILES

        runner.run(runner.RunConfig(seed=7, difficulty=1, skill=PROFILES['expert'], max_minutes=12))
    finally:
        loop.Session.step = original_step

    # Every menu screen, from the title and from the pause menu
    fb = get_framebuffer()
    for show_title in (True, False):
        state.ui.show_title = show_title
        for screen in menus.SCREENS.values():
            with contextlib.suppress(Exception):  # a screen that needs a game going
                draw_screen(fb, title_style(9), screen, 0)
    state.ui.show_title = True
    menus.open_title()
    title.render_title_screen()
    for template in HINTS.values():
        controls.hint(template)
    # Cards, tips, pages
    for card_id, entry in cards._catalog().items():
        for rarity in cards.RARITIES[:5]:
            if cards._allowed(entry, rarity):
                info = cards.card_info(cards._make_card(card_id, entry, rarity))
                for text in (info['name'], info['text'], info['kind'], info['duration'], info['rarity'].upper()):
                    i18n.tr(text)
                for line, _good in info['lines']:
                    i18n.tr(line)
    for tips in (tutorial.TIPS, tutorial.BIRD_TIPS):
        for tip_title, text in tips.values():
            i18n.tr(tip_title.upper())
            controls.hint(text)
    i18n._record = None
    return seen


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('language')
    parser.add_argument('--all', action='store_true')
    args = parser.parse_args()
    seen = collect()
    from src import i18n

    i18n.set_language(args.language)
    for text in sorted(seen):
        if not any(c.isalpha() for c in text):
            continue
        if args.all or i18n.tr(text) == text:
            print(repr(text))


if __name__ == '__main__':
    main()
