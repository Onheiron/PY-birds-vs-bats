"""Timed effects: power-ups, bird states, spells and enemy debuffs."""

import math

from src.core import constants, state
from src.engine import clock, events, stats, synergies
from src.engine.birds import check_pending_transforms
from src.engine.notifications import notify
from src.entities.sprites import CLOCKWORK, PATCHWORK, PURPLE, RAINBOW, RED


def update_powerup_timers():
    """Update all powerup timers."""
    now = clock.now()
    if state.powerups.wide_cursor_active:
        if now >= state.powerups.wide_cursor_until:
            state.powerups.wide_cursor_active = False
            state.powerups.wide_cursor_lanes = 1

    if state.powerups.tailwind_active:
        if now >= state.powerups.tailwind_until:
            state.powerups.tailwind_active = False
            state.powerups.tailwind_up_bonus = 0
            state.powerups.tailwind_down_penalty = 0

    if state.powerups.timelapse_active:
        # Use real time instead of frame count
        if clock.now() >= state.powerups.timelapse_end_time:
            state.powerups.timelapse_active = False
            state.powerups.timelapse_slowdown = 1.0


def update_special_bird_states():
    """Update special bird state timers (speed boosts, scared, stealth, etc.)."""
    # Speed boosts (Blue sprint: +end time) and slows (Yellow: -end time), in game time.
    # A power is one per ascent: the end of a sprint does not give the Blue its power back
    now = clock.now()
    for bird_idx in list(state.special.speed_boosts.keys()):
        if abs(state.special.speed_boosts[bird_idx]) <= now:
            del state.special.speed_boosts[bird_idx]

    # Scared birds
    for bird_idx in list(state.special.scared_birds.keys()):
        state.special.scared_birds[bird_idx] -= 1
        if state.special.scared_birds[bird_idx] <= 0:
            del state.special.scared_birds[bird_idx]

    # Stunned birds (from obstacle collision or flower)
    now = clock.now()
    for bird_idx in list(state.special.stunned_birds.keys()):
        stun_info = state.special.stunned_birds[bird_idx]
        if isinstance(stun_info, dict):
            # Time-based stun (from flower)
            if now >= stun_info.get('end_time', 0):
                del state.special.stunned_birds[bird_idx]
        else:
            # Frame-based stun (from obstacle collision)
            state.special.stunned_birds[bird_idx] -= 1
            if state.special.stunned_birds[bird_idx] <= 0:
                del state.special.stunned_birds[bird_idx]

    # Dive fall boosts (from diver bats)
    for bird_idx in list(state.special.dive_fall_boosts.keys()):
        boost_info = state.special.dive_fall_boosts[bird_idx]
        boost_info['frames'] -= 1
        if boost_info['frames'] <= 0:
            del state.special.dive_fall_boosts[bird_idx]

    # Stealth timers
    for bird_idx in list(state.special.stealth_timers.keys()):
        state.special.stealth_timers[bird_idx] -= 1
        if state.special.stealth_timers[bird_idx] <= 0:
            del state.special.stealth_timers[bird_idx]
            if bird_idx in state.special.stealth_prev_speeds:
                state.birds.speeds[bird_idx] = state.special.stealth_prev_speeds.pop(bird_idx)

    # Purple just-fired protection
    for i in range(constants.layout.num_balls):
        if state.special.purple_just_fired_frames[i] > 0:
            state.special.purple_just_fired_frames[i] -= 1

    # Poisoned birds - check death timer
    now = clock.now()
    for bird_idx in list(state.special.poisoned_birds.keys()):
        poison_info = state.special.poisoned_birds[bird_idx]
        death_time = poison_info.get('death_time', 0)
        if now >= death_time:
            # Bird dies from poison!
            if not state.birds.lost[bird_idx]:
                dead_color = state.birds.colors[bird_idx]
                state.birds.lost[bird_idx] = True
                state.birds.y[bird_idx] = constants.layout.height - 1
                state.game.lives -= 1
                events.emit('bird_lost', bird=bird_idx, color=dead_color, cause='poison')
                notify('A bird died of poison', title='Lost!')
                # Check if a pending bird can now transform

                check_pending_transforms(dead_color)
                if state.game.lives <= 0:
                    state.game.game_over = True
            # Remove from poisoned dict
            del state.special.poisoned_birds[bird_idx]

    # Bleeding birds - check if bleed expired (bird survives if timer runs out)
    for bird_idx in list(state.special.bleeding_birds.keys()):
        bleed_info = state.special.bleeding_birds[bird_idx]
        end_time = bleed_info.get('end_time', 0)
        if now >= end_time:
            # Bleed expired - bird survives! (an elite plague's bleed turns to poison now)
            del state.special.bleeding_birds[bird_idx]
            if bleed_info.get('then_plague') and not state.birds.lost[bird_idx]:
                from src.engine.logic import bat_abilities

                bat_abilities.infect(bird_idx, source=bleed_info['then_plague'])

    # ROCK boost cleanup - restore original speed when expired
    for bird_idx in list(state.special.rock_boosted.keys()):
        if now >= state.special.rock_boosted[bird_idx]:
            del state.special.rock_boosted[bird_idx]
            # Restore original speed
            if bird_idx in state.special.rock_prev_speeds:
                state.birds.speeds[bird_idx] = state.special.rock_prev_speeds.pop(bird_idx)

    # FROSTY boost cleanup
    for bird_idx in list(state.special.frosty_boosted.keys()):
        if now >= state.special.frosty_boosted[bird_idx]:
            del state.special.frosty_boosted[bird_idx]

    # POISON boost cleanup
    for bird_idx in list(state.special.poison_boosted.keys()):
        if now >= state.special.poison_boosted[bird_idx]:
            del state.special.poison_boosted[bird_idx]

    # BERSERK boost cleanup
    for bird_idx in list(state.special.berserk_boosted.keys()):
        if now >= state.special.berserk_boosted[bird_idx]:
            del state.special.berserk_boosted[bird_idx]

    # Clockwork charge decay
    decay_seconds = getattr(constants.clockwork, 'decay_seconds', 30.0)
    for i in range(constants.layout.num_balls):
        if state.birds.colors[i] != CLOCKWORK or state.birds.lost[i]:
            continue

        charge = state.special.clockwork_charge.get(i)
        if charge is None:
            charge = constants.clockwork.initial_charge
            state.special.clockwork_charge[i] = charge
            state.special.clockwork_last_decay[i] = now

        last_decay = state.special.clockwork_last_decay.get(i, now)

        # Decay one charge level every decay_seconds
        if charge > 0 and now - last_decay >= decay_seconds:
            state.special.clockwork_charge[i] = charge - 1
            state.special.clockwork_last_decay[i] = now

    # RAINBOW charge decay and death
    decay_per_second = getattr(constants.rainbow, 'decay_per_second', 5)
    for i in range(constants.layout.num_balls):
        if state.birds.colors[i] != RAINBOW or state.birds.lost[i]:
            continue

        charge = state.special.rainbow_charge.get(i)
        if charge is None:
            max_charge = getattr(constants.rainbow, 'max_charge', 100)
            charge = max_charge
            state.special.rainbow_charge[i] = charge
            state.special.rainbow_last_decay[i] = now

        last_decay = state.special.rainbow_last_decay.get(i, now)

        # Decay charge every second
        if now - last_decay >= 1.0:
            elapsed = now - last_decay
            decay_amount = int(elapsed * decay_per_second)
            state.special.rainbow_charge[i] = max(0, charge - decay_amount)
            state.special.rainbow_last_decay[i] = now

            # Check if charge depleted - RAINBOW dies immediately
            if state.special.rainbow_charge[i] <= 0:
                dead_color = state.birds.colors[i]
                state.birds.lost[i] = True
                state.birds.y[i] = constants.layout.height - 1  # Show X at bottom
                state.birds.per_bird_xp[i] = 0
                state.game.lives -= 1
                events.emit('bird_lost', bird=i, color=dead_color, cause='rainbow')
                # Check pending transforms

                check_pending_transforms(dead_color)
                if state.game.lives <= 0:
                    state.game.game_over = True


def update_spell_effects():
    """Update spell effects from spellcaster bats."""
    now = clock.now()

    # Update silenced lanes (remove expired)
    for lane in list(state.spells.silenced_lanes.keys()):
        if now >= state.spells.silenced_lanes[lane]['end_time']:
            del state.spells.silenced_lanes[lane]

    # Update repugnant wind lanes (remove expired)
    for lane in list(state.spells.repugnant_wind_lanes.keys()):
        if now >= state.spells.repugnant_wind_lanes[lane]['end_time']:
            del state.spells.repugnant_wind_lanes[lane]

    # Process pending exile swaps
    for exile in state.spells.pending_exiles[:]:
        if now >= exile['swap_time']:
            _execute_exile_swap(exile)
            state.spells.pending_exiles.remove(exile)


def _execute_exile_swap(exile):
    """Execute an exile swap between birds."""
    bird_a_idx = exile['bird_a_idx']
    bird_b_idx = exile['bird_b_idx']
    empty_lane = exile.get('empty_lane')

    # Validate bird A still exists
    if state.birds.lost[bird_a_idx]:
        return

    if empty_lane is not None:
        # Swap bird A with the empty slot that owns that lane, so every lane keeps one slot
        owner = next(
            (
                j
                for j in range(constants.layout.num_balls)
                if j != bird_a_idx and state.birds.random_lanes[j] == empty_lane
            ),
            None,
        )
        old_lane = state.birds.random_lanes[bird_a_idx]
        state.birds.random_lanes[bird_a_idx] = empty_lane
        state.birds.home_lanes[bird_a_idx] = empty_lane
        state.birds.cols[bird_a_idx] = constants.layout.lane_positions[empty_lane]
        if owner is not None:
            state.birds.random_lanes[owner] = old_lane
            state.birds.home_lanes[owner] = old_lane
            state.birds.cols[owner] = constants.layout.lane_positions[old_lane]
    elif bird_b_idx is not None and not state.birds.lost[bird_b_idx]:
        # Swap lanes between bird A and bird B
        lane_a = state.birds.random_lanes[bird_a_idx]
        lane_b = state.birds.random_lanes[bird_b_idx]

        state.birds.random_lanes[bird_a_idx] = lane_b
        state.birds.random_lanes[bird_b_idx] = lane_a
        # Home lanes too: a later swap puts birds back in their home lane, and two
        # birds would end up in one lane
        home_a, home_b = state.birds.home_lanes[bird_a_idx], state.birds.home_lanes[bird_b_idx]
        state.birds.home_lanes[bird_a_idx], state.birds.home_lanes[bird_b_idx] = home_b, home_a
        state.birds.cols[bird_a_idx] = constants.layout.lane_positions[lane_b]
        state.birds.cols[bird_b_idx] = constants.layout.lane_positions[lane_a]


def update_purple_charging():
    """Update purple bird charging state machine.

    Purple charges ONLY while UP is held. Releases when UP is released.
    Damage: <1s = 1, <2s = 4, <3s = 16, 3s (auto) = 64

    We detect "UP released" by checking time since last UP input.
    Terminal key repeat: first repeat after ~500ms, then every ~30ms.
    So if no UP for 0.6s, user definitely released the key.
    """
    # Seconds without UP to consider it "released"
    # Must be > terminal key repeat initial delay (~500ms)
    RELEASE_THRESHOLD_SECS = 0.6

    now = clock.now()

    for b in range(constants.layout.num_balls):
        ps = state.special.purple_state[b]

        if ps == 1:  # Primed - waiting for hold confirmation
            # Transition to charging state, record start TIME
            if not state.birds.lost[b] and state.birds.vy[b] == -1:
                state.special.purple_state[b] = 2
                state.special.purple_charge_started_frame[b] = now  # Using as timestamp now
                state.special.purple_hold_time[b] = now

        elif ps == 2:  # Charging - only while UP is held
            charge_start_time = state.special.purple_charge_started_frame[b]
            charge_seconds = now - charge_start_time
            # UP held on its own lane: an UP elsewhere (bouncing other birds) does not count
            time_since_up = now - state.special.purple_hold_time[b]

            # Auto-fire at 3 seconds (max charge)
            if charge_seconds >= 3:
                _fire_purple_projectile(b, 3)
            # Release shot when UP hasn't been pressed for too long
            elif time_since_up >= RELEASE_THRESHOLD_SECS:
                _fire_purple_projectile(b, charge_seconds)


def fire_purple(bird_idx):
    """Fire a charging Purple now (UP released), with the charge it has."""
    if state.special.purple_state[bird_idx] == 2:
        _fire_purple_projectile(bird_idx, clock.now() - state.special.purple_charge_started_frame[bird_idx])


def _purple_neighbours(bird_idx):
    """Reds, Purples and Patchworks beside a Purple (either way they fly)."""
    lane = state.birds.random_lanes[bird_idx]
    count = 0
    for j, other in enumerate(state.birds.random_lanes):
        if j != bird_idx and abs(other - lane) == 1 and not state.birds.lost[j]:
            if state.birds.colors[j] in (RED, PURPLE, PATCHWORK):
                count += 1
    return count


def _fire_purple_projectile(bird_idx, charge_seconds):
    """Fire a Purple's charged shot: floor(P × S^(T + 1)).

    T: seconds charged (up to power_damage.purple_max_seconds); P: the Purple's damage
    stat and the cards' damage bonus, × power potency; S: purple_growth, + purple_per_neighbour
    for every Red, Purple or Patchwork beside it. A shot of full charge (it fired by itself)
    knocks the bat it hits back up purple_knockback rows.
    """
    section = getattr(constants, 'power_damage', None)
    max_seconds = getattr(section, 'purple_max_seconds', 3.0)
    seconds = max(0.0, min(max_seconds, charge_seconds))
    neighbours = _purple_neighbours(bird_idx)
    growth = getattr(section, 'purple_growth', 1.5) + getattr(section, 'purple_per_neighbour', 0.75) * neighbours
    power = (stats.bird(bird_idx, 'damage') + stats.bird(bird_idx, 'damage_bonus')) * stats.bird(
        bird_idx, 'power_potency'
    )
    damage = max(1, math.floor(power * growth ** (seconds + 1)))
    full = seconds >= max_seconds
    events.emit('shot_fired', bird=bird_idx, kind='PURPLE', bonus=min(3, int(seconds)))
    lane = state.birds.random_lanes[bird_idx]

    state.special.red_projectiles.append(
        {
            'x_pos': constants.layout.lane_positions[lane],
            'y_pos': state.birds.y[bird_idx],
            'lane': lane,
            'damage': damage,
            'powered': neighbours > 0,
            'owner': bird_idx,
            'speed': 4,
            'color': PURPLE,
            'afflict': synergies.shot_afflictions(bird_idx),
            'armor_ignore': getattr(section, 'purple_armor_ignore', 0.5),
            'knockback': getattr(section, 'purple_knockback', 2) if full else 0,
        }
    )

    state.special.purple_just_fired_frames[bird_idx] = 3
    state.special.purple_state[bird_idx] = 0
    state.special.purple_charge_started_frame[bird_idx] = 0
    state.special.purple_primed_frame[bird_idx] = 0
