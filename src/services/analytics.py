"""Anonymous play statistics, sent to Google Analytics 4 (the Measurement Protocol).

Only with the player's consent (the ONLINE question at the first start, then
SETTINGS > ONLINE). Nothing personal is sent: a random id made on this computer
(~/.bvb/analytics.json, not the leaderboards' account), the version and the kind
of build, and what happens in the game:

    app_start          first (the very first start on this computer)
    game_start         difficulty, continued, level
    level_reached      level, world
    level_summary      at the end of every level: swaps, eggs dropped / taken / lost,
                       birds added / lost (and lost while scared), bats killed, powers,
                       cards, rerolls, skips, gear max / average, seconds, lives, bat abilities,
                       wave bats' average hits to KO (bat_hits) and seconds alive (bat_life)
    gear_reached       a new top gear in the run
    bird_added         kind, rarity
    card_taken         card, kind, rarity, card level
    boss_reached       boss, level, backlog (wave bats left when the miles got to it), wait (s)
    pact_made, merchant_bought, boss_defeated (seconds, lives)
    game_end           reason (game_over / left), level, score, minutes, top gear
    tutorial_skipped   tip (the one on screen when it was skipped)

The Measurement ID is in config.yml (``online.analytics.measurement_id``); the API
secret is written into the downloadable builds by the release workflow (the GitHub
secret GA_API_SECRET, as src/services/build_secrets.py, never in the repository).
Without it nothing is sent. Every call is made in the background and fails quietly.
The simulator, the bot and the tests never send anything (``online.disabled``).
"""

import json
import threading
import time
import uuid
from pathlib import Path

from src import __version__
from src.core import state

ENDPOINT = 'https://www.google-analytics.com/mp/collect'
TIMEOUT = 10
_session = {'id': None, 'started': None}


def _secret():
    try:
        from src.services import build_secrets
    except ImportError:
        return None
    return getattr(build_secrets, 'GA_API_SECRET', None) or None


def _measurement_id():
    from src.services import online

    node = online._cfg().get('analytics')
    node = node if isinstance(node, dict) else vars(node) if node is not None else {}
    return node.get('measurement_id')


def enabled():
    from src.services import online

    return (
        not online.disabled
        and not getattr(state, '_replaying', False)  # watching a replay (REPLAYS) counts nothing
        and getattr(state.settings, 'data_consent', None) is True
        and getattr(state.settings, 'online_enabled', True)
        and bool(_measurement_id())
        and bool(_secret())
    )


def _client_file():
    from src.services.save_manager import SAVE_DIR_NAME

    return Path.home() / SAVE_DIR_NAME / 'analytics.json'


def client_id():
    """(this computer's random id, True if it was made just now)."""
    path = _client_file()
    try:
        return json.loads(path.read_text(encoding='utf-8'))['client_id'], False
    except (OSError, ValueError, KeyError):
        pass
    cid = str(uuid.uuid4())
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'client_id': cid}), encoding='utf-8')
    except OSError:
        pass
    return cid, True


def _build():
    from src.services import updater

    return updater.build() or 'source'


def payload(name, params, cid):
    """The Measurement Protocol body of one event."""
    if _session['id'] is None:
        _session['id'] = int(time.time())
        _session['started'] = time.monotonic()
    params = dict(params)
    params.setdefault('session_id', _session['id'])
    params.setdefault('engagement_time_msec', 100)
    return {
        'client_id': cid,
        'user_properties': {'build': {'value': _build()}, 'version': {'value': __version__}},
        'events': [{'name': name, 'params': params}],
    }


def _post(body):
    import urllib.request

    from src.services import net

    url = f'{ENDPOINT}?measurement_id={_measurement_id()}&api_secret={_secret()}'
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}, method='POST'
    )
    try:
        with net.urlopen(request, timeout=TIMEOUT):
            pass
    except Exception:  # offline, blocked: statistics are never worth an error
        pass


def event(name, **params):
    """Send one event in the background (nothing without consent, a secret or a network)."""
    if not enabled():
        return
    cid, _new = client_id()
    body = payload(name, {k: v for k, v in params.items() if v is not None}, cid)
    threading.Thread(target=_post, args=(body,), daemon=True).start()


def app_start():
    if not enabled():
        return
    _cid, new = client_id()
    event('app_start', first=new)


# ----------------------------------------------------------------------------- game events
#
# Single events for what matters one at a time (a bird added, a card, a pact, a boss, a
# new top gear), and one level_summary at the end of every level with the counts of what
# happened in it (swaps, eggs dropped / taken / lost, birds added / lost, gear...): a few
# requests a level instead of hundreds. The counters only listen; they never change the game.

DIFFICULTY_NAMES = ('peaceful', 'adventure', 'survival', 'legendary')
_game = {'start': None, 'top_gear': 0}
_level = {}


def _difficulty():
    return DIFFICULTY_NAMES[max(0, min(3, int(state.settings.difficulty)))]


def _now():
    from src.engine import clock

    return clock.now()


def _new_level():
    _level.clear()
    _level.update(
        level=int(state.game.level),
        world=int(state.game.level_group),
        start=_now(),
        gear_since=_now(),
        gear_now=int(state.game.speed),
        gear_time=0.0,
        gear_max=int(state.game.speed),
        swaps=0,
        eggs_dropped=0,
        eggs_taken=0,
        eggs_lost=0,
        birds_added=0,
        birds_lost=0,
        birds_lost_scared=0,
        bats_killed=0,
        powers=0,
        cards=0,
        rerolls=0,
        skips=0,
        bat_abilities=0,
    )
    _bats.clear()


# The bats of the level: hits taken by each (by id) and the kills' totals
_bats = {}


def _count(name, n=1):
    if _level:
        _level[name] = _level.get(name, 0) + n


def _close_gear_span():
    now = _now()
    _level['gear_time'] += _level['gear_now'] * (now - _level['gear_since'])
    _level['gear_since'] = now


def _level_summary(ended):
    """The level just over (or left): its counts, as one event."""
    if not _level:
        return
    _close_gear_span()
    seconds = max(0.0, _now() - _level['start'])
    hidden = ('start', 'gear_since', 'gear_now', 'gear_time', 'kills', 'kill_hits', 'kill_life', 'waiting')
    fields = {k: v for k, v in _level.items() if k not in hidden}
    kills = _level.get('kills', 0)
    event(
        'level_summary',
        **fields,
        ended=ended,
        seconds=round(seconds, 1),
        gear_avg=round(_level['gear_time'] / seconds, 2) if seconds > 0 else _level['gear_max'],
        lives=int(state.game.lives),
        difficulty=_difficulty(),
        bat_hits=round(_level.get('kill_hits', 0) / kills, 1) if kills else None,
        bat_life=round(_level.get('kill_life', 0) / kills, 1) if kills else None,
    )


def game_started(continued):
    _game['start'] = time.monotonic()
    _game['top_gear'] = int(state.game.speed)
    _new_level()
    event(
        'game_start',
        difficulty=_difficulty(),
        continued=bool(continued),
        level=int(state.game.level),
        mode=getattr(state.game, 'mode', 'normal'),
    )


def game_ended():
    reason = 'game_over' if state.game.lives <= 0 else 'left'
    _level_summary(ended=reason)
    _level.clear()
    minutes = (time.monotonic() - _game['start']) / 60 if _game['start'] else None
    event(
        'game_end',
        reason=reason,
        level=int(state.game.level),
        score=int(state.game.score),
        minutes=round(minutes, 1) if minutes is not None else None,
        top_gear=_game['top_gear'],
        difficulty=_difficulty(),
        mode=getattr(state.game, 'mode', 'normal'),
        loop=int(getattr(state.game, 'loop', 1)),
    )


def _on_level_up(level=None, **_fields):
    _level_summary(ended='level_up')
    _new_level()
    event('level_reached', level=int(level or state.game.level), world=int(state.game.level_group))


def _on_gear(gear=None, **_fields):
    if not _level:
        return
    _close_gear_span()
    _level['gear_now'] = int(gear)
    _level['gear_max'] = max(_level['gear_max'], int(gear))
    if int(gear) > _game['top_gear']:
        _game['top_gear'] = int(gear)
        event('gear_reached', gear=int(gear), level=int(state.game.level))


def _is_egg(loot):
    return (loot or {}).get('type') == 'egg'


def _on_loot_dropped(loot=None, **_fields):
    if _is_egg(loot):
        _count('eggs_dropped')


def _on_loot_collected(loot=None, **_fields):
    if _is_egg(loot):
        _count('eggs_taken')


def _on_loot_expired(loot=None, **_fields):
    if _is_egg(loot):
        _count('eggs_lost')


def _on_bat_hit(bat=None, **_fields):
    if bat is not None:
        _bats[id(bat)] = _bats.get(id(bat), 0) + 1


def _on_bat_killed(bat=None, **_fields):
    _count('bats_killed')
    if bat is None or not _level:
        return
    hits = _bats.pop(id(bat), 0)
    if bat.get('wave') is None:
        return  # hits to KO and life: wave bats only
    _count('kills')
    _count('kill_hits', hits)
    _count('kill_life', max(0.0, _now() - bat.get('spawn_ts', _now())))


def _on_boss_waiting(**_fields):
    """The miles stopped at the boss: bats of the level's waves still alive or to come."""
    if _level and 'waiting' not in _level:
        from src.engine.logic import waves

        _level['waiting'] = (_now(), waves.bats_left())


def _bird_kind(color):
    from src.entities.bird_types import get_bird_type_by_color

    return str(get_bird_type_by_color(color) or 'unknown')


def _on_bird_hatched(bird=None, egg=None, loot=None, **_fields):
    _count('birds_added')
    rarity = (loot or {}).get('rarity') if isinstance(loot, dict) else None
    event(
        'bird_added',
        kind=_bird_kind(state.birds.colors[bird]) if bird is not None else None,
        rarity=rarity,
        level=int(state.game.level),
    )


def _on_bird_lost(bird=None, cause=None, **_fields):
    _count('birds_lost')
    if bird is not None and bird in state.special.scared_birds:
        _count('birds_lost_scared')


def _on_choice_made(offer=None, card=None, **_fields):
    card = card or {}
    kind = (offer or {}).get('kind')
    if card.get('id') == 'skip':
        _count('skips')
        return
    if kind == 'pact':
        event('pact_made', pact=card.get('id'), level=int(state.game.level))
        return
    if kind == 'merchant':
        event('merchant_bought', ware=card.get('id'), level=int(state.game.level))
        return
    _count('cards')
    from src.engine import cards

    levels = state.choice.levels
    event(
        'card_taken',
        card=card.get('id'),
        card_kind=card.get('kind'),
        rarity=card.get('rarity'),
        card_level=levels.get(card.get('id')) if cards.limited(card) else None,
        level=int(state.game.level),
    )


def _on_boss_spawned(boss_type=None, **_fields):
    _game['boss_start'] = _now()
    since, backlog = _level.get('waiting') or (None, 0)
    event(
        'boss_reached',
        boss=boss_type,
        level=int(state.game.level),
        backlog=backlog,  # wave bats left when the miles reached the boss
        wait=round(_now() - since, 1) if since is not None else 0,  # seconds the boss waited for them
    )


def _on_boss_defeated(boss_type=None, **_fields):
    start = _game.pop('boss_start', None)
    event(
        'boss_defeated',
        boss=boss_type,
        level=int(state.game.level),
        seconds=round(_now() - start, 1) if start is not None else None,
        lives=int(state.game.lives),
    )


def subscribe():
    from src.engine import events

    handlers = {
        'level_up': _on_level_up,
        'gear_changed': _on_gear,
        'swap': lambda **_f: _count('swaps'),
        'loot_dropped': _on_loot_dropped,
        'loot_collected': _on_loot_collected,
        'loot_expired': _on_loot_expired,
        'bird_hatched': _on_bird_hatched,
        'bird_lost': _on_bird_lost,
        'bat_killed': _on_bat_killed,
        'bat_hit': _on_bat_hit,
        'bat_ability': lambda **_f: _count('bat_abilities'),
        'boss_waiting': _on_boss_waiting,
        'power_fired': lambda **_f: _count('powers'),
        'choice_made': _on_choice_made,
        'choice_rerolled': lambda **_f: _count('rerolls'),
        'boss_spawned': _on_boss_spawned,
        'boss_defeated': _on_boss_defeated,
    }
    for name, handler in handlers.items():
        events.on(name, handler)


def tutorial_skipped(tip_id):
    event('tutorial_skipped', tip=tip_id)
