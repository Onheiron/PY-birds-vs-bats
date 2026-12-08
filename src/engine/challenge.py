"""CHALLENGE: the weekly challenge, the same for every player.

A challenge comes from Firebase (``challenges/current``, written by the workflow
.github/workflows/challenge.yml from the file of the week in challenges/): an id
(``2026-W49``), a title, a theme (a few lines), a seed, a difficulty, and when it ends;
optionally the birds that hatch from eggs (``birds``: kind -> weight) and the starting
flock (``flock``: nine kinds).
Everyone plays the same world (the seed) on the same difficulty; the week's games have a
leaderboard of their own (``challenge-<id>``), checked by the verifier like every other.

Only online: without the challenge read from Firebase there is nothing to play.
"""

import datetime

from src.core import state


def current(which='current'):
    """The challenge of the week (a dict), None while not read, 'offline' when it cannot be.
    ``which='season'``: the seasonal challenge (SANTA'S FLOCK at Christmas: src/engine/winter.py)."""
    from src.services import online

    return online.challenge(which)


def active():
    return getattr(state.game, 'mode', 'normal') == 'challenge'


def time_left(challenge, now=None):
    """'3d 4h' left until the challenge ends ('' without an end, 'ended' past it)."""
    ends = str((challenge or {}).get('ends') or '')
    if not ends:
        return ''
    try:
        end = datetime.datetime.fromisoformat(ends.replace('Z', '+00:00'))
    except ValueError:
        return ''
    if end.tzinfo is None:
        end = end.replace(tzinfo=datetime.timezone.utc)
    seconds = (end - (now or datetime.datetime.now(datetime.timezone.utc))).total_seconds()
    if seconds <= 0:
        return 'ended'
    days, rest = divmod(int(seconds), 86400)
    return f'{days}d {rest // 3600}h' if days else f'{rest // 3600}h {rest % 3600 // 60}m'


def start(challenge):
    """A new game of the challenge: its seed, its difficulty."""
    from src.core import constants
    from src.services import save_manager

    difficulty = int(challenge.get('difficulty', 1))
    constants.reload_for_difficulty(difficulty)
    rules = rules_of(challenge)
    state.init(int(challenge['seed']), flock=rules.get('flock'))
    save_manager.load_default_settings()
    state.settings.difficulty = difficulty
    state.game.mode = 'challenge'
    state.game.challenge = str(challenge['id'])
    state.game.challenge_rules = rules
    state.ui.show_title = False


def rules_of(challenge):
    """The rules a challenge changes: 'birds' (the kinds that hatch, with their weights),
    'flock' (the starting flock, the same for everyone) and 'season' (a seasonal challenge's
    own mechanics: 'christmas', src/engine/winter.py). Only what is there."""
    rules = {}
    season = (challenge or {}).get('season')
    if season:
        rules['season'] = str(season)
    birds = (challenge or {}).get('birds')
    if isinstance(birds, dict) and birds:
        rules['birds'] = {str(k).upper(): float(v) for k, v in birds.items() if float(v) > 0}
    flock = (challenge or {}).get('flock')
    if isinstance(flock, list) and flock:
        rules['flock'] = [str(k).upper() for k in flock]
    return rules
