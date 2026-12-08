"""Birds and their status indicators."""

import math
import random

from src.core import constants, state
from src.engine import clock, winter
from src.entities.sprites import (
    BIRD_DOWN_1,
    BIRD_DOWN_2,
    BIRD_UP_1,
    BIRD_UP_2,
    BLUE,
    CLOCKWORK,
    CYAN,
    DARK_GRAY,
    DINOSAUR,
    DINOSAUR_DOWN_1,
    DINOSAUR_DOWN_2,
    DINOSAUR_UP_1,
    DINOSAUR_UP_2,
    GLITCH,
    GREEN,
    PATCHWORK,
    PURPLE,
    RAINBOW,
    RED,
    STEALTH,
    TWISTER,
    WHITE,
    YELLOW,
    ZOMBIE,
)
from src.ui.colors import apply_bold, get_render_color
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT

# Rainbow: colour changes per second (the whole bird at once)
RAINBOW_STEPS_PER_SECOND = 6

# The Christmas challenge (src/engine/winter.py): Santa (a RED), the Reindeer (a YELLOW), the
# Elf (a BLUE). Wing characters and the beak (' or .)
WINGS = ('<', '>', '/', '\\', '_')
BEAK = ("'", '.')
SANTA_RED = '\033[38;5;196m'
SNOW_WHITE = '\033[38;5;231m'
REINDEER_BROWN = '\033[38;5;130m'
REINDEER_NOSE = '\033[38;5;196m'
ELF_GREEN = '\033[38;5;34m'


def christmas_color(color, char, power_used):
    """The colour of one character of a seasonal bird, None for any other bird."""
    if color == RED:  # Santa: red, white wings and beak
        return SNOW_WHITE if char in WINGS or char in BEAK else SANTA_RED
    if color == YELLOW:  # the Reindeer: all brown, the beak bright red while its power is on
        return REINDEER_NOSE if power_used and char in BEAK else REINDEER_BROWN
    if color == BLUE:  # the Elf: green, white wings
        return SNOW_WHITE if char in WINGS else ELF_GREEN
    return None


# Glitch: frames it borrows halves from (wings open / closed, up / down)
GLITCH_UP = (BIRD_UP_1, BIRD_UP_2)
GLITCH_DOWN = (BIRD_DOWN_1, BIRD_DOWN_2)


def _glitch(i, sprite, rising):
    """A glitched sprite for Glitch bird ``i`` this instant.

    Only pieces of its real frames: the left wing from one frame and the right
    wing from another (one open, one closed), now and then the frames of the
    other direction (it looks upside down). Changes a few times a second;
    about one moment in four it shows clean. Uses its own random generator:
    drawing never touches the game's random numbers.
    """
    rng = random.Random(i * 7919 + int(clock.now() * 8))
    if rng.random() < 0.25:
        return sprite
    frames = GLITCH_UP if rising else GLITCH_DOWN
    if rng.random() < 0.25:
        frames = GLITCH_DOWN if rising else GLITCH_UP  # flipped
    left, right = rng.choice(frames), rng.choice(frames)
    if left is right:
        right = frames[1] if left is frames[0] else frames[0]
    if rng.random() < 0.5:
        left, right = right, left
    return [left[line][0] + left[line][1] + right[line][2] for line in range(2)]


# Intangible Stealth: white, greys down to black, a moment unseen (None), and back
STEALTH_FADE = (
    ['\033[38;5;255m', '\033[38;5;252m', '\033[38;5;249m', '\033[38;5;246m', '\033[38;5;243m']
    + ['\033[38;5;240m', '\033[38;5;237m', '\033[38;5;235m', None, None, None, None]
    + ['\033[38;5;235m', '\033[38;5;237m', '\033[38;5;240m', '\033[38;5;243m']
    + ['\033[38;5;246m', '\033[38;5;249m', '\033[38;5;252m']
)

# Flash colours of afflicted birds (the indicator above them uses the same)
POISONED_COLOR = '\033[38;5;46m'
BLEEDING_COLOR = '\033[38;5;196m'


def draw_bird_status_indicators(fb):
    """Render status indicators (stunned/frozen/poisoned/bleeding) above affected birds.

    Drawn every frame, after the birds: flowers in the Dark Swamp poison,
    bleed, freeze and stun birds outside the boss fights too.
    """

    now = clock.now()

    # Birds knocked down (armored elites, peaks, blasts, dives): a trail above them
    for bird_idx, boost in state.special.dive_fall_boosts.items():
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx] and boost.get('frames', 0) > 0:
            y = state.birds.y[bird_idx] - 1
            if 0 <= y < constants.layout.height:
                fb.put(GAME_X_OFFSET + state.birds.cols[bird_idx], y + HEADER_HEIGHT, '¦', DARK_GRAY)

    # Zombie birds: a z above the head
    for bird_idx in state.special.zombies:
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx]:
            y = state.birds.y[bird_idx] - 1
            if 0 <= y < constants.layout.height:
                fb.put(GAME_X_OFFSET + state.birds.cols[bird_idx], y + HEADER_HEIGHT, 'z', ZOMBIE)

    # Stunned birds get a lightning indicator with countdown
    for bird_idx in state.special.stunned_birds:
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx]:
            stun_info = state.special.stunned_birds[bird_idx]
            # Only show for time-based stuns (from flowers)
            if isinstance(stun_info, dict) and stun_info.get('type') == 'flower':
                bird_x = state.birds.cols[bird_idx]
                bird_y = state.birds.y[bird_idx]
                end_time = stun_info.get('end_time', now)
                # Use ceil so counter never shows 0 until actually expired
                remaining_secs = max(1, math.ceil(end_time - now)) if end_time > now else 0

                # Show stun indicator above bird
                if 0 <= bird_y - 1 < constants.layout.height and 0 <= bird_x < constants.layout.width:
                    # Use * instead of ⚡ (unicode width issues) + digit
                    indicator = f"*{remaining_secs}"
                    stun_color = "\033[1;33m"  # Bright yellow
                    start = bird_x - len(indicator) // 2  # centred over the bird
                    for i, c in enumerate(indicator):
                        if 0 <= start + i < constants.layout.width:
                            fb.put(GAME_X_OFFSET + start + i, bird_y - 1 + HEADER_HEIGHT, c, stun_color)

    # Frozen birds get a snowflake indicator
    for bird_idx in state.special.frozen_birds:
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx]:
            bird_x = state.birds.cols[bird_idx]
            bird_y = state.birds.y[bird_idx]
            frozen_info = state.special.frozen_birds[bird_idx]
            remaining = frozen_info.get('thaw_attempts_needed', 3) - frozen_info.get('thaw_attempts_done', 0)

            # Show frozen indicator above bird
            if 0 <= bird_y - 1 < constants.layout.height and 0 <= bird_x < constants.layout.width:
                # Show remaining thaw attempts as number
                indicator = f"❄{remaining}"
                ice_color = "\033[1;36m"  # Bright cyan
                start = bird_x - len(indicator) // 2  # centred over the bird
                for i, c in enumerate(indicator):
                    if 0 <= start + i < constants.layout.width:
                        fb.put(GAME_X_OFFSET + start + i, bird_y - 1 + HEADER_HEIGHT, c, ice_color)

    # Poisoned birds get a skull indicator with countdown
    for bird_idx in state.special.poisoned_birds:
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx]:
            bird_x = state.birds.cols[bird_idx]
            bird_y = state.birds.y[bird_idx]
            poison_info = state.special.poisoned_birds[bird_idx]
            death_time = poison_info.get('death_time', now)
            # Use ceil so counter never shows 0 until actually expired
            remaining_secs = max(1, math.ceil(death_time - now)) if death_time > now else 0
            cure_remaining = poison_info.get('cure_attempts_needed', 3) - poison_info.get('cure_attempts_done', 0)

            # Show poison indicator above bird (skull + time until death / presses to heal)
            if 0 <= bird_y - 1 < constants.layout.height and 0 <= bird_x < constants.layout.width:
                # The plague has its own sign (¤); flower poison a skull
                sign = '¤' if poison_info.get('plague') else '☠'
                indicator = f"{sign}{remaining_secs}s♥{cure_remaining}"
                poison_color = "\033[1;32m"  # Bright green (poison)
                start = bird_x - len(indicator) // 2  # centred over the bird
                for i, c in enumerate(indicator):
                    if 0 <= start + i < constants.layout.width:
                        fb.put(GAME_X_OFFSET + start + i, bird_y - 1 + HEADER_HEIGHT, c, poison_color)

    # Bleeding birds get a blood drop indicator with countdown (DON'T PRESS UP!)
    for bird_idx in state.special.bleeding_birds:
        if bird_idx < constants.layout.num_balls and not state.birds.lost[bird_idx]:
            bird_x = state.birds.cols[bird_idx]
            bird_y = state.birds.y[bird_idx]
            bleed_info = state.special.bleeding_birds[bird_idx]
            end_time = bleed_info.get('end_time', now)
            # Use ceil so counter never shows 0 until actually expired
            remaining_secs = max(1, math.ceil(end_time - now)) if end_time > now else 0
            # Get remaining lives (UP presses before death)
            lives_remaining = bleed_info.get('lives_needed', 3) - bleed_info.get('lives_lost', 0)

            # Show bleed indicator above bird (time + lives remaining)
            if 0 <= bird_y - 1 < constants.layout.height and 0 <= bird_x < constants.layout.width:
                indicator = f"!{remaining_secs}s♥{lives_remaining}"
                bleed_color = "\033[1;31m"  # Bright red (blood)
                start = bird_x - len(indicator) // 2  # centred over the bird
                for i, c in enumerate(indicator):
                    if 0 <= start + i < constants.layout.width:
                        fb.put(GAME_X_OFFSET + start + i, bird_y - 1 + HEADER_HEIGHT, c, bleed_color)


def draw_birds(fb):
    """Render birds to framebuffer."""
    for i in range(constants.layout.num_balls):
        if state.birds.lost[i]:
            # X sul pavimento viene disegnata in draw_floor_and_cursor
            continue

        y_pos = state.birds.y[i]
        if y_pos < 0 or y_pos >= constants.layout.height:
            continue

        # Get dynamic color for accessibility mode support
        bird_color = get_render_color(state.birds.colors[i])
        x_pos = state.birds.cols[i]

        # Check if bird is frozen or stunned (no animation)
        is_frozen = i in state.special.frozen_birds
        is_stunned = i in state.special.stunned_birds

        # Choose sprite based on direction and animation frame
        is_dinosaur = state.birds.colors[i] == DINOSAUR
        if is_frozen or is_stunned:
            # Frozen/stunned birds don't animate - use static sprite based on direction
            if state.birds.vy[i] == -1:
                sprite = DINOSAUR_UP_1 if is_dinosaur else BIRD_UP_1
            else:
                sprite = DINOSAUR_DOWN_1 if is_dinosaur else BIRD_DOWN_1
        else:
            # Normal animation
            if state.birds.vy[i] == -1:  # Moving up
                if is_dinosaur:
                    sprite = DINOSAUR_UP_1 if (state.game.frame_count // 3) % 2 == 0 else DINOSAUR_UP_2
                else:
                    sprite = BIRD_UP_1 if (state.game.frame_count // 3) % 2 == 0 else BIRD_UP_2
            else:  # Moving down or stationary
                if is_dinosaur:
                    sprite = DINOSAUR_DOWN_1 if (state.game.frame_count // 3) % 2 == 0 else DINOSAUR_DOWN_2
                else:
                    sprite = BIRD_DOWN_1 if (state.game.frame_count // 3) % 2 == 0 else BIRD_DOWN_2

        # Special handling for different bird types
        if is_frozen:
            # Frozen birds turn light blue (cyan)
            bird_color = '\033[1;96m'  # Bright cyan (light blue)
        elif state.birds.colors[i] == STEALTH:
            tangible = i in state.special.stealth_timers and state.special.stealth_timers.get(i, 0) > 0
            if tangible:
                bird_color = get_render_color(WHITE)
            else:
                # Intangible: a smooth fade out to nothing and back in
                bird_color = STEALTH_FADE[(state.game.frame_count // 2) % len(STEALTH_FADE)]
                if bird_color is None:
                    continue  # fully faded: not drawn
        elif state.birds.colors[i] == BLUE and state.birds.power_used[i]:
            bird_color = get_render_color(CYAN)

        # Poisoned birds flash green and bleeding ones red, whatever their kind
        afflicted = i in state.special.poisoned_birds or i in state.special.bleeding_birds
        flash = afflicted and not is_frozen and (state.game.frame_count // 4) % 2 == 0
        if flash:
            bird_color = POISONED_COLOR if i in state.special.poisoned_birds else BLEEDING_COLOR

        # Apply bold modifier for foreground game elements
        bird_color = apply_bold(bird_color)

        # Glitch: most of the time its wings come from different frames
        if state.birds.colors[i] == GLITCH and not is_frozen and not flash:
            sprite = _glitch(i, sprite, state.birds.vy[i] == -1)

        # Patchwork uses multicolor rendering (fixed colors by position)
        is_patchwork = state.birds.colors[i] == PATCHWORK and not is_frozen and not flash
        # Fixed color pattern: left=YELLOW, center=RED, right=BLUE
        patchwork_colors = [YELLOW, RED, BLUE]

        # Clockwork uses special beak coloring based on charge
        is_clockwork = state.birds.colors[i] == CLOCKWORK and not is_frozen and not flash
        clockwork_charge = state.special.clockwork_charge.get(i, 2) if is_clockwork else 0
        clockwork_blink = (state.game.frame_count // 5) % 2 == 0  # Blink every 5 frames

        # RAINBOW uses animated multicolor that fades based on charge
        is_rainbow = state.birds.colors[i] == RAINBOW and not is_frozen and not flash
        # Bright vivid rainbow colors (256-color ANSI)
        rainbow_colors = [
            '\033[38;5;196m',  # Bright red
            '\033[38;5;208m',  # Bright orange
            '\033[38;5;226m',  # Bright yellow
            '\033[38;5;46m',  # Bright green
            '\033[38;5;51m',  # Bright cyan
            '\033[38;5;21m',  # Bright blue
            '\033[38;5;201m',  # Bright magenta/pink
        ]
        rainbow_charge = state.special.rainbow_charge.get(i, 100) if is_rainbow else 100
        # Fade factor: at 100% charge = full brightness, at 0% = very dim
        rainbow_brightness = max(0.2, rainbow_charge / 100.0)

        # TWISTER uses gray body with cyan wings
        is_twister = state.birds.colors[i] == TWISTER and not is_frozen and not flash
        seasonal = winter.active() and not is_frozen and not flash

        # Render bird sprite
        for line_idx, line in enumerate(sprite):
            by = y_pos + line_idx
            if 0 <= by < constants.layout.height:
                x_off = len(line) // 2
                for ci, char in enumerate(line):
                    if char != ' ':
                        festive = seasonal and christmas_color(state.birds.colors[i], char, state.birds.power_used[i])
                        if festive:
                            char_color = apply_bold(festive)
                        elif is_patchwork:
                            # Color based on horizontal position only (stable across frames)
                            char_color = apply_bold(patchwork_colors[ci % 3])
                        elif is_clockwork and char in ("'", "."):
                            # Clockwork beak (. when up, ' when down) - shows charge status
                            if clockwork_charge == 0:
                                # Empty: red blinking
                                char_color = apply_bold(RED if clockwork_blink else DARK_GRAY)
                            elif clockwork_charge < 3:
                                # Discharging: yellow blinking
                                char_color = apply_bold(YELLOW if clockwork_blink else CLOCKWORK)
                            else:
                                # Full: green blinking
                                char_color = apply_bold(GREEN if clockwork_blink else CLOCKWORK)
                        elif is_rainbow:
                            # The whole bird changes colour over time (fading with its charge)
                            color_idx = (int(clock.now() * RAINBOW_STEPS_PER_SECOND) + i) % len(rainbow_colors)
                            base_color = apply_bold(rainbow_colors[color_idx])
                            # Apply brightness fade based on charge
                            if rainbow_brightness < 0.3:
                                char_color = '\033[38;5;240m'  # Dark gray - dying
                            elif rainbow_brightness < 0.5:
                                char_color = '\033[38;5;245m'  # Medium gray - fading
                            else:
                                char_color = base_color  # Full vivid colors
                        elif is_twister:
                            # Gray body with cyan wings
                            if char in ('<', '>', '/', '\\', '_'):
                                char_color = apply_bold(CYAN)
                            else:
                                char_color = apply_bold(DARK_GRAY)
                        else:
                            char_color = bird_color
                        fb.put(GAME_X_OFFSET + x_pos - x_off + ci, by + HEADER_HEIGHT, char, char_color)

        # Purple bird charging orb
        if state.birds.colors[i] == PURPLE and state.special.purple_state[i] == 2:
            start_time = state.special.purple_charge_started_frame[i]  # Now stores timestamp
            elapsed_seconds = int(clock.now() - start_time)
            s = max(0, min(3, elapsed_seconds))
            sym = '⋅' if s <= 0 else ('•' if s == 1 else '●')
            orb_y = y_pos + 1
            if 0 <= orb_y < constants.layout.height:
                fb.put(GAME_X_OFFSET + x_pos, orb_y + HEADER_HEIGHT, sym, get_render_color(PURPLE))
