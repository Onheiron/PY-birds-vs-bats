"""Input dispatcher: routes each key to menus or gameplay actions."""

from src.core import state
from src.engine import actions, choices, menus
from src.engine.actions import (
    handle_bounce,
    handle_movement,
    handle_pause,
    handle_power,
    handle_swap,
    handle_xp_toggle,
)


def process_input(key):
    """Process a single key input and update game state (``2:``-keys: the second player's)."""
    if key is None:
        return
    from src.engine import coop

    number, key = coop.split(key)
    if number == 2 and not coop.active():
        return
    if number == 2 and key == 'LEAVE':  # the second player is gone (online: no news of them)
        coop.second_player_leaves()
        return
    if number == 2 and (state.ui.show_title or state.ui.tip is not None):
        return  # the title and the tips are the first player's (the pause menu is both's)
    if state.choice.active is not None and not coop.keys_for_choice(number) and key not in ('P', 'p'):
        return  # the other player picks these cards
    coop.touch(number, key.upper() if isinstance(key, str) and len(key) == 1 else key)
    state.coop.acting = number  # who pressed it (MAIN MENU: the second player only leaves)
    with coop.as_player(number):
        _process(key)
    state.coop.acting = 1


def _process(key):
    # On the title screen every key belongs to the menu
    if state.ui.show_title:
        menus.handle_key(key)
        return

    # Get the swap key binding
    swap_key = state.settings.key_bindings.get('SWAP', 'SPACE')
    key_upper = key.upper() if isinstance(key, str) and len(key) == 1 else key

    # Detect swap key press (edge detection for any bound key)
    swap_pressed = key_upper == swap_key
    swap_just_pressed = swap_pressed and not state.player.last_space_state
    state.player.last_space_state = swap_pressed

    # While paused every key belongs to the pause menu
    if state.game.paused:
        menus.ensure_pause_root()
        menus.handle_key(key)
        return

    # A tutorial tip on screen: ENTER (X) goes on, S (B) skips the tutorial; P still pauses
    if state.ui.tip is not None:
        from src.engine import tutorial

        if key in ('P', 'p'):
            handle_pause()
        elif key == 'QUIT':
            state.game.quit_requested = True
            state.game.game_over = True
        else:
            tutorial.handle_key(key)
        return

    # While a choice is on screen (egg cards, pacts) keys pick an option; P still pauses
    if state.choice.active is not None:
        if key in ('P', 'p'):
            handle_pause()
        elif key == 'QUIT':
            state.game.quit_requested = True
            state.game.game_over = True
        else:
            choices.handle_key(key)
        return

    # Get key bindings
    bindings = state.settings.key_bindings

    # Handle keys using configurable bindings
    if swap_just_pressed:
        handle_swap()
    elif key in ('P', 'p'):
        handle_pause()
    elif key_upper == bindings.get('MOVE_LEFT'):
        handle_movement('LEFT')
    elif key_upper == bindings.get('MOVE_RIGHT'):
        handle_movement('RIGHT')
    elif key == 'UP_HOLD':  # UP still held (window, pads): a charging Purple keeps charging
        actions.hold_purples()
    elif key == 'UP_RELEASE':  # UP let go: a charging Purple fires now
        actions.release_purples()
    elif key in ('X', 'x'):
        handle_xp_toggle()
    elif key_upper == bindings.get('BOUNCE'):
        handle_bounce()
    elif key in ('POWER', 'DOWN'):
        handle_power()  # only with SETTINGS > CONTROLS > POWER BUTTON on X / DOWN
    elif key == 'ENTER':  # [Y] on a gamepad: the flock back in the chosen formation
        from src.engine import formation

        formation.auto()
    elif key == 'QUIT':
        state.game.quit_requested = True
        state.game.game_over = True
