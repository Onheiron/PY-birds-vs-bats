"""ENDLESS: the six worlds over and over, tougher every time round.

A game started from TITLE > ENDLESS has ``state.game.mode == 'endless'``. When the flock
passes the end of the last level (its boss beaten), it starts again from the first world:
``state.game.loop`` goes up by one, the miles start again from 0, the score, the flock,
the cards and the pacts stay. From the second loop:

- bats and obstacles have ``endless.loop_hp`` more HP and ``loop_armor`` more armor a loop
  (an enemy layer, src/engine/enemy_stats.py), bosses the same HP and twice the armor;
- every level has ``loop_waves`` more bat waves a loop (src/engine/logic/waves.py);
- every world allows up to ``gear_cap`` (src/engine/progression.py).

Endless games have leaderboards of their own (online.board_id) and their recordings say so
(the verifier reads the mode from them).
"""

from src.core import constants, state
from src.engine import events


def active():
    return getattr(state.game, 'mode', 'normal') == 'endless'


def loop():
    return int(getattr(state.game, 'loop', 1)) if active() else 1


def _cfg(name, default):
    return getattr(getattr(constants, 'endless', None), name, default)


def extra_loops():
    """Loops after the first (0 on the first loop and outside ENDLESS)."""
    return max(0, loop() - 1)


def hp_mult():
    return 1 + float(_cfg('loop_hp', 0.25)) * extra_loops()


def armor_bonus():
    return float(_cfg('loop_armor', 3)) * extra_loops()


def extra_waves():
    return int(_cfg('loop_waves', 1)) * extra_loops()


def gear_cap(cap):
    """The world's gear cap, lifted from the second loop."""
    return max(cap, int(_cfg('gear_cap', 10))) if extra_loops() else cap


def enemy_layer():
    """The loop's layer over every new bat and obstacle (None on the first loop)."""
    if not extra_loops():
        return None
    return {'hp_mult': hp_mult(), 'armor': armor_bonus()}


def next_loop_if_due(last_milestone):
    """Past the end of the last level: round again from the first world. True if it did."""
    if not active() or state.game.miles < last_milestone:
        return False
    state.game.loop = loop() + 1
    state.game.miles -= last_milestone
    events.emit('endless_loop', loop=state.game.loop)
    from src.engine.notifications import notify

    notify(f'Loop {state.game.loop}: tougher bats, faster gears', title='ENDLESS')
    return True


def finale_due(last_milestone):
    """A normal game past the end of the sixth world: the ENDLESS / FINISH choice, once."""
    if active() or getattr(state.game, 'finale', False) or state.game.miles < last_milestone:
        return False
    state.game.finale = True
    state.game.miles = last_milestone  # the road waits for the choice
    from src.engine import choices

    choices.offer_finale()
    return True


def after_finale(choice):
    """ENDLESS: the result so far goes to the leaderboard (run_complete), then the loops begin.
    FINISH: the game ends here, won (the game over screen asks the name and sends it)."""
    from src.engine import meta

    meta.mark_won()  # either way, the six worlds were done
    if choice == 'endless':
        events.emit('run_complete')  # the session sends the game as it stands (src/engine/loop.py)
        state.game.mode = 'endless'
        state.game.loop = 1  # past the last milestone: loop 2 at the next tick
    else:
        state.game.won = True
        state.game.game_over = True


def start(difficulty):
    """A new ENDLESS game (the menu's NEW GAME, in the other mode)."""
    state.game.mode = 'endless'
    state.game.loop = 1
