"""CO-OP: two players, two cursors, one flock.

The second player's keys reach the game prefixed ``2:`` (``2:UP``, ``2:LEFT``...): from a
second gamepad or the keyboard's second set on one machine, or from the guest over the
network (src/services/coop_net.py). They are recorded like the first player's, so a co-op
game replays (and is verified) exactly.

A ``2:`` key runs the very same actions as a first player's key, with the second player's
cursor in place of the first's (``as_player``): UP acts on the bird in *that* cursor's lane
when it is applied (bounce, power, or nothing), swaps resolve in the order they come.
Who picks an egg's cards: the player who touched (bounced or swapped) the bird that took the
egg last; pacts and the merchant: the first player. Pause, from either, is for both.
"""

from contextlib import contextmanager

from src.core import constants, state

PREFIX = '2:'
# The keyboard's second set on one machine (the first plays with the arrows and SPACE)
KEYBOARD_P2 = {'j': 'LEFT', 'l': 'RIGHT', 'i': 'UP', 'k': 'SPACE', 'o': 'ENTER'}  # O takes a card
KEYBOARD_P2.update({k.upper(): v for k, v in KEYBOARD_P2.items()})


def active():
    return bool(getattr(state.coop, 'active', False))


def start(online=None, joining=False):
    """Make the game a co-op one (the second cursor on the other side). From its start it is
    ranked on the CO-OP leaderboards; ``joining`` a game under way, it is ranked nowhere."""
    state.coop.active = True
    state.coop.online = online
    state.coop.p2.lane = max(0, constants.layout.num_lanes - 3)
    state.game.ranked = None if joining else 'coop'


def add_local_player():
    """Pause menu > ADD PLAYER 2: a second cursor on this machine, from now on (no leaderboard)."""
    from src.engine.actions import handle_pause
    from src.engine.notifications import notify

    start(joining=True)
    state.ui.menu_stack = []
    handle_pause()  # back to the game
    notify('Player 2 joined: a 2nd pad or J L I K O. No leaderboard for this game.', title='CO-OP:')


def local_keys(keys):
    """On one machine, the keyboard's second set (J L I K) is the second player's."""
    if not active() or state.coop.online or state.game.paused or state.ui.show_title:
        return keys
    return [f'{PREFIX}{KEYBOARD_P2[k]}' if k in KEYBOARD_P2 else k for k in keys]


def second_player_leaves():
    """The second player chose MAIN MENU: out of the game, which goes on for the first alone
    (a key like any other: both games, and the replays, do it on the same frame)."""
    from src.engine.notifications import notify

    state.coop.active = False
    state.coop.p2.selected_lane = None
    state.game.ranked = None  # the players changed: no leaderboard
    state.game.paused = False
    state.ui.menu_stack = []
    notify('Player 2 left: the game goes on.', title='CO-OP:')


def split(key):
    """(player, key): '2:UP' -> (2, 'UP'); any other key -> (1, key)."""
    if isinstance(key, str) and key.startswith(PREFIX):
        return 2, key[len(PREFIX) :]
    return 1, key


@contextmanager
def as_player(number):
    """Run actions with ``number``'s cursor as state.player (and back)."""
    if number != 2:
        yield
        return
    one, two = state.player, state.coop.p2
    state.player = two
    try:
        yield
    finally:
        state.player = one


@contextmanager
def as_seen_here():
    """Drawing: everyone sees their own cursor as the first (the normal one) and the other's
    pink. On the guest's screen the two are swapped while the frame is drawn (only then)."""
    if not (active() and state.coop.online == 'guest'):
        yield
        return
    one, two = state.player, state.coop.p2
    state.player, state.coop.p2 = two, one
    try:
        yield
    finally:
        state.player, state.coop.p2 = one, two


def cursor(number):
    return state.coop.p2 if number == 2 else state.player


def touch(number, key):
    """Bounces and swaps mark the birds under the cursor as touched by ``number``."""
    bindings = state.settings.key_bindings
    if key not in (bindings.get('BOUNCE', 'UP'), bindings.get('SWAP', 'SPACE'), 'POWER'):
        return
    player = cursor(number)
    lanes = {player.lane}
    if player.selected_lane is not None:
        lanes.add(player.selected_lane)
    for i, lane in enumerate(state.birds.random_lanes):
        if lane in lanes and not state.birds.lost[i]:
            state.coop.last_touch[i] = number


def owner_of_choice(bird):
    """Who picks the cards an egg brought: who touched its bird last (first player otherwise)."""
    return state.coop.last_touch.get(bird, 1) if active() else 1


def _on_loot_collected(loot=None, bird=None, **_fields):
    if active() and '_egg' in str((loot or {}).get('type', '')):
        state.coop.egg_owners.append(owner_of_choice(bird))


def _on_choice_offered(offer=None, **_fields):
    """An egg's cards: picked by who took the egg; anything else (pacts, merchant): player 1."""
    if not active():
        return
    owners = state.coop.egg_owners
    state.coop.choice_owner = owners.pop(0) if (offer or {}).get('kind') == 'egg' and owners else 1


def keys_for_choice(number):
    """May player ``number`` pick on the choice on screen?"""
    return not active() or state.coop.choice_owner == number


def subscribe():
    from src.engine import events

    events.on('loot_collected', _on_loot_collected)
    events.on('choice_offered', _on_choice_offered)
