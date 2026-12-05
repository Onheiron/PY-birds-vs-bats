"""Special cursors (src/engine/cursors.py): unlocks, bans and what each one changes."""

from src.core import constants, state
from src.engine import cards, cursors, meta
from src.engine.birds import get_affected_lanes, scare_bird
from src.entities.bird_types import BirdType, get_bird_type_by_color, get_color_for_bird_type
from tests.harness import Simulation


def fresh(cursor='NORMAL'):
    state.meta.profile = meta.new_profile()
    state.game.meta_applied = False
    meta.start_run()
    state.game.cursor = cursor


def later(seconds):
    state.game.clock_offset -= seconds  # the game clock moves on


def test_a_plain_game_keeps_the_usual_rules():
    with Simulation(seed=1, key_rate=0):
        fresh()
        state.player.lane = 4
        assert get_affected_lanes() == [4]
        assert cursors.score_mult() == 1.0 and cursors.zone() is None
        assert 'tailwind' in cards._catalog() and 'wide_cursor' in cards._catalog()


def test_unlocks_follow_the_lifetime_counters_and_the_choice_starts_the_run():
    with Simulation(seed=1, key_rate=0):
        fresh()
        prof = state.meta.profile
        assert not cursors.unlocked('WIDE')
        prof['lifetime']['won'] = 1
        cursors.check()
        assert cursors.unlocked('WIDE') and not cursors.unlocked('GUST')
        prof['cursor'] = 'GUST'
        assert cursors.chosen() == 'NORMAL', 'still locked'
        prof['lifetime']['won'] = 3
        cursors.check()
        assert cursors.chosen() == 'GUST'
        # GUST bans the Twisters: a starting Twister is a Yellow
        prof['mastered'] = ['TWISTER']
        prof['formations'] = [[BirdType.TWISTER] + meta.default_flock()[1:]]
        state.init(5)
        assert state.game.cursor == 'GUST'
        kinds = [str(get_bird_type_by_color(c)) for c in state.birds.colors]
        assert 'TWISTER' not in kinds


def test_coop_and_challenges_use_the_plain_cursor():
    with Simulation(seed=1, key_rate=0):
        fresh('WIDE')
        assert cursors.current() == 'WIDE'
        state.coop.active = True
        assert cursors.current() == 'NORMAL'
        state.coop.active = False
        state.game.mode = 'challenge'
        assert cursors.current() == 'NORMAL'


def test_wide_covers_three_lanes_and_twin_the_mirror_one():
    with Simulation(seed=1, key_rate=0):
        fresh('WIDE')
        state.player.lane = 4
        assert get_affected_lanes() == [3, 4, 5]
        assert cursors.fires_power(4) and not cursors.fires_power(3)
        assert 'wide_cursor' not in cards._catalog()
        state.game.cursor = 'TWIN'
        state.player.lane = 1
        assert get_affected_lanes() == [1, constants.layout.num_lanes - 2]


def test_gust_lifts_the_cursor_lanes_and_bans_tailwind_and_twisters():
    with Simulation(seed=1, key_rate=0):
        fresh('GUST')
        state.player.lane = 4
        lane_of = state.birds.random_lanes
        near = lane_of.index(5)
        far = lane_of.index(8)
        assert cursors.gust(near) == (1, 1) and cursors.gust(far) == (0, 0)
        assert 'tailwind' not in cards._catalog()
        assert all(cursors.bans_bird(b) is False for b in ('YELLOW', 'RED'))
        for rarity in ('rare',):
            assert BirdType.TWISTER not in cards._bird_candidates(rarity)


def test_bouncy_sprints_from_its_zone_and_launches_from_the_start_line():
    from src.engine.actions import _bounce_bird_up

    with Simulation(seed=1, key_rate=0):
        fresh('BOUNCY')
        start = constants.layout.starting_line
        state.birds.colors[0] = get_color_for_bird_type(BirdType.BLUE)
        state.birds.y[0], state.birds.vy[0] = start - 1, 1
        _bounce_bird_up(0)
        assert cursors.boost(0) > 0 and not cursors.launched(0)
        assert not scare_bird(0, 2.0), 'no fear while it sprints'
        later(2)
        assert cursors.boost(0) == 0
        state.birds.y[0], state.birds.vy[0] = start, 1
        _bounce_bird_up(0)
        assert cursors.launched(0)
        # Far from the start line: a plain bounce
        state.birds.colors[1] = get_color_for_bird_type(BirdType.BLUE)
        state.birds.y[1], state.birds.vy[1] = 5, 1
        _bounce_bird_up(1)
        assert cursors.boost(1) == 0 and not cursors.launched(1)


def test_bouncy_bans_the_phoenix():
    from src.engine.birds import transform_bird_to_s

    with Simulation(seed=1, key_rate=0):
        fresh('BOUNCY')
        state.birds.colors[0] = get_color_for_bird_type(BirdType.RED)
        state.birds.per_bird_xp[0] = 10**9
        transform_bird_to_s(0)
        assert get_bird_type_by_color(state.birds.colors[0]) == BirdType.RED
        # With the plain cursor the same Red evolves
        state.game.cursor = 'NORMAL'
        state.birds.transformed[0] = False
        transform_bird_to_s(0)
        assert get_bird_type_by_color(state.birds.colors[0]) == BirdType.ORANGE


def test_glitch_jumps_now_and_then():
    with Simulation(seed=1, key_rate=0):
        fresh('GLITCH')
        state.player.lane = 4
        cursors.update()
        assert state.player.lane == 4
        later(41)
        cursors.update()
        assert state.player.lane != 4
        assert cursors.score_mult() == float(cursors.cfg('score_mult'))


def test_egg_cursor_eggs_fall_onto_its_lanes_and_end_at_the_start_line():
    from src.engine import clock, physics
    from src.engine.logic.drops import drop_loot
    from src.engine.logic.spawning import despawn_old_entities

    with Simulation(seed=1, key_rate=0):
        fresh('EGG')
        state.items.loot_items.clear()
        state.player.lane = 0
        drop_loot({'x_pos': 70, 'y_pos': 10, 'type': 'egg', 'rarity': 'common', 'spawn_ts': clock.now()}, 'boss')
        drop_loot({'x_pos': 70, 'y_pos': 10, 'type': 'egg', 'rarity': 'common', 'spawn_ts': clock.now()}, 'bat')
        eggs = [x for x in state.items.loot_items if x.get('falls')]
        assert len(eggs) == 1, "a boss's eggs stay where they fall"
        egg = eggs[0]
        positions = constants.layout.lane_positions
        assert egg['y_pos'] == 0 and egg['x_pos'] in (positions[0], positions[1])
        for _ in range(20000):
            physics.update_loot_positions()
            despawn_old_entities()
            if egg not in state.items.loot_items:
                break
        assert egg not in state.items.loot_items
        assert egg['y_pos'] == -1, 'gone at the start line, not on a timer'
