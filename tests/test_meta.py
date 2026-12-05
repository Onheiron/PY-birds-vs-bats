"""Meta progression: achievements, gold, upgrades, the saved profile."""

from src.core import state
from src.engine import events, meta, stats
from src.services import save_manager
from tests.harness import Simulation


def fresh(gold=0):
    state.meta.profile = meta.new_profile()
    state.meta.profile['gold'] = gold
    state.game.meta_applied = False
    meta.start_run()


def test_every_run_pays_a_reward_by_level_bosses_bats_and_difficulty():
    with Simulation(seed=1, key_rate=0):
        state.settings.difficulty = 1  # ADVENTURE: x1
        fresh()
        events.emit('level_up', level=3)
        for _ in range(50):
            events.emit('bat_killed', bat={}, tier=1, killer=0)
        state.meta.run['bosses'] = 1
        assert meta.run_gold() == 3 * 1 + 1 * 4 + 50 // 25
        gold = meta.end_run(save=False)
        assert gold == 9 and meta.profile()['gold'] >= 9
        # Next run: it pays again, x1.5 on SURVIVAL
        state.settings.difficulty = 2
        state.game.meta_applied = False
        meta.start_run()
        events.emit('level_up', level=2)
        assert meta.run_gold() == 3  # 2 x 1.5
        state.settings.difficulty = 1


def test_goals_within_one_run():
    with Simulation(seed=1, key_rate=0):
        fresh()
        events.emit('bird_lost', bird=0, color='', cause='floor')
        events.emit('level_up', level=6)
        assert 'careful_flock' in meta.profile()['achievements'], 'reached 2-3 losing one bird'
        fresh()
        for _ in range(4):
            events.emit('bird_lost', bird=0, color='', cause='floor')
        state.meta.profile['achievements'] = []
        events.emit('level_up', level=6)
        assert 'careful_flock' not in meta.profile()['achievements'], '4 birds lost in this run'


def test_world_goals_are_counted_when_its_boss_falls():
    with Simulation(seed=1, key_rate=0):
        fresh()
        events.emit('boss_spawned', boss_type='normal')
        events.emit('boss_defeated', boss_type='normal')
        run = state.meta.run
        assert run['bosses'] == 1 and run['clean_worlds'] == 1 and run['clean_bosses'] == 1
        assert {'boss_down', 'clean_world', 'clean_boss'} <= set(meta.profile()['achievements'])
        assert meta.profile()['boss_kinds'] == ['normal']
        events.emit('bird_lost', bird=0, color='', cause='floor')
        events.emit('boss_defeated', boss_type='wind')
        assert run['clean_worlds'] == 1  # a bird was lost in the second world


def test_evolutions_count():
    with Simulation(seed=1, key_rate=0):
        fresh()
        events.emit('bird_evolved', bird=0, into='GOLD')
        assert state.meta.run['evolved_gold'] == 1
        assert 'golden_touch' in meta.profile()['achievements']


def test_global_achievements_pay_once():
    with Simulation(seed=1, key_rate=0):
        fresh()
        meta.end_run(save=False)
        assert 'hatchling' in meta.profile()['achievements']
        gold = meta.profile()['gold']
        state.game.meta_applied = False
        meta.start_run()
        reward = meta.end_run(save=False)
        assert meta.profile()['achievements'].count('hatchling') == 1
        assert meta.profile()['gold'] == gold + reward  # only the run's reward


def test_upgrades_need_gold_and_requirements_and_apply_to_new_runs():
    with Simulation(seed=1, key_rate=0):
        fresh(gold=1000)
        assert not meta.buy('piercing', save=False), 'needs Sharp Talons 2'
        assert meta.buy('sharp_talons', save=False) and meta.buy('sharp_talons', save=False)
        assert meta.buy('piercing', save=False)
        assert meta.profile()['gold'] == 1000 - 15 - 25 - 30
        base = stats.bird(0, 'damage_mult')
        state.game.meta_applied = False
        meta.start_run()
        assert abs(stats.bird(0, 'damage_mult') - base * 1.08) < 1e-9
        # Upgrades apply once per run, even if the run is resumed
        meta.start_run()


def test_profile_is_saved_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setattr(save_manager, 'get_profile_path', lambda: tmp_path / 'profile.json')
    with Simulation(seed=1, key_rate=0):
        fresh(gold=50)
        meta.buy('gold_digger')
        loaded = save_manager.load_profile()
        assert loaded['gold'] == 35 and loaded['upgrades'] == {'gold_digger': 1}


def test_gold_digger_multiplies_run_gold():
    with Simulation(seed=1, key_rate=0):
        fresh(gold=100)
        meta.buy('gold_digger', save=False)
        state.game.meta_applied = False
        meta.start_run()
        state.settings.difficulty = 1
        events.emit('level_up', level=10)
        assert meta.run_gold() == round(10 * 1.1)


def test_momentum_grows_and_falls_at_their_own_pace():
    from src.core import constants
    from src.engine import progression

    with Simulation(seed=1, key_rate=0):
        constants.speed.momentum_gain_multiplier = 90.0
        constants.speed.momentum_loss_multiplier = 115.0
        state.game.momentum = 1000.0
        world = progression.momentum_gain_by_world()  # the gain only: the loss is the same everywhere
        progression.update_momentum(2.0)
        assert abs(state.game.momentum - (1000.0 + 180.0 * world)) < 1e-9
        before = state.game.momentum
        progression.update_momentum(-1.0)
        assert abs(state.game.momentum - (before - 115.0)) < 1e-9


def test_momentum_stops_at_the_worlds_gear_cap():
    from src.core import constants
    from src.engine import progression

    with Simulation(seed=1, key_rate=0):
        cap = constants.speed.max_gear_by_world[0]
        state.game.level_group = 1  # world 1: its gear cap at most
        state.game.momentum = progression.calculate_gear_threshold(cap)
        for _ in range(2000):
            progression.update_momentum(2.0)
        assert state.game.momentum < progression.calculate_gear_threshold(cap + 1)
        state.game.level_group = 2  # the next world: the gear climbs from the cap, it does not jump
        progression.update_momentum(0.0)
        assert progression.compute_gear_from_momentum(state.game.momentum) == cap
        assert constants.speed.max_gear_by_world[1] > cap


def test_a_continued_game_pays_only_the_levels_won_since(monkeypatch):
    from src.core import state
    from src.engine import meta

    state.init()
    state.meta.profile = meta.new_profile()
    state.game.level = 12
    state.game.meta_applied = True  # a game loaded with CONTINUE
    meta.start_run()
    assert meta.run_reward_parts()[0] == 0
    state.meta.run['level'] = 14
    assert meta.run_reward_parts()[0] == 2


def test_wipe_save_moves_the_progress_to_a_backup(tmp_path, monkeypatch):
    from src.core import state
    from src.services import save_manager

    monkeypatch.setattr(save_manager.Path, 'home', lambda: tmp_path)
    base = tmp_path / save_manager.SAVE_DIR_NAME
    (base / 'saves').mkdir(parents=True)
    (base / 'profile.json').write_text('{"gold": 512}')
    (base / 'settings.json').write_text('{}')
    state.discovery.birds.add('RED')
    backup = save_manager.wipe_progress()
    assert (backup / 'profile.json').exists() and not (base / 'profile.json').exists()
    assert (base / 'settings.json').exists()
    assert state.meta.profile.get('gold', 0) == 0 and not state.discovery.birds


def test_feathers_spent_on_a_removed_upgrade_come_back(tmp_path, monkeypatch):
    import json

    from src.services import save_manager

    path = tmp_path / 'profile.json'
    path.write_text(json.dumps({'gold': 10, 'upgrades': {'extra_life': 2, 'sharp_talons': 1}}))
    monkeypatch.setattr(save_manager, 'get_profile_path', lambda: path)
    profile = save_manager.load_profile()
    assert profile['gold'] == 10 + 25 + 60
    assert profile['upgrades'] == {'sharp_talons': 1}


def test_upgrades_bought_during_a_run_wait_for_the_next_new_run():
    from src.engine import merchant

    with Simulation(seed=1, key_rate=0):
        fresh(gold=1000)
        price, digger = merchant.price(100), meta.run_reward_parts()[2]
        # Left the game to spend its feathers: the run in progress keeps what it started with
        for upgrade in ('gold_digger', 'merchant_stock', 'haggling'):
            assert meta.buy(upgrade, save=False)
        assert meta.run_reward_parts()[2] == digger and merchant.price(100) == price
        meta.start_run()  # CONTINUE: the same run
        assert meta.run_reward_parts()[2] == digger and merchant.price(100) == price
        # A new run has them
        state.game.meta_applied = False
        state.game.run_upgrades = None
        meta.start_run()
        assert meta.run_reward_parts()[2] > digger and merchant.price(100) < price


def test_the_upgrade_menus_show_every_level_and_cost():
    from src.engine import menus
    from src.ui.layers import menus as menu_layer

    with Simulation(seed=1, key_rate=0):
        fresh(gold=0)
        for make_style in (lambda: menu_layer.title_style(5), menu_layer.pause_style):
            for branch in menus._branches():
                items = menus.SCREENS[f'upgrades_{branch}'].items()
                style, lines = menu_layer.layout(make_style(), items)
                for item, line in zip(items, lines):
                    assert len(line) <= style.width - 4, line
                    if item.kind == 'option':
                        assert line.endswith(f'< {item.value()} >'), line
