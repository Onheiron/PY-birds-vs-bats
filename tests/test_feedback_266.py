"""Cards and tips ignore keys for a moment; the ceiling over the cursor is lit; jumpscares turn birds back."""

from src.core import constants, state
from src.engine import events
from src.engine.logic import mini_bats
from src.engine.loop import KeyGuard
from src.ui.framebuffer import FrameBuffer
from src.ui.layers import hud
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT, TOTAL_WIDTH
from tests.harness import Simulation


def test_keys_pressed_as_cards_come_up_are_dropped_for_a_moment():
    now = [100.0]
    guard = KeyGuard(clock=lambda: now[0])
    with Simulation(seed=1, key_rate=0):
        assert guard.filter(['SPACE']) == ['SPACE']  # nothing on screen: keys go through
        state.choice.active = {'kind': 'egg'}
        assert guard.filter(['s', 'ENTER', 'p', 'QUIT']) == ['p', 'QUIT']  # B mashed for a swap: not a skip
        now[0] += KeyGuard.GRACE_SECONDS / 2
        assert guard.filter(['s']) == []
        now[0] += KeyGuard.GRACE_SECONDS
        assert guard.filter(['s']) == ['s']
        state.choice.active = {'kind': 'pact'}  # another offer right after: wait again
        assert guard.filter(['ENTER']) == []
        state.choice.active = None
        state.ui.tip = {'id': 'bounce'}  # and a tutorial tip too
        assert guard.filter(['S']) == []
        state.ui.tip = None


def test_the_ceiling_over_the_cursor_is_lit():
    with Simulation(seed=1, key_rate=0):
        fb = FrameBuffer(TOTAL_WIDTH, constants.layout.height + 8)
        fb.put_string(0, HEADER_HEIGHT - 1, '=' * TOTAL_WIDTH)
        hud.draw_cursor_column(fb)
        x = GAME_X_OFFSET + constants.layout.lane_positions[state.player.lane] - 1
        assert fb.current[HEADER_HEIGHT - 1][x + 1] == ('=', hud.CURSOR_CEILING)
        assert fb.current[HEADER_HEIGHT - 1][x + 4] == ('=', '')


def test_a_jumpscare_scream_turns_the_rising_birds_near_it_back_and_shrieks():
    with Simulation(seed=1, key_rate=0):
        birds = state.birds
        lane = birds.random_lanes[0]
        bat = {'lane': lane, 'y_pos': 10, 'tier': 0}
        others = [i for i in range(constants.layout.num_balls) if abs(birds.random_lanes[i] - lane) > 2]
        far = others[0]
        birds.vy[0] = birds.vy[far] = -1
        birds.y[0] = birds.y[far] = 15
        heard = []

        def listen(**fields):
            heard.append(fields)

        events.on('jumpscare_scream', listen)
        try:
            mini_bats.activate_jumpscare_scary_face(bat)
        finally:
            events.off('jumpscare_scream', listen)
        assert birds.vy[0] == 1 and 0 in state.special.scared_birds
        assert birds.vy[far] == -1  # out of its lanes
        assert heard
