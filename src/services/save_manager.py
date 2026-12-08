"""
Save/Load system for BVB game.
Handles serialization of complete game state to JSON files.
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from src.core import channel, state
from src.engine import clock

# Constants
SAVE_VERSION = "2.0"
MAX_SLOTS = 3
# Each channel keeps its own folder (src/core/channel.py): the saves, profile and settings of
# a canary or beta build never touch the release's
SAVE_DIR_NAME = channel.save_dir_name()


def _adopt_alpha_folder():
    """The canary took the alpha's place: its first start takes over the alpha's folder."""
    if channel.of() != channel.CANARY:
        return
    try:
        home = Path.home()
        if not (home / SAVE_DIR_NAME).exists() and (home / '.bvb-alpha').is_dir():
            (home / '.bvb-alpha').rename(home / SAVE_DIR_NAME)
    except OSError:
        pass


_adopt_alpha_folder()
SAVES_SUBDIR = "saves"


def get_save_directory():
    """Get the save directory, creating it if needed."""
    home = Path.home()
    save_dir = home / SAVE_DIR_NAME / SAVES_SUBDIR

    try:
        save_dir.mkdir(parents=True, exist_ok=True)
        return save_dir
    except (OSError, PermissionError):
        # Fallback to project directory
        fallback = Path.cwd() / "saves"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


def get_save_path(slot):
    """Get the full path for a save slot."""
    if slot == 0:
        filename = "autosave.json"
    else:
        filename = f"slot_{slot}.json"
    return get_save_directory() / filename


def get_default_settings_path():
    """Get the path for default settings file."""
    home = Path.home()
    settings_dir = home / SAVE_DIR_NAME
    try:
        settings_dir.mkdir(parents=True, exist_ok=True)
    except (OSError, PermissionError):
        settings_dir = Path.cwd()
    return settings_dir / "settings.json"


def get_discovery_path():
    """Get the path for discovery data file."""
    home = Path.home()
    discovery_dir = home / SAVE_DIR_NAME
    try:
        discovery_dir.mkdir(parents=True, exist_ok=True)
    except (OSError, PermissionError):
        discovery_dir = Path.cwd()
    return discovery_dir / "discovery.json"


def get_profile_path():
    """The meta-progression profile: gold, upgrades, global achievements."""
    home = Path.home()
    profile_dir = home / SAVE_DIR_NAME
    try:
        profile_dir.mkdir(parents=True, exist_ok=True)
    except (OSError, PermissionError):
        profile_dir = Path.cwd()
    return profile_dir / "profile.json"


def save_profile(profile):
    try:
        with open(get_profile_path(), 'w') as f:
            json.dump(profile, f, indent=2)
        return True
    except OSError:
        return False


def load_profile():
    """The saved profile, or a new one."""
    from src.engine.meta import new_profile

    path = get_profile_path()
    profile = new_profile()
    if path.exists():
        try:
            with open(path) as f:
                profile.update(json.load(f))
        except (OSError, ValueError):
            pass
    _refund_removed_upgrades(profile)
    return profile


# Upgrades taken out of the tree: the feathers spent on them come back (costs level by level)
REMOVED_UPGRADES = {'extra_life': (25, 60, 120)}


def _refund_removed_upgrades(profile):
    owned = profile.get('upgrades', {})
    for uid, costs in REMOVED_UPGRADES.items():
        level = int(owned.pop(uid, 0) or 0)
        if level:
            profile['gold'] = profile.get('gold', 0) + sum(costs[:level])


def save_discovery():
    """Save discovery data (persists across all saves)."""

    discovery_data = {
        'version': SAVE_VERSION,
        'birds': list(state.discovery.birds),
        'bats': list(state.discovery.bats),
        'obstacles': list(state.discovery.obstacles),
    }

    path = get_discovery_path()
    try:
        with open(path, 'w') as f:
            json.dump(discovery_data, f, indent=2)
        return True
    except OSError:
        return False


def wipe_progress():
    """Start the meta-progression over (SETTINGS > WIPE SAVE): feathers, upgrades, achievements,
    the save slots and the Birdpedia. Moved to ~/.bvb/backups/<date-time>/, never deleted;
    settings and recordings stay. Returns the backup folder (None when there was nothing)."""
    import shutil

    base = get_profile_path().parent
    found = [base / name for name in ('profile.json', 'saves', 'discovery.json') if (base / name).exists()]
    if not found:
        return None
    backup = base / 'backups' / datetime.now().strftime('%Y%m%d-%H%M%S')
    backup.mkdir(parents=True, exist_ok=True)
    for path in found:
        shutil.move(str(path), str(backup / path.name))
    state.meta.profile = load_profile()
    vars(state.discovery).update(vars(state._new_discovery()))  # in place: others hold it
    return backup


def load_discovery():
    """Load discovery data and apply to state.discovery."""

    path = get_discovery_path()
    if not path.exists():
        return False

    try:
        with open(path) as f:
            data = json.load(f)

        # Apply discovery data
        if 'birds' in data:
            state.discovery.birds = set(data['birds'])
        if 'bats' in data:
            state.discovery.bats = set(data['bats'])
        if 'obstacles' in data:
            state.discovery.obstacles = set(data['obstacles'])

        return True
    except (json.JSONDecodeError, OSError):
        return False


def discover_bird(bird_type_name):
    """Mark a bird type as discovered."""

    if bird_type_name not in state.discovery.birds:
        state.discovery.birds.add(bird_type_name)
        save_discovery()
        return True
    return False


def discover_bat(bat_type_name):
    """Mark a bat type as discovered."""

    if bat_type_name not in state.discovery.bats:
        state.discovery.bats.add(bat_type_name)
        save_discovery()
        return True
    return False


def discover_obstacle(obstacle_type_name):
    """Mark an obstacle type as discovered."""

    if obstacle_type_name not in state.discovery.obstacles:
        state.discovery.obstacles.add(obstacle_type_name)
        save_discovery()
        return True
    return False


def save_default_settings():
    """Save current settings as defaults for new games."""

    settings_data = {
        'version': SAVE_VERSION,
        'sfx_enabled': state.settings.sfx_enabled,
        'online_enabled': state.settings.online_enabled,
        'data_consent': state.settings.data_consent,
        'music_enabled': state.settings.music_enabled,
        'background_enabled': state.settings.background_enabled,
        'parallax_enabled': state.settings.parallax_enabled,
        'accessibility_enabled': state.settings.accessibility_enabled,
        'theme_enabled': state.settings.theme_enabled,
        'bounce_on_enter': state.settings.bounce_on_enter,
        'trigger_on_enter': state.settings.trigger_on_enter,
        'power_button': state.settings.power_button,
        'tutorial': state.settings.tutorial,
        'controls_profile': state.settings.controls_profile,
        'difficulty': state.settings.difficulty,
        'key_bindings': state.settings.key_bindings,
        'language': state.settings.language,
    }

    path = get_default_settings_path()
    try:
        with open(path, 'w') as f:
            json.dump(settings_data, f, indent=2)
        return True
    except OSError:
        return False


def load_default_settings():
    """Load default settings and apply to state.settings."""

    path = get_default_settings_path()
    if not path.exists():
        return False

    try:
        with open(path) as f:
            data = json.load(f)

        # Apply settings
        if 'sfx_enabled' in data:
            state.settings.sfx_enabled = data['sfx_enabled']
        if 'online_enabled' in data:
            state.settings.online_enabled = data['online_enabled']
        if data.get('data_consent') in (True, False):
            state.settings.data_consent = data['data_consent']
        # The music always starts on: it is turned off for the session in SETTINGS > SOUND
        state.settings.music_enabled = True
        if 'background_enabled' in data:
            state.settings.background_enabled = data['background_enabled']
        if 'parallax_enabled' in data:
            state.settings.parallax_enabled = data['parallax_enabled']
        if 'accessibility_enabled' in data:
            state.settings.accessibility_enabled = data['accessibility_enabled']
        if 'theme_enabled' in data:
            state.settings.theme_enabled = bool(data['theme_enabled'])
        for assist in ('bounce_on_enter', 'trigger_on_enter', 'power_button', 'tutorial'):
            if assist in data:
                setattr(state.settings, assist, bool(data[assist]))
        if 'difficulty' in data:
            state.settings.difficulty = data['difficulty']
        if data.get('controls_profile') in ('auto', 'keyboard', 'xbox', 'playstation', 'steamdeck'):
            state.settings.controls_profile = data['controls_profile']
        if data.get('language'):
            from src import i18n

            state.settings.language = data['language'] if data['language'] in i18n.LANGUAGES else None
        if 'key_bindings' in data:
            state.settings.key_bindings = data['key_bindings']

        return True
    except (json.JSONDecodeError, OSError):
        return False


def list_save_slots():
    """List all available save slots with metadata.

    Returns:
        dict: {slot_number: {exists, timestamp, score, level, ...}}
    """
    slots = {}
    for slot in range(MAX_SLOTS + 1):  # 0=autosave, 1-3=manual
        path = get_save_path(slot)
        if path.exists():
            try:
                with open(path) as f:
                    data = json.load(f)
                slots[slot] = {'exists': True, 'path': str(path), **data.get('metadata', {})}
            except (json.JSONDecodeError, KeyError):
                slots[slot] = {'exists': False, 'corrupted': True}
        else:
            slots[slot] = {'exists': False}
    return slots


def get_most_recent_save():
    """Find the most recent save slot by timestamp.

    Returns:
        int or None: Slot number of most recent save, or None if no saves exist
    """
    slots = list_save_slots()
    most_recent_slot = None
    most_recent_time = None

    for slot, info in slots.items():
        if info.get('exists') and 'timestamp' in info:
            try:
                ts = datetime.fromisoformat(info['timestamp'])
                if most_recent_time is None or ts > most_recent_time:
                    most_recent_time = ts
                    most_recent_slot = slot
            except (ValueError, TypeError):
                continue

    return most_recent_slot


def format_timestamp_display(iso_timestamp):
    """Format an ISO timestamp for display in menus.

    Args:
        iso_timestamp: ISO format timestamp string

    Returns:
        str: Formatted like "Jan 5, 14:30"
    """
    try:
        dt = datetime.fromisoformat(iso_timestamp)
        return dt.strftime("%b %d, %H:%M")
    except (ValueError, TypeError):
        return "???"


# Checkpoint saves (pause, boss defeated, leaving the game); headless runs turn them off
checkpoints_enabled = True


def checkpoint():
    """Save the game in the autosave slot at a moment worth coming back to."""
    if checkpoints_enabled and not state.ui.show_title and state.game.lives > 0:
        save_game(0)


def snapshot():
    """The current game as save data, JSON-ready (recordings of continued games keep one)."""
    return json.loads(json.dumps(build_save_data(), default=_json_serializer))


def save_game(slot=0):
    """Save the current game state to a slot.

    Args:
        slot: Save slot number (0=autosave, 1-3=manual)

    Returns:
        bool: True if save succeeded
    """
    save_data = build_save_data()

    # Write to file
    path = get_save_path(slot)
    try:
        with open(path, 'w') as f:
            json.dump(save_data, f, indent=2, default=_json_serializer)
        return True
    except OSError as e:
        print(f"Save failed: {e}")
        return False


def build_save_data():
    """Everything a save holds, as a dict."""
    return {
        'version': SAVE_VERSION,
        'timestamp': datetime.now().isoformat(),
        'metadata': _build_metadata(),
        'random_state': random.getstate(),
        'game_seed': getattr(state, 'game_seed', None),
        'birds': _namespace_to_dict(state.birds),
        'special': _special_to_dict(state.special),
        'enemies': _enemies_to_dict(state.enemies),
        'items': _namespace_to_dict(state.items),
        'powerups': _namespace_to_dict(state.powerups),
        'stat_modifiers': list(state.stats.modifiers),
        'enemy_layers': list(state.stats.enemy_layers),
        'pacts': list(state.stats.pacts),
        'choice': {
            'active': state.choice.active,
            'queue': list(state.choice.queue),
            'rerolls': state.choice.rerolls,
            'skips': state.choice.skips,
            'taken': list(state.choice.taken),
            'levels': dict(state.choice.levels),
        },
        'game': _build_game_dict(),
        'player': _build_player_dict(),
        'coop': {
            'active': bool(state.coop.active),
            'p2_lane': state.coop.p2.lane,
            'p2_selected': state.coop.p2.selected_lane,
            'choice_owner': state.coop.choice_owner,
        },
        'ui': _build_ui_dict(),
        'settings': _settings_to_dict(state.settings),
    }


def load_game(slot):
    """Load game state from a save slot.

    Args:
        slot: Save slot number

    Returns:
        bool: True if load succeeded
    """

    path = get_save_path(slot)
    if not path.exists():
        return False

    try:
        with open(path) as f:
            data = json.load(f)
        return apply_save_data(data)
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Load failed: {e}")
        return False


def apply_save_data(data):
    """Put the game in the state ``data`` (from build_save_data) describes. True if it could."""
    try:
        # Verify version compatibility
        version = data.get('version', '1.0')
        if not _is_version_compatible(version):
            return False

        # A clean state first: nothing of a previous game may linger
        state.init(data.get('game_seed'))

        # Restore random state first
        if 'random_state' in data:
            random.setstate(_deserialize_random_state(data['random_state']))

        # Restore game seed
        if 'game_seed' in data:
            state.game_seed = data['game_seed']

        # Game clock first: every saved timer is expressed in game time.
        # Saves made before the game clock existed hold wall-clock times.
        game_time = data.get('game', {}).get('game_time')
        if game_time is None:
            state.game.clock_offset = 0.0
        else:
            clock.resume_at(game_time)

        # Restore all namespaces
        _restore_birds(state.birds, data.get('birds', {}))
        _restore_special(state.special, data.get('special', {}))
        _restore_enemies(state.enemies, data.get('enemies', {}), keep_ages=game_time is not None)
        _restore_items(state.items, data.get('items', {}), keep_ages=game_time is not None)
        _restore_powerups(state.powerups, data.get('powerups', {}))
        state.stats.modifiers[:] = [
            {**m, 'target': m['target'] if m['target'] == 'flock' else int(m['target'])}
            for m in data.get('stat_modifiers', [])
        ]
        state.stats.version += 1
        state.stats.enemy_layers[:] = data.get('enemy_layers', [])
        state.stats.pacts[:] = data.get('pacts', [])
        saved_choice = data.get('choice') or {}
        state.choice.active = saved_choice.get('active')
        state.choice.queue[:] = saved_choice.get('queue', [])
        state.choice.rerolls = saved_choice.get('rerolls')
        state.choice.skips = saved_choice.get('skips')
        state.choice.taken[:] = saved_choice.get('taken', [])
        state.choice.levels = dict(saved_choice.get('levels', {}))
        _restore_game_state(data.get('game', {}))
        _restore_player_state(data.get('player', {}))
        coop = data.get('coop') or {}
        if coop.get('active'):
            # A CO-OP game goes on alone (a second player can be added from the pause menu):
            # no leaderboard for it any more
            state.coop.p2.lane = coop.get('p2_lane', state.coop.p2.lane)
            state.game.ranked = None
        _restore_ui_state(data.get('ui', {}))
        _restore_settings(data.get('settings', {}))

        # Saves made with the lane bugs of 2.4.1 and earlier: one bird per lane again
        from src.engine.logic.helpers import repair_lanes

        repair_lanes()

        # Reset transient state
        state.game.paused = False
        state.game.game_over = False
        state.game.quit_requested = False
        state.game.start_time = time.time()
        state.game.last_mile_update = time.time()
        state.player.last_space_state = False

        # Clear UI transient state
        state.ui.notifications = []
        state.ui.rebinding_control = None

        return True

    except (KeyError, TypeError) as e:
        print(f"Load failed: {e}")
        return False


def delete_save(slot):
    """Delete a save file."""
    path = get_save_path(slot)
    if path.exists():
        path.unlink()
        return True
    return False


# ============================================================================
# SERIALIZATION HELPERS
# ============================================================================


def _namespace_to_dict(ns):
    """Convert a SimpleNamespace to a dict, handling nested structures."""
    result = {}
    for key, value in vars(ns).items():
        if key.startswith('_'):
            continue
        if isinstance(value, SimpleNamespace):
            result[key] = _namespace_to_dict(value)
        else:
            result[key] = value
    return result


def _special_to_dict(special):
    """Convert special namespace, handling dict keys that are integers."""
    result = {}
    for key, value in vars(special).items():
        if key.startswith('_'):
            continue
        if isinstance(value, dict):
            # Convert int keys to strings for JSON
            result[key] = {str(k): v for k, v in value.items()}
        elif isinstance(value, list):
            result[key] = value
        else:
            result[key] = value
    return result


def _enemies_to_dict(enemies):
    """Convert enemies namespace."""
    return {
        'obstacles': list(enemies.obstacles),
        'obstacle_spawn_timer': enemies.obstacle_spawn_timer,
        'bats': list(enemies.bats),
        'bat_spawn_timer': enemies.bat_spawn_timer,
        'bat_wave': enemies.bat_wave,
        'waves': list(enemies.waves),
        'level_waves': enemies.level_waves,
        'wave_count': enemies.wave_count,
        'spawn_queue': list(enemies.spawn_queue),
        'right_panel_barriers': list(enemies.right_panel_barriers),
        'right_panel_barrier_timer': enemies.right_panel_barrier_timer,
        # This level's boss already beaten: it must not come back when the game is loaded (a boss
        # still being fought starts over instead)
        'boss_done': bool(enemies.boss_defeated or (enemies.boss_spawned and enemies.boss is None)),
    }


def _settings_to_dict(settings):
    """Convert settings namespace."""
    result = {}
    for key, value in vars(settings).items():
        if key.startswith('_'):
            continue
        result[key] = value
    return result


def _build_metadata():
    """Build save metadata for display in load menu."""

    level_display = f"{state.game.level_group}-{state.game.level_sub}"

    return {
        'score': int(state.game.score),
        'level': state.game.level,
        'level_display': level_display,
        'miles': round(state.game.miles, 1),
        'lives': state.game.lives,
        'timestamp': datetime.now().isoformat(),
    }


def _build_game_dict():
    """Build game state dict (excluding transient fields)."""

    return {
        'score': state.game.score,
        'momentum': state.game.momentum,
        'level': state.game.level,
        'level_group': state.game.level_group,
        'level_sub': state.game.level_sub,
        'speed': state.game.speed,
        'miles': state.game.miles,
        'lives': state.game.lives,
        'swaps_used': state.game.swaps_used,
        'frame_count': state.game.frame_count,
        'meta_applied': getattr(state.game, 'meta_applied', False),
        'run_upgrades': getattr(state.game, 'run_upgrades', None),
        'formation_target': getattr(state.game, 'formation_target', None),
        'mode': getattr(state.game, 'mode', 'normal'),
        'loop': getattr(state.game, 'loop', 1),
        'finale': bool(getattr(state.game, 'finale', False)),
        'ranked': getattr(state.game, 'ranked', 'solo'),
        'challenge': getattr(state.game, 'challenge', None),
        'challenge_rules': dict(getattr(state.game, 'challenge_rules', None) or {}),
        'cursor': getattr(state.game, 'cursor', 'NORMAL'),
        'cursor_jump_at': getattr(state.game, 'cursor_jump_at', None),
        'game_time': clock.now(),
    }


def _build_player_dict():
    """Build player state dict (excluding input state)."""

    return {
        'lane': state.player.lane,
        'selected_lane': state.player.selected_lane,
    }


def _build_ui_dict():
    """Build UI state dict (excluding transient notifications)."""

    return {
        'bg_offset': state.ui.bg_offset,
        'bg_mid_offset': state.ui.bg_mid_offset,
        'show_xp_overlay': state.ui.show_xp_overlay,
    }


def _json_serializer(obj):
    """Custom JSON serializer for special types."""
    if isinstance(obj, SimpleNamespace):
        return _namespace_to_dict(obj)
    if hasattr(obj, '__dict__'):
        return obj.__dict__
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _deserialize_random_state(state_data):
    """Convert JSON-serialized random state back to proper format."""
    # random.getstate() returns (version, state_tuple, gauss_next)
    # The state tuple needs to be converted back from list
    if isinstance(state_data, list) and len(state_data) == 3:
        return (state_data[0], tuple(state_data[1]), state_data[2])
    return state_data


def _is_version_compatible(version):
    """Check if save version is compatible with current game."""
    return version.startswith('2.')


# ============================================================================
# RESTORATION HELPERS
# ============================================================================


def _restore_birds(birds, data):
    """Restore birds namespace from dict."""
    for key in [
        'colors',
        'cols',
        'y',
        'vy',
        'speeds',
        'lost',
        'power_used',
        'power_uses',
        'random_lanes',
        'per_bird_xp',
        'transformed',
    ]:
        if key in data:
            setattr(birds, key, data[key])


def _restore_special(special, data):
    """Restore the special namespace: every saved field (dict keys that were bird indices back to ints)."""

    def key(k):
        return int(k) if isinstance(k, str) and k.lstrip('-').isdigit() else k

    for name, value in data.items():
        if isinstance(value, dict):
            setattr(special, name, {key(k): v for k, v in value.items()})
        else:
            setattr(special, name, value)


def _restore_enemies(enemies, data, keep_ages=False):
    """Restore enemies namespace from dict."""
    enemies.obstacles = data.get('obstacles', [])
    enemies.obstacle_spawn_timer = data.get('obstacle_spawn_timer', 0)
    enemies.bats = data.get('bats', [])
    enemies.bat_spawn_timer = data.get('bat_spawn_timer', 0)
    enemies.bat_wave = data.get('bat_wave')
    enemies.waves = list(data.get('waves') or ([enemies.bat_wave] if enemies.bat_wave else []))
    if enemies.bat_wave and enemies.waves and enemies.bat_wave['number'] == enemies.waves[-1]['number']:
        enemies.bat_wave = enemies.waves[-1]  # one object, as in the game
    enemies.level_waves = data.get('level_waves')
    enemies.wave_count = data.get('wave_count', 0)
    enemies.spawn_queue = data.get('spawn_queue', [])
    enemies.right_panel_barriers = data.get('right_panel_barriers', [])
    enemies.right_panel_barrier_timer = data.get('right_panel_barrier_timer', 0)
    enemies.boss_spawned = enemies.boss_defeated = bool(data.get('boss_done', False))

    if keep_ages:
        return
    # Old saves: wall-clock spawn times are meaningless now, restart their age
    current_time = clock.now()
    for bat in enemies.bats:
        if 'spawn_ts' in bat:
            # Keep the relative age of the bat
            bat['spawn_ts'] = current_time


def _restore_items(items, data, keep_ages=False):
    """Restore items namespace from dict."""
    items.loot_items = data.get('loot_items', [])

    if keep_ages:
        return
    # Old saves: wall-clock spawn times are meaningless now, restart their age
    current_time = clock.now()
    for loot in items.loot_items:
        if 'spawn_ts' in loot:
            loot['spawn_ts'] = current_time


def _restore_powerups(powerups, data):
    """Restore powerups namespace from dict."""
    for key in [
        'wide_cursor_active',
        'wide_cursor_until',
        'wide_cursor_lanes',
        'tailwind_active',
        'tailwind_until',
        'tailwind_up_bonus',
        'tailwind_down_penalty',
    ]:
        if key in data:
            setattr(powerups, key, data[key])


def _restore_game_state(data):
    """Restore game namespace from dict."""

    for key in [
        'score',
        'momentum',
        'level',
        'level_group',
        'level_sub',
        'speed',
        'miles',
        'lives',
        'swaps_used',
        'frame_count',
        'meta_applied',
        'run_upgrades',
        'formation_target',
        'mode',
        'loop',
        'finale',
        'ranked',
        'challenge',
        'challenge_rules',
        'cursor',
        'cursor_jump_at',
    ]:
        if key in data:
            setattr(state.game, key, data[key])
    if 'meta_applied' not in data:
        # Saves from before the meta progression: do not stack upgrades on them
        state.game.meta_applied = True
    if 'run_upgrades' not in data:
        state.game.run_upgrades = None  # saved before upgrades were frozen per run
    if 'formation_target' not in data:
        state.game.formation_target = None
    # For old saves without momentum, initialize it to score value
    if 'momentum' not in data and 'score' in data:
        state.game.momentum = data['score']


def _restore_player_state(data):
    """Restore player namespace from dict."""

    state.player.lane = data.get('lane', 4)
    state.player.selected_lane = data.get('selected_lane')


def _restore_ui_state(data):
    """Restore UI namespace from dict."""

    state.ui.bg_offset = data.get('bg_offset', 0)
    state.ui.bg_mid_offset = data.get('bg_mid_offset', 0)
    state.ui.show_xp_overlay = data.get('show_xp_overlay', False)


# What a saved game brings back of the settings: only what belongs to that game (it was
# played at its difficulty). Language, sound, graphics, controls and the rest are the
# player's, as set now (a save used to bring back all of them: the language it was saved in)
RUN_SETTINGS = ('difficulty',)


def _restore_settings(data):
    """Restore the settings of a saved game that belong to it (RUN_SETTINGS)."""

    for key in RUN_SETTINGS:
        if key in data:
            setattr(state.settings, key, data[key])
