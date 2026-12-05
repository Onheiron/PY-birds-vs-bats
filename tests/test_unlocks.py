"""Fixed unlocks of the meta progression: formation, opening card, start grades, the merchant,
the difficulties that must be earned, upgrade levels that add up."""

from src.core import state
from src.engine import choices, grades, merchant, meta
from src.entities.bird_types import BirdType, get_bird_type_by_color
from tests.harness import Simulation


def new_run(upgrades=None, **profile):
    state.meta.profile = meta.new_profile()
    state.meta.profile['upgrades'] = dict(upgrades or {})
    state.meta.profile.update(profile)
    state.init(seed=3)
    state.settings.difficulty = 1
    state.game.meta_applied = False
    meta.start_run()


def test_upgrade_levels_add_up():
    with Simulation(seed=1, key_rate=0):
        new_run({'gold_digger': 5, 'rerolls': 3})
        assert meta.upgrade_value('gold_pct') == 50
        assert meta.upgrade_value('rerolls') == 3


def test_the_first_formation_is_the_starting_flock():
    with Simulation(seed=1, key_rate=0):
        start = [BirdType.BLUE, BirdType.BLUE] + [BirdType.RED] * 3 + [BirdType.YELLOW] * 4
        new_run({'formation': 1}, formations=[start, [BirdType.RED] * 9], formation_random=False)
        assert [get_bird_type_by_color(c) for c in state.birds.colors] == start
        assert state.birds.random_lanes == list(range(9))  # in the lanes set
        # A formation of before with other birds: kept as the second, the start is the usual flock
        new_run({'formation': 1}, formation=[BirdType.RED] * 9)
        assert sorted(get_bird_type_by_color(c) for c in state.birds.colors) == sorted(meta.default_flock())
        assert meta.formations()[1] == [BirdType.RED] * 9
        assert BirdType.ZOMBIE not in meta.formation_choices()


def test_training_and_veterans_start_birds_graded_up():
    with Simulation(seed=1, key_rate=0):
        new_run({'training': 1, 'veteran_red': 1})
        steps = grades.grade_steps()
        for color, xp in zip(state.birds.colors, state.birds.per_bird_xp):
            want = 2 if get_bird_type_by_color(color) == BirdType.RED else 1
            assert xp == steps[want]


def test_the_opening_card_offers_a_common_egg():
    with Simulation(seed=1, key_rate=0):
        new_run({'opening_card': 1})
        assert state.choice.active['kind'] == 'egg' and state.choice.active['rarity'] == 'common'


def test_the_merchant_sells_for_the_runs_gold():
    with Simulation(seed=1, key_rate=0):
        new_run({'merchant_stock': 1, 'haggling': 1})
        state.choice.active = None
        state.meta.run['level'] = 30  # 30 gold earned so far
        merchant.visit(1)
        offer = state.choice.active
        assert [c['id'] for c in offer['cards']] == ['common_egg', 'rare_egg', 'epic_egg', 'leave']
        assert offer['cards'][1]['price'] == round(8 * 0.8)
        choices.pick(1)  # a rare egg: paid, and its cards come next
        assert meta.run_gold() == 30 - offer['cards'][1]['price']
        assert state.choice.active['kind'] == 'egg' and state.choice.active['rarity'] == 'rare'
        state.choice.active = None
        merchant.visit(1)
        state.meta.run['spent'] = 30  # nothing left to pay with
        assert choices.pick(0) is None and state.choice.active is not None  # the merchant waits
        choices.pick(len(state.choice.active['cards']) - 1)  # leave
        assert state.choice.active is None
        merchant.visit(6)  # never after the last world
        assert state.choice.active is None


def test_brood_where_birds_bring_lives_back_mend_where_they_do_not(monkeypatch):
    from src.core import constants

    with Simulation(seed=1, key_rate=0):
        new_run()
        state.choice.active = None
        state.meta.run['level'] = 30
        ids = lambda: [w['id'] for w in merchant.wares()]  # noqa: E731
        assert 'mend' not in ids() and 'brood' not in ids()  # ADVENTURE, a full flock
        state.birds.lost[0] = True  # room in the flock
        assert 'brood' in ids()
        brood = next(w for w in merchant.wares() if w['id'] == 'brood')
        merchant.buy(brood)
        assert state.choice.active['title'] == 'BROOD'
        assert all(c['kind'] == 'bird' for c in state.choice.active['cards'])
        state.choice.active = None
        monkeypatch.setattr(constants.game, 'life_recovery_on_spawn', False)  # SURVIVAL, LEGENDARY
        assert 'mend' in ids() and 'brood' not in ids()


def test_survival_and_legendary_must_be_earned():
    with Simulation(seed=1, key_rate=0):
        new_run()
        assert meta.difficulty_unlocked('ADVENTURE') and meta.difficulty_unlocked('PEACEFUL')
        assert not meta.difficulty_unlocked('SURVIVAL') and not meta.difficulty_unlocked('LEGENDARY')
        meta.profile()['lifetime'] = {'adventure_world4': 1}
        assert meta.difficulty_unlocked('SURVIVAL') and not meta.difficulty_unlocked('LEGENDARY')
        meta.profile()['lifetime']['won_survival'] = 1
        assert meta.difficulty_unlocked('LEGENDARY')


def test_anyone_sets_the_lanes_of_the_default_birds():
    from src.engine import menus

    with Simulation(seed=1, key_rate=0):
        new_run()
        default = meta.default_flock()
        menus._lane_enter(0)
        menus._lane_enter(8)  # swap lanes 1 and 9
        lanes = meta.formation()
        assert lanes[0] == default[8] and lanes[8] == default[0]
        state.init(seed=3)
        assert state.birds.random_lanes == list(range(9))  # bird i in lane i: no shuffle
        assert [get_bird_type_by_color(c) for c in state.birds.colors] == lanes
        menus._lane_change(0, 1)  # another of Yellow, Red, Blue (no upgrade needed)
        assert meta.formation()[0] in ('YELLOW', 'RED', 'BLUE') and meta.formation()[1:] == lanes[1:]
        menus._random_lanes()
        assert meta.formation() is None
