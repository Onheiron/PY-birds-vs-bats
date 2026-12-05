#!/usr/bin/env python3
"""Can a bird break an obstacle before it is crushed? One bird against one obstacle, on the
real engine (physics, collisions, stun, armor, cards and upgrades), level by level.

    python3 tools/crush_check.py                       # every level, the default builds
    python3 tools/crush_check.py --bird RED --reaction 0.5

The bird rises in the obstacle's lane; a hit knocks it down stunned and the player bounces
it again ``--reaction`` seconds after the stun ends. Nothing else is on screen. The gear is
the highest of the world (difficulty ADVENTURE), so the obstacle comes down as fast as it
can there.

Builds: the card levels a run has at a level follow the target pace (on average level 6 of
the card types at the end of world 5: ``levels = 6 × (level - 1) / 15``, at most the
card cap), each card at the average rarity a careful player gets (factor 1.68: uncommon
and better, rerolls on rare eggs). Gold 0 = no upgrades; Gold max = the whole upgrade tree.

With --capacity: the HP a bird takes off an obstacle that cannot break, before it leaves.

Output per level and tier: the seconds the bird needs to break it, or 'CRUSH' (the bird
reached the floor under it) or '– (n%)' (it left the screen without crushing, n% of its HP left).
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

AVERAGE_FACTOR = 1.68  # rarity factor of a card picked by a careful player (see the card simulation)


def pace(level, cap):
    """Card levels a followed type has at the start of ``level`` (1-18) on the target pace."""
    return min(cap, round(6 * (level - 1) / 15))


def builds(cap):
    return {
        'none': {},
        'generic': {'sharp_beaks': cap, 'piercing_talons': cap},
        'lumberjack': {'lumberjack': cap, 'piercing_talons': cap},
    }


def setup(level, profile):
    from src.core import constants, state
    from src.engine import systems
    from src.sim import runner

    config = runner.RunConfig(seed=level, difficulty=1, start_level=level, profile=profile)
    runner.start_game(config, 1_700_000_000.0)
    world = state.game.level_group
    state.game.speed = constants.speed.max_gear_by_world[world - 1]
    # Only movement, collisions and effects: nothing spawns, no boss
    keep = {systems.Phase.MOVE, systems.Phase.COLLIDE, systems.Phase.EFFECTS}
    return [s for s in systems.SYSTEMS if s.phase in keep and 'boss' not in s.name and 'meteor' not in s.name]


def give_cards(levels):
    from src.engine import cards

    catalog = cards._catalog()
    for card_id, count in levels.items():
        for _ in range(count):
            card = cards._make_card(card_id, catalog[card_id], 'common')
            # The average rarity: scale the common card by the average factor
            card['effects'] = [
                cards.scale_effect(e, AVERAGE_FACTOR)
                for e in cards._list(cards._as_dict(catalog[card_id]).get('effects'))
            ]
            cards.apply_card(card)
            cards.took(card)


def duel(level, tier, bird, levels, reaction, profile, hp=None):
    from src.core import constants, state
    from src.engine import enemy_stats
    from src.engine.actions import _bounce_bird_up
    from src.engine.logic.spawning import level_armor, obstacle_hp
    from src.engine.timing import frames_per_update
    from src.entities.sprites import get_obstacle_sprite_width, get_random_obstacle_sprite

    tick_systems = setup(level, profile)
    give_cards(levels)
    birds = state.birds
    lane = 4
    for i in range(len(birds.colors)):
        birds.lost[i] = i != 0
    from src.entities.bird_types import get_color_for_bird_type

    birds.colors[0] = get_color_for_bird_type(bird)
    birds.random_lanes[0] = lane
    birds.y[0], birds.vy[0] = constants.layout.starting_line, -1
    state.enemies.bats[:] = []
    state.enemies.obstacles[:] = []

    sprite, _ = get_random_obstacle_sprite(state.game.level_group, tier, allow_flip=False)
    if hp is None:
        hp = obstacle_hp(tier, level)
    width = get_obstacle_sprite_width(sprite)
    from src.entities.sprites import get_obstacle_hitbox_lanes

    start = lane
    while lane not in get_obstacle_hitbox_lanes(
        start, width, constants.layout.lane_positions, constants.layout.num_lanes
    ):
        start -= 1
    obstacle = enemy_stats.equip_obstacle(
        {
            'id': 1,
            'lane': start,
            'y_pos': -len(sprite) + 1,
            'tier': tier,
            'hp': hp,
            'sprite_width': width,
            'sprite': sprite,
        }
    )
    level_armor(obstacle, level)
    obstacle['max_hp'] = obstacle['hp']
    state.enemies.obstacles.append(obstacle)

    tick_seconds = frames_per_update(state.game.speed) / 60
    waited = 0.0
    for tick in range(5000):
        for system in tick_systems:
            if system.when is None or system.when():
                system.run()
        state.game.frame_count += 1
        now = tick * tick_seconds
        if birds.lost[0]:
            return 'CRUSH', now, obstacle
        if obstacle not in state.enemies.obstacles:
            return ('broken' if obstacle['hp'] <= 0 else 'pass'), now, obstacle
        # The player: bounce a falling bird once it can be bounced and the reaction time passed
        if birds.vy[0] == 1 and 0 not in state.special.stunned_birds and 0 not in state.special.scared_birds:
            waited += tick_seconds
            if waited >= reaction:
                _bounce_bird_up(0)
                waited = 0.0
        else:
            waited = 0.0
    return 'timeout', now, obstacle


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--bird', default='YELLOW')
    parser.add_argument('--reaction', type=float, default=0.3)
    parser.add_argument('--levels', default='1-18')
    parser.add_argument('--build', default=None, help='only this build')
    parser.add_argument(
        '--capacity', action='store_true', help='HP the bird takes off an unbreakable obstacle (HP of the level ×1)'
    )
    args = parser.parse_args()

    os.environ['HOME'] = os.environ['USERPROFILE'] = tempfile.mkdtemp(prefix='bvb-crush-')
    os.environ['BVB_OFFLINE'] = '1'
    os.chdir(ROOT)
    from src.core import constants
    from src.engine import meta
    from src.sim import runner

    runner._quiet_services()
    import time

    time.time = lambda: 1_700_000_000.0

    gold0 = meta.new_profile()
    goldmax = meta.new_profile()
    constants.configure(1)
    goldmax['upgrades'] = {uid: len(u.costs) for uid, u in vars(constants.upgrades.tree).items()}

    low, high = (int(x) for x in args.levels.split('-'))
    print(f'{args.bird}, reaction {args.reaction}s, highest gear of the world (ADVENTURE)\n')
    for gold_name, profile, cap in (('Gold 0', gold0, 6), ('Gold max', goldmax, 10)):
        for build_name, build in builds(cap).items():
            if args.build and build_name != args.build:
                continue
            print(f'## {gold_name}, {build_name}')
            print('| level | card levels | tier 1 | tier 2 | tier 3 | tier 4 |')
            print('|---|---|---|---|---|---|')
            for level in range(low, high + 1):
                n = pace(level, cap)
                levels = dict.fromkeys(build, n)
                cells = []
                for tier in (1, 2, 3, 4):
                    if args.capacity:
                        _, _, obstacle = duel(level, tier, args.bird, levels, args.reaction, profile, hp=10**8)
                        cells.append(str(obstacle['max_hp'] - obstacle['hp']))
                        continue
                    outcome, seconds, obstacle = duel(level, tier, args.bird, levels, args.reaction, profile)
                    cells.append(
                        f'{seconds:.1f}s'
                        if outcome == 'broken'
                        else 'CRUSH'
                        if outcome == 'CRUSH'
                        else f'– ({100 * obstacle["hp"] / max(1, obstacle["max_hp"]):.0f}%)'
                    )
                world, sub = (level - 1) // 3 + 1, (level - 1) % 3 + 1
                print(f'| {world}-{sub} | {n} | ' + ' | '.join(cells) + ' |')
            print()


if __name__ == '__main__':
    main()
