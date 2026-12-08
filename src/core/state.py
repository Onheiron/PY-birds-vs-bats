"""Mutable game state, organised in namespaces.

Import as ``from src.core import state`` and access ``state.birds.colors``,
``state.game.score`` and so on.

Every namespace is described once, by a ``_new_*`` factory holding its default
values. ``init()`` rebuilds the per-session namespaces from those factories, so
nothing can leak from one game into the next; ``settings`` and ``discovery``
deliberately survive across games.
"""

import random
import time
from types import SimpleNamespace

from src.core import constants
from src.entities.bird_types import BirdType, get_color_for_bird_type, get_default_speed

# Game seed for deterministic RNG (set on new game, saved/restored on load)
game_seed = None


# ============================================================================
# BIRDS STATE (organized as namespace)
# ============================================================================
def _new_birds():
    return SimpleNamespace(
        colors=[],
        cols=[],
        y=[],
        vy=[],
        speeds=[],
        lost=[],
        power_used=[],
        power_uses=[],
        random_lanes=[],  # Current physical lane
        home_lanes=[],  # "Home" lane - where bird would end up following portals down
        per_bird_xp=[],
        transformed=[],
        pending_transform=[],  # Bird wants to transform but can't (limit reached) - stores target color
        portal_cooldown={},  # {bird_idx: frame_until_can_teleport_again}
    )


# ============================================================================
# SPECIAL BIRDS STATE (organized as namespace)
# ============================================================================
def _new_special():
    return SimpleNamespace(
        xp_carry={},  # bird -> fraction of an XP point not credited yet
        # Red bird projectiles
        red_projectiles=[],
        # Speed boosts
        speed_boosts={},
        scared_push={},  # bird -> extra fall speed while scared (the scarer's fear_push)
        fx=[],  # short visual cues (src/engine/fx.py)
        zombies={},  # zombie bird -> {'raised', 'owner', 'fear', 'bite', 'passed', 'vy'} (bat_abilities)
        # Dive fall boosts (from diver bats in diving state)
        dive_fall_boosts={},
        # Bounce sprint: bird -> game time when it ends
        sprint_until={},
        cursor_boost_until={},  # BOUNCY cursor: bird -> game time its sprint (and no fear) ends
        cursor_launched={},  # BOUNCY cursor: birds launched like a phoenix (until the ceiling)
        # Dinosaur
        dinosaur_up_presses={},
        # Scared birds
        scared_birds={},
        # Stunned birds (from obstacle collision - short duration, no speed boost)
        stunned_birds={},
        # Frozen birds (from Tree Boss blue flower)
        # {bird_idx: {'thaw_attempts_needed': int, 'thaw_attempts_done': int}}
        frozen_birds={},
        # Poisoned birds (from Tree Boss green flower)
        # {bird_idx: {'death_time': float, 'cure_attempts_needed': int, 'cure_attempts_done': int}}
        poisoned_birds={},
        # Bleeding birds (from Tree Boss red flower)
        # {bird_idx: {'end_time': float}} - press UP = instant death
        bleeding_birds={},
        # Stealth
        stealth_timers={},  # bird -> game time its tangible power ends
        # Clockwork
        clockwork_charge={},  # bird_idx -> current charge (0-3)
        clockwork_last_decay={},  # bird_idx -> timestamp of last decay
        # Cookie
        cookie_crumbs_made={},
        # Purple bird charging state
        purple_state=[],
        purple_primed_frame=[],
        purple_charge_started_frame=[],
        purple_saved_vy=[],
        purple_miss_count=[],
        purple_just_fired_frames=[],
        purple_hold_counter=[],
        # Global UP counters
        up_hold_counter=0,
        up_miss_counter=0,
        # Track last UP press time (for Purple hold-to-charge)
        last_up_time=0.0,
        # Rainbow bird state
        rainbow_charge={},  # bird_idx -> charge level (0-100)
        rainbow_last_decay={},  # bird_idx -> timestamp of last decay
        # Twister bird state
        twister_tailwind={},  # bird_idx -> {'end_time': float, 'lanes': [int]}
        # Status effect birds (power boost mode)
        frosty_boosted={},  # bird_idx -> end_time (60% freeze mode)
        poison_boosted={},  # bird_idx -> end_time (60% poison mode)
        berserk_boosted={},  # bird_idx -> end_time (60% bleed mode)
        rock_state={},  # bird_idx -> {'inertia', 'fall_start'} (src/engine/logic/rock.py)
        rock_boosted={},  # bird_idx -> end_time (boosted push mode)
        rock_prev_speeds={},  # bird_idx -> original speed before ROCK boost
        # Enemy debuffs (NEW - applied by birds to enemies)
        frozen_enemies={},  # enemy_id -> {'end_time': float, 'type': 'bat'|'obstacle'}
        poisoned_enemies={},  # enemy_id -> {'end_time': float, 'last_tick': float}
        bleeding_enemies={},  # enemy_id -> {'end_time': float, 'last_tick': float}
    )


# ============================================================================
# ENEMIES STATE (organized as namespace)
# ============================================================================
def _new_enemies():
    return SimpleNamespace(
        obstacles=[],
        obstacle_spawn_timer=0,
        obstacle_id_counter=0,  # Unique ID counter for obstacles
        bats=[],
        bat_spawn_timer=0,
        bat_wave=None,  # the latest bat wave (logic/waves.py)
        waves=[],  # every wave planned and not dead yet, oldest first
        level_waves=None,  # {'level', 'planned', 'next_at'}: the waves of the current level
        wave_count=0,  # waves so far
        spawn_queue=[],
        # Mini bats that hide in tier 3+ obstacles
        mini_bats=[],  # Active mini bats on screen
        hidden_mini_bats={},  # Mini bats hidden in obstacles: {obstacle_id: [mini_bat, ...]}
        # Decorative barriers in right panel (no collision)
        right_panel_barriers=[],
        right_panel_barrier_timer=0,
        # Mountain Range cloud banks (foreground fog)
        cloud_banks=[],
        bat_uid=0,  # last id given to a bat
        cloud_spawn_timer=0,
        # Boss state (end of biome bosses)
        boss=None,  # None or dict with boss data
        boss_spawned=False,  # True if boss has been spawned this level
        boss_defeated=False,  # True if boss was defeated
        # Cave portals (biome 5) - always spawn in pairs
        # Each portal: {'x_pos': int, 'y_pos': int, 'pair_id': int, 'portal_idx': 0 or 1}
        portals=[],
        portal_spawn_timer=0,
        portal_pair_counter=0,  # Unique ID for portal pairs
    )


# ============================================================================
# ITEMS STATE (organized as namespace)
# ============================================================================
def _new_items():
    return SimpleNamespace(loot_items=[])


# ============================================================================
# SPELL EFFECTS STATE (from spellcaster bats)
# ============================================================================
def _new_hazards():
    return SimpleNamespace(
        # World hazards (src/engine/hazards.py)
        lane_winds={},  # lane -> {'end', 'tail', 'strength'}
        next_wind=None,
        stalactite_warnings=[],  # [{'lane', 'falls_at'}]
        next_stalactite=None,
        light_until=0.0,  # firefly light in the dark world
        world_seen=None,  # the world whose intro was shown
        # The Christmas challenge (src/engine/winter.py)
        snow=None,  # rows of snow per lane (made on the first tick)
        snow_target=None,
        snow_until=0.0,
        snow_duration=0.0,  # this snowfall's (by world)
        snow_melt=0.0,  # seconds a row of it takes to melt
        next_snow=None,
        next_blizzard=None,
        gift_at={},  # Santa -> game time of its last gift
    )


def _new_spells():
    return SimpleNamespace(
        # Silence spell - lanes where bird powers are disabled
        # {lane_index: {'end_time': float, 'caster_tier': int}}
        silenced_lanes={},
        # Repugnant wind spell - reverse tailwind effect on lanes
        # {lane_index: {'end_time': float, 'speed_boost': int, 'speed_nerf': int}}
        repugnant_wind_lanes={},
        # Exile spell - pending swaps
        # [{'swap_time': float, 'bird_a_idx': int, 'bird_b_idx': int or None}]
        pending_exiles=[],
    )


# ============================================================================
# POWER-UPS STATE (organized as namespace)
# ============================================================================
def _new_powerups():
    return SimpleNamespace(
        wide_cursor_active=False,
        wide_cursor_until=0.0,  # game-clock time it ends
        wide_cursor_lanes=1,
        tailwind_active=False,
        tailwind_until=0.0,  # game-clock time it ends
        tailwind_up_bonus=0,
        tailwind_down_penalty=0,
        # Timelapse effect (slows game tick)
        timelapse_active=False,
        timelapse_end_time=0.0,  # Unix timestamp when timelapse ends (real time)
        timelapse_slowdown=1.0,  # Multiplier: 2.0 = game runs at half speed
        # Wind Boss effects
        wind_boss_up_bonus=0,
        wind_boss_down_penalty=0,
    )


# ============================================================================
# GAME STATE (organized as namespace)
# ============================================================================
def _new_game():
    return SimpleNamespace(
        score=0,  # Total score (never decreases)
        momentum=getattr(constants.speed, 'starting_momentum', 100),  # Momentum (from config)
        level=1,  # Level as milestone (1-18, displayed as 1-1 to 6-3)
        meta_applied=False,  # upgrades of the meta progression applied to this run
        run_upgrades=None,  # upgrade levels this run started with: bought later, they wait for a new run
        formation_target=None,  # the formation the auto-formation aims at (None: the profile's choice)
        level_group=1,  # Group number (1-6)
        level_sub=1,  # Sub-level within group (1-3)
        speed=1,  # Speed level (1-10) - controls game pace
        miles=0.0,  # Miles traveled (accumulated over time based on speed)
        lives=5,
        game_over=False,
        quit_requested=False,  # True quando l'utente esce con Q/CTRL+C
        swaps_used=0,
        paused=False,
        frame_count=0,
        start_time=None,
        clock_offset=0.0,  # wall-clock seconds spent paused (see src/engine/clock.py)
        last_mile_update=None,  # Timestamp for mile calculation
        mode='normal',  # 'normal', 'endless' (src/engine/endless.py) or 'challenge' (challenge.py)
        challenge=None,  # the weekly challenge's id, in a challenge game
        challenge_rules={},  # its rules: 'birds' {kind: weight} from the eggs, 'flock' [9 kinds]
        loop=1,  # endless: how many times round the six worlds (1: the first)
        finale=False,  # the end of the sixth world was reached (the ENDLESS / FINISH choice offered)
        won=False,  # finished at the end of the sixth world
        ranked='solo',  # its leaderboards: 'solo', 'coop' (two players all along) or None (players changed)
        cursor='NORMAL',  # the special cursor of this run (src/engine/cursors.py)
        cursor_jump_at=None,  # GLITCH cursor: game time of its next jump
    )


# ============================================================================
# PLAYER STATE (organized as namespace)
# ============================================================================
def _new_stats():
    return SimpleNamespace(
        # Stat modifiers from cards, boosts and pacts (see src/engine/stats.py)
        modifiers=[],
        version=0,  # bumped whenever modifiers change, to refresh cached stats
        # Extra stat layers applied to every enemy spawning from now on (pacts)
        enemy_layers=[],
        # Pacts accepted this run (ids), in order
        pacts=[],
    )


def _new_choice():
    return SimpleNamespace(
        # The choice on screen (game stopped) or None; see src/engine/choices.py
        active=None,
        # Choices waiting their turn (an egg picked up during a pact, two eggs at once...)
        queue=[],
        # Egg offers that can still be rerolled / skipped this run (cards.rerolls / cards.skips)
        rerolls=None,
        skips=None,
        # Cards and pacts taken this run: [{'id', 'name', 'kind', 'rarity'}] (the FLOCK menu lists them)
        taken=[],
        # Level of each card type followed this run: {card id: times taken} (see cards.card_levels)
        levels={},
    )


def _new_player():
    return SimpleNamespace(lane=2, selected_lane=None, last_space_state=False)


def _new_coop():
    """CO-OP (src/engine/coop.py): the second player's cursor and who touched each bird last."""
    return SimpleNamespace(
        active=False,  # two players in this game
        online=None,  # None (one machine), 'host' or 'guest'
        p2=SimpleNamespace(lane=6, selected_lane=None, last_space_state=False),
        last_touch={},  # bird -> 1 or 2: the player who bounced or swapped it last
        egg_owners=[],  # who picks the cards of each egg taken and not offered yet (in order)
        choice_owner=1,  # the player who picks the cards on screen
        desync=False,  # online: the two games differed once (src/engine/lockstep.py)
        acting=1,  # the player whose key is being handled
    )


# ============================================================================
# UI STATE (organized as namespace)
# ============================================================================
def _new_ui():
    return SimpleNamespace(
        show_xp_overlay=False,
        last_recording=None,  # path of the recording of the last game (src/engine/recorder.py)
        tip=None,  # the tutorial tip on screen (src/engine/tutorial.py), or None
        page_scroll={},  # text page -> first line shown (long pages scroll with UP / DOWN)
        # Parallax background layers (3 layers with different speeds)
        bg_offset=0,  # Slowest layer (original tree pattern)
        bg_mid_offset=0,  # Middle layer (∧ symbols, intermediate speed)
        # Cave shimmer effect - particles that fade in/out from darkness
        # Dict of {(x, y): brightness} where brightness is 0.0 (dark) to 1.0 (bright)
        cave_shimmer={},
        # Notifications: list of dicts with {title, text, expire_frame}
        # New notifications insert at index 0 (top), old ones at end (bottom)
        notifications=[],
        # Menu navigation: [[screen_id, cursor], ...], root first ('title' or 'pause').
        # See src/engine/menus.py.
        menu_stack=[],
        # Control waiting for a new key on the CONTROLS screen (e.g. 'MOVE_LEFT')
        rebinding_control=None,
        show_title=True,  # True when on title screen
    )


# ============================================================================
# SETTINGS STATE (runtime settings that can be toggled)
# ============================================================================
def _new_settings():
    return SimpleNamespace(
        # Sound settings
        sfx_enabled=True,
        language=None,  # 'en', 'it' or 'ja' (src/i18n); None: the computer's language when the game has it
        online_enabled=True,  # send finished games to the online leaderboards
        # The answer to the ONLINE question at the first start: None (not asked yet), True or False
        data_consent=None,
        music_enabled=True,
        # Graphics settings
        background_enabled=True,
        parallax_enabled=True,
        accessibility_enabled=False,
        # The seasonal look (src/engine/winter.py), while its flag is on: SETTINGS > GRAPHICS > THEME
        theme_enabled=True,
        # Cursor assists (off by default): moving onto a lane bounces its falling
        # birds (bounce_on_enter) or acts as UP on it, bounce or power (trigger_on_enter)
        bounce_on_enter=False,
        trigger_on_enter=False,
        # Powers on their own button (X on a gamepad, DOWN on the keyboard) instead of UP on a
        # rising bird: UP then only bounces
        power_button=False,
        # Tutorial tips (src/engine/tutorial.py): shown once each, the first runs
        tutorial=True,
        # Labels of the controls in the hints: auto (the device used last), keyboard,
        # xbox, playstation, steamdeck (src/ui/controls.py)
        controls_profile='auto',
        # Difficulty: 0=EASY, 1=NORMAL, 2=HARD, 3=HELL
        difficulty=1,
        # Key bindings (can be remapped)
        key_bindings={
            'MOVE_LEFT': 'LEFT',
            'MOVE_RIGHT': 'RIGHT',
            'BOUNCE': 'UP',
            'SWAP': 'SPACE',
        },
        # Flag to track if settings have been initialized from config
        _initialized=False,
    )


# ============================================================================
# DISCOVERY STATE (tracks what the player has discovered)
# ============================================================================
def _new_discovery():
    return SimpleNamespace(
        # Bird types discovered (set of bird type names)
        birds=set(),
        # Bat types discovered (set of bat type names)
        bats=set(),
        # Obstacle types discovered (set of obstacle type names)
        obstacles=set(),
    )


# ============================================================================
# NAMESPACES
# ============================================================================
birds = _new_birds()
special = _new_special()
enemies = _new_enemies()
items = _new_items()
spells = _new_spells()
hazards = _new_hazards()
powerups = _new_powerups()
game = _new_game()
player = _new_player()
coop = _new_coop()
stats = _new_stats()
# Meta progression (src/engine/meta.py): the profile outlives games
meta = SimpleNamespace(
    profile=None,
    run=None,
    run_gold=0,
    run_achievements=[],
    paid_level=0,
    finished=True,
    world_start=None,
    boss_start_lost=None,
)
choice = _new_choice()
ui = _new_ui()
settings = _new_settings()
discovery = _new_discovery()

# Rebuilt from their defaults at the start of every game
_SESSION_FACTORIES = (
    (birds, _new_birds),
    (special, _new_special),
    (enemies, _new_enemies),
    (items, _new_items),
    (spells, _new_spells),
    (hazards, _new_hazards),
    (powerups, _new_powerups),
    (game, _new_game),
    (player, _new_player),
    (coop, _new_coop),
    (stats, _new_stats),
    (choice, _new_choice),
)

# UI fields owned by the application rather than by a game: a new game keeps them
_UI_KEPT_ACROSS_GAMES = ('show_title', 'menu_stack', 'last_recording')

# Per-bird lists in ``special`` (one slot per bird) and their initial value
_PURPLE_BIRD_LISTS = {
    'purple_state': 0,
    'purple_primed_frame': 0,
    'purple_charge_started_frame': 0,
    'purple_saved_vy': None,
    'purple_miss_count': 0,
    'purple_just_fired_frames': 0,
    'purple_hold_counter': 0,
    'purple_hold_time': 0.0,  # when UP was last held on its lane (game time)
}


def _reset(namespace, factory, keep=()):
    """Restore a namespace to its defaults in place (references stay valid)."""
    defaults = vars(factory())
    for name in keep:
        defaults.pop(name, None)
    vars(namespace).update(defaults)


# What other modules keep of the current game outside these namespaces: reset by init too
_GAME_RESETS = []


def on_new_game(reset):
    """Have ``reset()`` called at the start of every game (state.init), so that nothing a
    module remembers of a game reaches the next one (or a replay)."""
    _GAME_RESETS.append(reset)
    return reset


def init(seed=None, flock=None):
    """Start a new game: reset every per-session namespace and deal the flock.

    Args:
        seed: Optional seed for RNG. If None, generates a new one based on current time.
    """
    global game_seed

    # Generate or use provided seed for deterministic gameplay
    if seed is None:
        game_seed = int(time.time() * 1000) % (2**32)
    else:
        game_seed = seed
    random.seed(game_seed)

    for namespace, factory in _SESSION_FACTORIES:
        _reset(namespace, factory)
    _reset(ui, _new_ui, keep=_UI_KEPT_ACROSS_GAMES)
    for reset in _GAME_RESETS:
        reset()
    game.start_time = time.time()

    layout = constants.layout
    num_birds = layout.num_balls
    formation = list(constants.birds.default_formation[:num_birds])
    # Pad with YELLOW if the formation is shorter than the number of birds
    formation += [BirdType.YELLOW] * (num_birds - len(formation))
    # The lanes the player set (FLOCK > FORMATIONS, the first): which bird starts in which lane
    lanes = None
    if meta.profile is not None:
        from src.engine import meta as meta_progression

        lanes = meta_progression.formation()
        # The starting birds (mastered ones among them: src/engine/mastery.py), lanes or not
        formation = meta_progression.start_flock() or formation
    if lanes:
        formation = lanes
    if meta.profile is not None:
        from src.engine import cursors

        game.cursor = cursors.chosen()
        formation = cursors.start_flock(formation, game.cursor)  # its banned birds: Yellows
    if flock:  # a weekly challenge's starting flock: the same for everyone
        formation = list(flock)[:num_birds] + [BirdType.YELLOW] * (num_birds - len(flock))

    birds.colors = [get_color_for_bird_type(bird_type) for bird_type in formation]
    birds.speeds = [get_default_speed(bird_type) for bird_type in formation]

    # Randomize which bird goes to which lane
    birds.random_lanes = list(range(layout.num_lanes))
    if constants.birds.randomize_lanes and not lanes:  # set lanes: bird i in lane i
        random.shuffle(birds.random_lanes)
    # Home lanes start same as random_lanes (where bird would go following portals down)
    birds.home_lanes = birds.random_lanes.copy()

    # Positions and velocities: everyone starts on the starting line, rising
    layout.starting_line = layout.height - 4
    birds.cols = [layout.lane_positions[birds.random_lanes[i]] for i in range(num_birds)]
    birds.y = [layout.starting_line] * num_birds
    birds.vy = [-1] * num_birds
    birds.lost = [False] * num_birds
    birds.power_used = [False] * num_birds
    birds.power_uses = [0] * num_birds
    birds.per_bird_xp = [0] * num_birds
    birds.transformed = [False] * num_birds
    birds.pending_transform = [None] * num_birds  # None or target color

    for name, initial in _PURPLE_BIRD_LISTS.items():
        setattr(special, name, [initial] * num_birds)

    # Runtime settings start from the config, once: later changes are the player's
    if not settings._initialized:
        settings.background_enabled = getattr(constants.background, 'enabled', True)
        settings.parallax_enabled = getattr(constants.background, 'parallax', True)
        settings._initialized = True
