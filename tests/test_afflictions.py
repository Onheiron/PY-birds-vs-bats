"""Freeze, poison and bleed on bats and bosses."""

from src.core import state as game_state
from src.engine import clock, enemy_stats, stats
from src.engine.logic import afflictions, bat_behaviour, spawning
from src.entities.sprites import BERSERK, FROSTY, POISON
from tests.harness import FRAME_DT, Simulation


def bat(**extra):
    b = {'tier': 1, 'hp': 2000, 'max_hp': 2000, 'x_pos': 10, 'y_pos': 5, 'target_y': 5, 'direction': 1}
    b.update(extra)
    return enemy_stats.equip_bat(b)


def afflict(bird, color, target, is_boss=False):
    game_state.birds.colors[bird] = color
    return afflictions.try_afflict(bird, target, is_boss, always=True)  # the effect, not the odds


def test_frozen_bats_move_slowly_lose_armor_and_cannot_leave():
    with Simulation(seed=1, key_rate=0) as sim:
        # On their way to a far spot, no bird around
        for i in range(len(sim.state.birds.colors)):
            sim.state.birds.lost[i] = True
        frozen, free = bat(y_pos=5, target_y=5, x_pos=0), bat(y_pos=5, target_y=5, x_pos=22)
        frozen['plan'] = {'phase': 'move', 'target_x': 13, 'stops': 3, 'until': 0}
        free['plan'] = {'phase': 'move', 'target_x': 37, 'stops': 3, 'until': 0}
        sim.state.enemies.bats[:] = [frozen, free]
        assert afflict(0, FROSTY, frozen) == 'frozen'
        assert afflictions.armor_cut(frozen) == 20
        moved = {id(frozen): 0, id(free): 0}
        last = {id(frozen): frozen['x_pos'], id(free): free['x_pos']}
        for _ in range(int(0.6 / FRAME_DT)):  # while both are still on their way
            sim.step(key=None, render=False)
            for b in (frozen, free):
                moved[id(b)] += abs(b['x_pos'] - last[id(b)])
                last[id(b)] = b['x_pos']
        assert 0 < moved[id(frozen)] < moved[id(free)]  # slowed, not stopped
        # Frozen, it cannot leave: neither by its plan nor by lingering too long
        afflictions.apply(0, frozen)
        bat_behaviour.leave(frozen)
        assert frozen['plan']['phase'] != 'leave'
        frozen['spawn_ts'] = clock.now() - 10_000
        spawning.despawn_old_entities()
        assert frozen in sim.state.enemies.bats


def test_poison_damage_and_xp_go_to_the_bird_that_applied_it():
    with Simulation(seed=1, key_rate=0) as sim:
        target = bat(y_pos=-40, target_y=-40)
        sim.state.enemies.bats[:] = [target]
        assert afflict(4, POISON, target) == 'poisoned'
        xp_before = [sim.state.birds.per_bird_xp[i] for i in (0, 4)]
        start = clock.now()
        sim.run(int(3.2 / FRAME_DT))
        ticks = int(clock.now() - start)
        assert 2000 - target['hp'] >= 20 * (ticks - 1)
        assert sim.state.birds.per_bird_xp[4] > xp_before[1]


def test_damage_over_time_follows_damage_taken():
    with Simulation(seed=1, key_rate=0) as sim:
        target = bat(y_pos=-40, target_y=-40)
        target['stats']['damage_taken'] = 0.5
        sim.state.enemies.bats[:] = [target]
        afflict(2, BERSERK, target)
        sim.run(int(1.2 / FRAME_DT))
        assert target['hp'] == 2000 - 5


def test_bosses_can_be_afflicted_and_die_of_it(monkeypatch):
    from src.core import constants

    with Simulation(seed=1, key_rate=0) as sim:
        monkeypatch.setattr(constants.combat, 'boss_affliction_factor', 1.0)
        boss = {'boss_type': 'normal', 'hp': 15, 'max_hp': 15, 'state': 'active', 'x_pos': 5, 'y_pos': 3}
        sim.state.enemies.boss = boss
        assert afflict(1, POISON, boss, is_boss=True) == 'poisoned'
        now = [clock.now()]
        monkeypatch.setattr(clock, 'now', lambda: now[0])
        now[0] += 1.1
        afflictions.update()
        assert boss['hp'] == 15 - 20 and boss['state'] == 'dying'
        assert id(boss) not in sim.state.special.poisoned_enemies


def test_the_chance_follows_luck_and_the_power_raises_it():
    with Simulation(seed=1, key_rate=0):
        game_state.birds.colors[0] = POISON
        base = stats.bird(0, 'affliction_chance') + 2 * stats.bird(0, 'luck')
        assert afflictions.chance(0) == base
        stats.add_modifier(0, 'luck', add=0.1)
        assert abs(afflictions.chance(0) - (base + 0.2)) < 1e-9
        stats.add_modifier(0, 'luck', add=1)
        assert afflictions.chance(0) == 0.6  # at most max_chance
        game_state.birds.colors[0] = BERSERK  # its frenzy raises its chance
        game_state.special.berserk_boosted[0] = clock.now() + 2
        assert abs(afflictions.chance(0) - min(0.95, 0.6 * 1.5 * stats.bird(0, 'power_potency'))) < 1e-9


def test_the_same_affliction_stacks_and_the_power_cards_make_it_stronger_and_longer():
    with Simulation(seed=1, key_rate=0):
        target = bat()
        game_state.enemies.bats[:] = [target]
        game_state.birds.colors[0] = POISON
        for _ in range(7):
            afflictions.apply(0, target)
        entry = game_state.special.poisoned_enemies[id(target)]
        assert entry['stacks'] == 5 and entry['damage_per_second'] == 20 * 5
        stats.add_modifier(0, 'power_potency', mul=2)
        stats.add_modifier(0, 'power_duration', mul=2)
        afflictions.apply(0, target)
        entry = game_state.special.poisoned_enemies[id(target)]
        assert entry['damage_per_second'] == 20 * stats.bird(0, 'power_potency') * 5
        assert abs(entry['end_time'] - clock.now() - 5.0 * stats.bird(0, 'power_duration')) < 1e-6


def test_a_frosty_freezes_obstacles_their_armor_only():
    with Simulation(seed=1, key_rate=0):
        rock = enemy_stats.equip_obstacle({'tier': 4, 'hp': 300, 'y_pos': 5, 'lane': 3})
        game_state.enemies.obstacles[:] = [rock]
        game_state.birds.colors[0] = FROSTY
        assert afflictions.apply(0, rock) == 'frozen'
        assert afflictions.armor_cut(rock) == 20
        game_state.birds.colors[1] = POISON
        assert afflictions.try_afflict(1, rock, always=True) is None  # obstacles only freeze


def test_a_berserk_beside_a_blue_makes_its_hits_bleed():
    from src.entities.sprites import BLUE

    with Simulation(seed=1, key_rate=0):
        lanes = game_state.birds.random_lanes
        blue = 0
        berserk = next(j for j in range(9) if abs(lanes[j] - lanes[blue]) == 1)
        game_state.birds.colors[blue] = BLUE
        game_state.birds.colors[berserk] = BERSERK
        game_state.birds.lost[berserk] = False
        stats.add_modifier(berserk, 'luck', add=1)  # its chance at its most
        hits = sum(berserk in afflictions.contact_afflictions(blue) for _ in range(400))
        assert 180 < hits < 300  # about 60%


def test_berserk_frenzy_sprints_and_crits_more(monkeypatch):
    from src.engine.logic import damage

    with Simulation(seed=1, key_rate=0):
        game_state.birds.colors[0] = BERSERK
        game_state.birds.vy[0] = -1
        monkeypatch.setattr(damage.random, 'random', lambda: 0.3)  # above its 10% crit, below 10% + 25%
        plain = damage.calculate_bird_damage(0)
        game_state.special.berserk_boosted[0] = clock.now() + 2
        frenzied = damage.calculate_bird_damage(0)
        assert frenzied > plain * stats.bird(0, 'crit_damage') * 0.99  # faster and a crit


def test_a_virulent_poison_slows_and_corrodes_armor_for_good():
    with Simulation(seed=1, key_rate=0) as sim:
        target = bat(tier=4)  # some armor
        game_state.enemies.bats[:] = [target]
        game_state.birds.colors[0] = POISON
        armor = enemy_stats.get(target, 'armor')
        game_state.special.poison_boosted[0] = clock.now() + 2  # virulence on
        afflictions.apply(0, target)
        assert afflictions.slow_factor(target) == 0.7
        for _ in range(int(2.5 / FRAME_DT)):
            sim.step(key=None, render=False)
        assert target.get('corroded', 0) >= 2 * 2
        game_state.special.poisoned_enemies.clear()  # the poison is over: the armor stays eaten
        assert enemy_stats.mitigate(target, 500, 'contact') == 500 - max(0, armor - target['corroded']) * 10


def test_a_cookie_hatched_in_a_slot_starts_with_no_crumbs():
    from src.engine.logic import loot

    with Simulation(seed=1, key_rate=0):
        for i in range(9):
            game_state.birds.lost[i] = i == 4
        game_state.special.cookie_crumbs_made[4] = 4  # the bird that was there dropped 4
        loot._spawn_bird_from_egg('cookie_egg', {'x_pos': 0, 'y_pos': 0})
        hatched = [i for i in range(9) if not game_state.birds.lost[i] and i == 4]
        assert hatched and 4 not in game_state.special.cookie_crumbs_made


def test_a_twisters_tailwind_makes_rising_birds_hit_harder(monkeypatch):
    from src.engine.logic import damage
    from src.entities.sprites import RED

    with Simulation(seed=1, key_rate=0):
        game_state.birds.colors[0] = RED
        game_state.birds.vy[0] = -1
        monkeypatch.setattr(damage.random, 'random', lambda: 0.999)  # no crit
        calm = damage.calculate_bird_damage(0)
        lane = game_state.birds.random_lanes[0]
        game_state.special.twister_tailwind[5] = {'end_time': clock.now() + 2, 'lanes': [lane]}
        assert damage.calculate_bird_damage(0) > calm
