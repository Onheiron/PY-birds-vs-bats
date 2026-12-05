"""Formations and the auto-formation: ENTER puts the flock back in the chosen formation."""

import itertools

from src.engine import formation, input_handler, menus, meta
from src.engine.actions import swap_cost
from src.entities.bird_types import BirdType, get_bird_type_by_color
from tests.harness import Simulation

Y, R, B, P = BirdType.YELLOW, BirdType.RED, BirdType.BLUE, BirdType.PURPLE


def _fewest(kinds, target):
    """The fewest swaps by brute force (breadth first)."""
    need = formation.best_matches(target, kinds)
    frontier, seen, depth = [tuple(kinds)], {tuple(kinds)}, 0
    while True:
        if any(sum(a == b for a, b in zip(k, target, strict=True)) >= need for k in frontier):
            return depth
        nxt = []
        for k in frontier:
            for a, b in itertools.combinations(range(len(k)), 2):
                u = list(k)
                u[a], u[b] = u[b], u[a]
                if tuple(u) not in seen:
                    seen.add(tuple(u))
                    nxt.append(tuple(u))
        frontier, depth = nxt, depth + 1


def _apply(kinds, swaps):
    kinds = list(kinds)
    for a, b in swaps:
        kinds[a], kinds[b] = kinds[b], kinds[a]
    return kinds


def test_the_plan_takes_the_fewest_swaps_and_fills_what_it_can():
    cases = [
        ([Y, Y, Y, Y, R, R, R, B, B], [B, R, Y, R, Y, B, Y, R, Y]),
        ([Y, None, Y, R, P, R, None, B, Y], [P, P, Y, Y, R, R, R, B, B]),  # one Purple, two holes
        ([R, Y, B, P, Y, R, B, None, Y], [Y, R, P, B, R, Y, Y, B, R]),
    ]
    for kinds, target in cases:
        swaps = formation.plan(target, kinds)
        done = _apply(kinds, swaps)
        assert sum(a == b for a, b in zip(done, target, strict=True)) == formation.best_matches(target, kinds)
        assert len(swaps) == _fewest(kinds, target)


def test_enter_puts_the_flock_in_the_chosen_formation_for_the_swaps_momentum():
    with Simulation(seed=5, key_rate=0) as sim:
        state = sim.state
        state.meta.profile = meta.new_profile()
        target = [B, B, R, R, R, Y, Y, Y, Y]
        state.meta.profile['formations'] = [meta.default_flock(), target]
        state.game.formation_target = 1
        state.game.momentum = 1e9
        swaps = formation.plan(target)
        before, cost = state.game.momentum, swap_cost()
        input_handler.process_input('ENTER')
        assert formation.lane_kinds() == target
        assert state.game.swaps_used == len(swaps) > 0
        assert state.game.momentum < before - cost * (len(swaps) - 1)


def test_with_too_little_momentum_only_some_swaps_are_done():
    with Simulation(seed=5, key_rate=0) as sim:
        state = sim.state
        state.meta.profile = meta.new_profile()
        target = [B, B, R, R, R, Y, Y, Y, Y]
        state.meta.profile['formations'] = [meta.default_flock(), target]
        state.game.formation_target = 1
        state.game.momentum = swap_cost() * 1.5
        need = len(formation.plan(target))
        formation.auto()
        assert 1 <= state.game.swaps_used < need


def test_a_missing_kind_leaves_its_lanes_to_any_bird():
    with Simulation(seed=5, key_rate=0) as sim:
        state = sim.state
        state.meta.profile = meta.new_profile()
        target = [P, P, P, R, R, R, B, B, Y]
        state.meta.profile['formations'] = [meta.default_flock(), target]
        state.game.formation_target = 1
        state.game.momentum = 1e9
        formation.auto()
        kinds = formation.lane_kinds()
        assert kinds[3:9] == [R, R, R, B, B, Y]  # no Purple: its lanes hold the rest


def test_the_pause_menu_chooses_the_formation():
    with Simulation(seed=5, key_rate=0) as sim:
        state = sim.state
        state.meta.profile = meta.new_profile()
        state.meta.profile['formations'] = [meta.default_flock(), [R] * 9, [B] * 9]
        assert meta.selected_formation() == 0
        menus._cycle_formation_target(1)
        assert meta.selected_formation() == 1 and state.meta.profile['formation_selected'] == 1
        menus._cycle_formation_target(-1)
        assert meta.selected_formation() == 0


def test_more_formations_need_the_upgrade_and_the_first_takes_only_mastered_birds():
    with Simulation(seed=5, key_rate=0) as sim:
        state = sim.state
        state.meta.profile = meta.new_profile()
        menus._new_formation()
        assert len(meta.formations()) == 1  # no upgrade
        state.meta.profile['upgrades'] = {'formation': 1}
        state.game.run_upgrades = None
        menus._new_formation()
        assert len(meta.formations()) == 2 and menus._editing['index'] == 1
        menus._lane_change(0, 1)
        assert meta.formations()[1][0] != meta.default_flock()[0]
        menus._editing['index'] = 0
        for _ in range(6):  # the first: only Yellow, Red, Blue and the mastered birds
            menus._lane_change(0, 1)
            assert meta.formations()[0][0] in ('YELLOW', 'RED', 'BLUE')
        state.meta.profile['mastered'] = ['ROCK']
        while meta.formations()[0][0] != 'ROCK':
            menus._lane_change(0, 1)
        assert meta.formations()[0][1:] == meta.default_flock()[1:]
        assert get_bird_type_by_color(state.birds.colors[0]) in meta.default_flock()
