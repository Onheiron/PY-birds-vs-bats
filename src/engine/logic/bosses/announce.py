"""What the player is told about a boss: its card in the right panel and its health bar.

- Coming (its waves dead, ``card_seconds`` or less before it): a card "Boss in Ns" with its name;
- arrived: "Boss!" with its name for ``card_seconds`` more;
- on the field: its health bar on the playfield's first row, under its ceiling (src/ui/layers/hud.py).
"""

from src.core import state
from src.engine import clock

NAMES = {'normal': 'Bat King', 'wind': 'Wind Boss', 'jelly': 'Jelly Boss', 'tree': 'Tree Boss', 'owl': 'Owl Boss'}
CARD_SECONDS = 4.0  # how long the "Boss!" card stays once it is on the field
WARN_SECONDS = 10.0  # how long before it the "Boss in Ns" card counts down

_seen = {'boss': None, 'since': 0.0}  # the boss on the field and when it was first seen


@state.on_new_game
def _new_game():
    _seen.update(boss=None, since=0.0)


def name(boss_type):
    return NAMES.get(boss_type, 'Boss')


def coming_type():
    """The type of the boss of the current level ('normal' for the basic one)."""
    from src.engine.logic.bosses import director

    special = director.special_boss_for_level(state.game.level)
    return special.boss_type if special is not None else 'normal'


def seconds_to_boss():
    """Seconds before the boss of this level comes at the current pace, or None (none to come,
    already here, or its waves still alive)."""
    from src.engine.logic import waves
    from src.engine.logic.bosses import director
    from src.engine.progression import get_mph_for_speed

    if state.enemies.boss_spawned or state.enemies.boss is not None or waves.remaining() > 0:
        return None
    point = director.boss_point()
    if point is None:
        return None
    miles_per_second = get_mph_for_speed(state.game.speed) / 3600.0
    if miles_per_second <= 0:
        return None
    return max(0.0, (point - state.game.miles) / miles_per_second)


def health():
    """(hp, max hp) of the boss on the field (the Tree's are its branches'), or None."""
    boss = state.enemies.boss
    if boss is None:
        return None
    if boss.get('boss_type') == 'tree':
        branches = boss.get('branches') or []
        return sum(max(0, b.get('hp', 0)) for b in branches), sum(b.get('max_hp', 0) for b in branches) or 1
    hp = max(0, boss.get('hp', 0))
    return hp, boss.get('max_hp', hp) or 1


def card():
    """The right panel card of the boss (None: nothing to say)."""
    boss = state.enemies.boss
    now = clock.now()
    if boss is not None:
        if _seen['boss'] is not boss:
            _seen['boss'], _seen['since'] = boss, now
        if now - _seen['since'] < CARD_SECONDS and boss.get('state') not in ('dying', 'dead'):
            return {'title': 'Boss!', 'text': name(boss.get('boss_type', 'normal'))}
        return None
    _seen['boss'] = None
    seconds = seconds_to_boss()
    if seconds is not None and seconds <= WARN_SECONDS:
        return {'title': f'Boss in {int(seconds) + 1}s', 'text': name(coming_type())}
    return None


def bar(width):
    """The health bar line of the boss on the field (``width`` columns), or None."""
    boss = state.enemies.boss
    life = health()
    if boss is None or life is None or boss.get('state') in ('dead',):
        return None
    hp, top = life
    from src import i18n

    label = f" {i18n.tr(name(boss.get('boss_type', 'normal'))).upper()} "
    numbers = f' {int(hp)}/{int(top)} '
    cells = max(4, width - i18n.width(label) - len(numbers))
    filled = round(cells * min(1.0, hp / top))
    return label, '█' * filled, '░' * (cells - filled), numbers


def reset():
    _seen['boss'] = None
