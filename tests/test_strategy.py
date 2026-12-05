"""Bot strategies: formations, braking, letting birds go, adaptive cards."""

from src.engine import stats
from src.sim import strategy
from src.sim.bot import Bot, profile
from src.sim.runner import RunConfig, run
from tests.harness import Simulation


def test_formation_score_rewards_reds_side_by_side():
    lanes = dict(enumerate(['RED', 'YELLOW', 'RED', 'YELLOW', 'RED', 'BLUE', 'BLUE', 'YELLOW', 'YELLOW']))
    together = dict(enumerate(['RED', 'RED', 'RED', 'YELLOW', 'YELLOW', 'BLUE', 'BLUE', 'YELLOW', 'YELLOW']))
    assert strategy.formation_score(together, 'red_battery') > strategy.formation_score(lanes, 'red_battery')
    guard = dict(enumerate(['YELLOW', 'BLUE', 'YELLOW', 'RED', 'RED', 'RED', 'YELLOW', 'BLUE', 'YELLOW']))
    assert strategy.formation_score(guard, 'yellow_guard') > strategy.formation_score(together, 'yellow_guard')


def test_letting_birds_go_is_limited_by_lives():
    with Simulation(seed=1, key_rate=0) as sim:
        skill = profile('expert', keep_birds=3, min_lives_to_cull=3)
        sim.state.game.lives = 5
        assert len(strategy.abandoned(skill)) == 2
        sim.state.game.lives = 3
        assert strategy.abandoned(skill) == set()


def test_favorites_are_kept_and_hatched():
    with Simulation(seed=1, key_rate=0):
        skill = profile('expert', favorites=('RED',), cull_others=True, min_lives_to_cull=0)
        let_go = strategy.abandoned(skill)
        assert all(strategy.kind(i) != 'RED' for i in let_go)
        assert strategy.wants_bird('RED', skill) and not strategy.wants_bird('YELLOW', skill)


def test_adaptive_cards_follow_what_the_flock_needs():
    with Simulation(seed=1, key_rate=0) as sim:
        skill = profile('expert', card_policy='adaptive')
        fear = {'id': 'a', 'kind': 'stat', 'rarity': 'rare', 'effects': [{'stat': 'fear_resist', 'add': 0.15}]}
        luck = {'id': 'b', 'kind': 'flock', 'rarity': 'rare', 'effects': [{'stat': 'egg_luck', 'add': 0.02}]}
        offer = {'kind': 'egg', 'cards': [fear, luck], 'index': 0}
        for i in range(9):
            sim.state.special.scared_birds[i] = 10
        assert strategy.choose_card(offer, skill) == 0, 'a scared flock wants fear resistance'
        sim.state.special.scared_birds.clear()
        stats.add_modifier('flock', 'damage_mult', mul=1.0)
        assert strategy.card_value(luck, skill) > 0


def test_a_braking_bot_swaps_and_slows_down():
    braking = run(RunConfig(seed=3, skill=profile('expert', max_gear=3), max_minutes=3))
    plain = run(RunConfig(seed=3, max_minutes=3))
    assert braking.summary()['swaps'] > 0
    assert braking.summary()['gear_mean'] <= plain.summary()['gear_mean']


def test_strategies_are_valid_skill_changes():
    for changes in strategy.STRATEGIES.values():
        Bot(profile('expert', **changes))


def test_the_learned_formation_puts_kinds_where_the_player_keeps_them():
    from src.sim import strategy
    from tests.harness import Simulation

    prefs = {'RED': 1.2, 'BLUE': 1.6, 'YELLOW': 3.0}
    with Simulation(seed=1, key_rate=0):
        lanes = dict(enumerate(['RED', 'YELLOW', 'BLUE', 'YELLOW', 'RED', 'YELLOW', 'BLUE', 'RED', 'YELLOW']))
        target = strategy.learned_layout(lanes, prefs)
        assert [target[lane] for lane in range(9)] == [
            'YELLOW',
            'YELLOW',
            'BLUE',
            'RED',
            'RED',
            'RED',
            'BLUE',
            'YELLOW',
            'YELLOW',
        ]
        assert strategy.formation_score(target, 'learned', prefs) == 9


def test_the_player_formation_follows_the_players_rules():
    from src.sim import strategy
    from tests.harness import Simulation

    with Simulation(seed=1, key_rate=0):
        wall = dict(enumerate(['YELLOW', 'YELLOW', 'BLUE', 'BLUE', 'RED', 'RED', 'RED', 'YELLOW', 'YELLOW']))
        broken = dict(wall)
        broken[5], broken[7] = broken[7], broken[5]  # a Red out of the wall
        assert strategy.player_formation_score(wall) > strategy.player_formation_score(broken)
        white = dict(enumerate(['YELLOW', 'YELLOW', 'WHITE', 'RED', 'RED', 'RED', 'BLUE', 'YELLOW', 'YELLOW']))
        moved = dict(white)
        moved[2], moved[1] = moved[1], moved[2]  # the White second from the edge
        assert strategy.player_formation_score(white) > strategy.player_formation_score(moved)


def test_builder_skips_commons_of_its_build_and_rerolls_good_eggs():
    from src.core import state
    from src.sim.bot import Bot, Skill
    from tests.harness import Simulation

    with Simulation(seed=1, key_rate=0):
        bot = Bot(Skill(card_policy='builder'))
        state.choice.levels.clear()
        state.choice.levels['sharp_beaks'] = 2
        common = {'id': 'sharp_beaks', 'kind': 'stat', 'rarity': 'common'}
        rare = {'id': 'sharp_beaks', 'kind': 'stat', 'rarity': 'rare'}
        boost = {'id': 'frenzy', 'kind': 'boost', 'rarity': 'common'}
        offer = {'kind': 'egg', 'rarity': 'common', 'index': 0, 'cards': [common, boost]}
        assert bot._builder_choice(offer) == 1  # a timed card rather than a common level
        offer['cards'] = [common, rare, boost]
        assert bot._builder_choice(offer) == 1  # the rare version of a build stat
        state.choice.rerolls = 1
        offer = {'kind': 'egg', 'rarity': 'rare', 'index': 0, 'cards': [common, {**common, 'id': 'wide_wings'}]}
        assert bot._builder_choice(offer) == 'r'  # a rare egg with nothing for the build: reroll


def test_under_the_tree_boss_a_bird_is_swapped_under_a_branch_out_of_reach():
    """A branch over lanes with no living bird: the bot swaps one in, though a boss is on."""
    from src.core import state
    from src.engine import input_handler
    from src.engine.logic.bosses.tree import spawn_tree_boss

    with Simulation(seed=3, key_rate=0):
        spawn_tree_boss()
        boss = state.enemies.boss
        for branch in boss['branches']:
            branch['destroyed'] = branch['lanes_covered'] != {7, 8}
        assert any(not b['destroyed'] for b in boss['branches'])
        for i, lane in enumerate(state.birds.random_lanes):
            state.birds.lost[i] = lane >= 7  # nobody under the branch
        state.game.momentum = 10**9
        bot = Bot(profile('me'))
        assert bot._branch_swap() is not None
        for _ in range(600):
            key = bot.decide()
            if key:
                input_handler.process_input(key)
            living = {state.birds.random_lanes[i] for i in range(len(state.birds.lost)) if not state.birds.lost[i]}
            if living & {7, 8}:
                break
        assert living & {7, 8}, 'a living bird was swapped under the branch'


def test_the_bot_remembers_the_crumbs_it_served_and_forgets_those_gone():
    from src.core import constants, state

    with Simulation(seed=3, key_rate=0):
        bot = Bot(profile('me'))
        x = constants.layout.lane_positions[2]
        state.items.loot_items[:] = [{'type': 'cookie_crumb', 'x_pos': x, 'y_pos': 5}]
        assert bot._crumb_waiting(unserved=True) == 2  # served now
        assert bot._crumb_waiting(unserved=True) is None  # the same crumb: once
        state.items.loot_items[:] = [{'type': 'cookie_crumb', 'x_pos': x, 'y_pos': 5}]  # a new one
        assert bot._crumb_waiting(unserved=True) == 2
        assert len(bot.served_crumbs) == 1, 'the crumb gone is forgotten'


def test_the_bot_knows_where_a_special_cursor_reaches():
    from src.core import constants, state

    with Simulation(seed=3, key_rate=0):
        bot = Bot(profile('me'))
        state.player.lane = 1
        state.game.cursor = 'TWIN'  # 1 and its mirror 7
        assert bot._spot(6) == 2, 'lane 6 from the mirror: cursor on 2'
        assert bot._travel_frames(7) == 0
        state.game.cursor = 'WIDE'
        state.player.lane = 4
        assert bot._travel_frames(5) == 0, 'lane 5 is covered'
        assert bot._travel_frames(5, power=True) == bot.skill.key_interval, 'its power fires from the middle'
        state.game.cursor = 'BOUNCY'
        assert bot._bounce_line(0) == constants.layout.starting_line
