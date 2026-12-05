"""Enemy, obstacle, flower and cloud spawning plus despawn."""

import random

from src.core import constants, state
from src.engine import clock, enemy_stats, events, hazards, stats
from src.engine.birds import check_pending_transforms
from src.engine.logic.flowers import maybe_add_flower_to_obstacle
from src.engine.logic.helpers import get_obstacle_lanes
from src.engine.notifications import notify
from src.entities.sprites import (
    OBSTACLE_SPRITE_T1,
    ORANGE,
    get_biome_obstacles,
    get_obstacle_hitbox_lanes,
    get_obstacle_sprite_width,
    get_random_obstacle_sprite,
)
from src.services import save_manager


def spawn_obstacle():
    """Potentially spawn a new obstacle."""
    state.enemies.obstacle_spawn_timer -= 1
    if state.enemies.obstacle_spawn_timer > 0:
        return

    # Use milestone level (1-18) for spawning, not speed
    level = state.game.level
    level_group = state.game.level_group  # 1-6
    sub_level = ((level - 1) % 3) + 1  # 1, 2, or 3 within biome

    # Get spawn rate parameters from config
    spawning = constants.obstacle.spawning
    biome_base = getattr(spawning, 'biome_base', 40)
    biome_decay = getattr(spawning, 'biome_decay', 0.85)
    sublevel_decay = getattr(spawning, 'sublevel_decay', 0.9)
    min_spawn_rate = getattr(spawning, 'min_spawn_rate', 6)

    # Spawn rate formula from config
    base_spawn_rate = max(
        min_spawn_rate, int(biome_base * (biome_decay**level_group) * (sublevel_decay ** (sub_level - 1)))
    )
    state.enemies.obstacle_spawn_timer = base_spawn_rate

    # Get tier weights from config
    tier_weights = constants.obstacle.tier_weights
    if level <= 3:
        weights = getattr(tier_weights, 'level_1_3', [60, 28, 10, 2])
    elif level <= 6:
        weights = getattr(tier_weights, 'level_4_6', [45, 35, 15, 5])
    elif level <= 9:
        weights = getattr(tier_weights, 'level_7_9', [30, 35, 25, 10])
    elif level <= 12:
        weights = getattr(tier_weights, 'level_10_12', [20, 35, 30, 15])
    elif level <= 15:
        weights = getattr(tier_weights, 'level_13_15', [10, 30, 38, 22])
    else:
        weights = getattr(tier_weights, 'level_16_18', [5, 20, 45, 30])

    tier = random.choices([1, 2, 3, 4], weights=weights)[0]

    # Ottieni sprite del bioma per calcolare larghezza
    biome_obstacles_preview = get_biome_obstacles(level_group)
    new_sprite = biome_obstacles_preview.get(tier, OBSTACLE_SPRITE_T1)
    new_sprite_width = get_obstacle_sprite_width(new_sprite)

    # Mappa quali lane sono occupate (usa hitbox dinamica)
    occupied_lanes = set()
    for obs in state.enemies.obstacles:
        if obs['y_pos'] < 5:  # Solo ostacoli vicini al top
            occupied_lanes.update(get_obstacle_lanes(obs))

    # Trova posizioni valide per il nuovo ostacolo
    valid_start_lanes = []
    for start_lane in range(constants.layout.num_lanes):
        # Calcola quali lane occuperebbe il nuovo ostacolo in questa posizione
        lanes_needed = get_obstacle_hitbox_lanes(
            start_lane, new_sprite_width, constants.layout.lane_positions, constants.layout.num_lanes
        )
        if not lanes_needed & occupied_lanes:
            valid_start_lanes.append(start_lane)

    if not valid_start_lanes:
        state.enemies.obstacle_spawn_timer = max(5, base_spawn_rate // 4)
        return

    # Permetti più ostacoli consecutivi ai livelli alti (level 1-18)
    consecutive_limit = 2 + level // 4  # 2 at lv1, 3 at lv4, 4 at lv8, 5 at lv12, 6 at lv16
    if len(state.enemies.spawn_queue) >= consecutive_limit:
        obstacle_count = sum(
            1 for item in state.enemies.spawn_queue[-consecutive_limit:] if item.get('type') == 'obstacle'
        )
        if obstacle_count >= consecutive_limit:
            state.enemies.obstacle_spawn_timer = max(5, base_spawn_rate // 4)
            return

    lane = random.choice(valid_start_lanes)

    hp = obstacle_hp(tier, level)

    # Seleziona sprite casuale (variante + eventuale flip)
    sprite, flipped = get_random_obstacle_sprite(level_group, tier, allow_flip=True)
    sprite_height = len(sprite)
    sprite_width = get_obstacle_sprite_width(sprite)

    # Spawn fuori schermo: y negativo così entra gradualmente
    start_y = -sprite_height + 1

    # Assign unique ID to obstacle
    obstacle_id = state.enemies.obstacle_id_counter
    state.enemies.obstacle_id_counter += 1

    obstacle = {
        'id': obstacle_id,
        'lane': lane,
        'y_pos': start_y,
        'tier': tier,
        'hp': hp,
        'sprite_width': sprite_width,
        'sprite': sprite,  # Sprite specifica (variante + flip)
        'flipped': flipped,
    }
    # World hazards: obstacles that emerge mid-screen, peaks
    kind = hazards.obstacle_kind()
    if kind == 'emerging' and not hazards.place_emerging(obstacle):
        kind = None  # no room above the birds: it falls in from the top
    if kind:
        obstacle['kind'] = kind
    state.enemies.spawn_queue.append(
        {'type': 'obstacle', 'data': level_armor(enemy_stats.equip_obstacle(obstacle), level)}
    )


def _curve(name, level):
    """obstacle.level_curve.<name> at ``level`` (1-18; past the end: its last value)."""
    values = list(getattr(getattr(constants.obstacle, 'level_curve', None), name, None) or [])
    return values[min(len(values), max(1, level)) - 1] if values else None


def obstacle_hp(tier, level):
    """HP of a new obstacle of ``tier`` at ``level``: obstacle.hp_by_tier × the level's
    obstacle.level_curve.hp (before the hp_mult of its kind and world)."""
    hp_by_tier = constants.obstacle.hp_by_tier
    if isinstance(hp_by_tier, dict):
        base_hp = hp_by_tier.get(tier, hp_by_tier.get(str(tier), 5))
    else:
        base_hp = getattr(hp_by_tier, str(tier), 5)
    mult = _curve('hp', level)
    if mult is None:  # no curve: the old linear growth
        mult = 1.0 + (level - 1) * getattr(constants.obstacle, 'level_hp_multiplier', 0.1)
    return int(base_hp * mult)


def level_armor(obstacle, level):
    """An equipped obstacle gets the armor of its level (obstacle.level_curve.armor)."""
    armor = _curve('armor', level)
    if armor:
        obstacle['stats']['armor'] = enemy_stats.get(obstacle, 'armor') + armor
    return obstacle


def spawn_bat():
    """Bats come in waves (logic/waves.py); this makes the bats a wave sends."""
    from src.engine.logic import waves

    waves.update()


def new_bat(tier, world=None):
    """A new bat of ``tier`` for the current world (bat_enemy.worlds), coming in from the top."""
    world = world if world is not None else enemy_stats.world_table()
    hp = _bat_hp(tier, state.game.level)
    x_pos = random.randint(0, constants.layout.width - 8)
    low, high = list(world.get('height') or [3, 8])
    target_y = random.randint(int(low), max(int(low), min(int(high), constants.layout.starting_line - 3)))
    kind = enemy_stats.roll_kind(tier, world)
    if kind == 'diver':
        # Divers keep high, to have room for their dive
        low_f, high_f = list(world.get('dive_height') or [0.1, 0.3])
        screen = constants.layout.starting_line
        target_y = random.randint(max(1, int(screen * low_f)), max(2, int(screen * high_f)))
    elite, affixes = enemy_stats.roll_elite(kind)
    return enemy_stats.make_bat(tier, kind, x_pos, entry_row(kind), target_y, hp, affixes, elite=elite)


def entry_row(kind):
    """Row a bat comes in at: just above the top edge (spellcasters are 3 lines tall, others 2)."""
    return -(3 if kind == 'spellcaster' else 2) + 1


def _bat_hp(tier, level):
    """Base HP of a bat of ``tier`` at ``level`` (bat_enemy.hp_by_tier, + level_hp_multiplier per level)."""
    table = constants.bat_enemy.hp_by_tier
    if isinstance(table, dict):
        hp = table.get(tier, table.get(str(tier), 20))
    else:
        hp = getattr(table, str(tier), 20)
    return int(hp * (1 + (level - 1) * float(getattr(constants.bat_enemy, 'level_hp_multiplier', 0.0))))


def process_spawn_queue():
    """Process the spawn queue to actually spawn entities."""

    while state.enemies.spawn_queue:
        item = state.enemies.spawn_queue.pop(0)
        if item['type'] == 'obstacle':
            obstacle_data = item['data']

            # Check if swamp biome (level_group 4) - obstacles can have flowers
            if state.game.level_group == 4:
                maybe_add_flower_to_obstacle(obstacle_data)

            state.enemies.obstacles.append(obstacle_data)
            # Track obstacle discovery by tier
            tier = obstacle_data.get('tier', 1)
            tier_names = {1: 'TREE', 2: 'ROCK', 3: 'CLOUD', 4: 'BARRIER'}
            save_manager.discover_obstacle(tier_names.get(tier, 'TREE'))
        elif item['type'] == 'bat':
            state.enemies.bats.append(item['data'])
            if item['data'].get('elite'):
                bat = item['data']
                name = (
                    enemy_stats.affix_names(bat['affixes']) if bat.get('affixes') else str(bat.get('kind', '')).title()
                )
                notify(f'{name} bat', title='Elite!')
            # Track bat discovery by tier
            tier = item['data'].get('tier', 1)
            tier_names = {1: 'BASIC', 2: 'FAST', 3: 'DIVE', 4: 'BOSS'}
            save_manager.discover_bat(tier_names.get(tier, 'BASIC'))


def despawn_old_entities():
    """Remove entities that have been around too long."""
    now = clock.now()

    # Bats fly away after their linger stat (armored bats stay longer); wave bats stay to the end
    for bat in state.enemies.bats[:]:
        if id(bat) in state.special.frozen_enemies:
            continue  # frozen: it cannot fly away
        if bat.get('wave') is None and now - bat.get('spawn_ts', now) > enemy_stats.get(bat, 'linger'):
            state.enemies.bats.remove(bat)

    # Loot despawn after configured time
    loot_despawn = getattr(constants.loot, 'loot_despawn_time', 30)
    egg_despawn = getattr(constants.loot, 'egg_despawn_time', loot_despawn) + stats.flock('egg_time')
    for loot in state.items.loot_items[:]:
        lasts = egg_despawn if loot.get('type') == 'egg' and not loot.get('still') else loot_despawn
        if loot.get('falls'):
            lasts = float('inf')  # EGG cursor: gone at the start line only
        if now - loot.get('spawn_ts', now) > lasts or loot.get('y_pos', 0) < 0:
            events.emit('loot_expired', loot=loot)  # gone untaken (timed out or flown off the top)
            # Orange eggs kill their bird when they despawn (not woken in time)
            if loot.get('type') == 'orange_egg' and loot.get('y_pos') == constants.layout.starting_line:
                lane_x = loot.get('x_pos')
                for li in range(constants.layout.num_lanes):
                    if constants.layout.lane_positions[li] == lane_x:
                        for bi in range(constants.layout.num_balls):
                            if (
                                state.birds.random_lanes[bi] == li
                                and state.birds.colors[bi] == ORANGE
                                and state.birds.y[bi] == 999
                                and not state.birds.lost[bi]
                            ):
                                state.birds.lost[bi] = True
                                state.birds.y[bi] = constants.layout.height - 1
                                state.game.lives -= 1
                                events.emit('bird_lost', bird=bi, color=ORANGE, cause='egg expired')
                                # Check if a pending bird can now transform

                                check_pending_transforms(ORANGE)
                                if state.game.lives <= 0:
                                    state.game.game_over = True
                                break
                        break
            state.items.loot_items.remove(loot)
