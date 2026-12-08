"""Game constants, loaded from the configuration.

Each top-level section of the config becomes a namespace of this module:
``constants.layout.width``, ``constants.bat_enemy.hp_by_tier`` and so on.
Namespaces are updated in place when the difficulty changes, so modules may
keep references to them.
"""

from types import SimpleNamespace

from src.core import config as config_loader
from src.core import paths

# Load configuration (exits with a message if it cannot be used).
# This must happen before bird_types is imported: it selects the theme file.
config, args = config_loader.init_config()

# A build plays with the flags planned for it (tools/set_flags.py, src/core/season.py)
from src.core import season as _season  # noqa: E402

if _season.build_features() is not None:
    config['features'] = _season.build_features()

from src.entities.bird_types import BirdType, get_color_for_bird_type  # noqa: E402

SECTIONS = (
    'layout',
    'power_damage',
    'power_time',
    'swamp_flowers',
    'patchwork',
    'achievements',
    'run_reward',
    'merchant',
    'unlocks',
    'mastery',
    'cursors',
    'features',
    'online',
    'endless',
    'coop',
    'upgrades',
    'cards',
    'pacts',
    'enemy_stats',
    'elites',
    'birds',
    'timing',
    'notifications',
    'eggs',
    'bat_enemy',
    'obstacle',
    'wide_cursor',
    'tailwind',
    'dinosaur',
    'stealth',
    'clockwork',
    'glitch',
    'rainbow',
    'twister',
    'frosty',
    'poison',
    'berserk',
    'rock',
    'orange',
    'synergies',
    'hazards',
    'christmas',
    'timelapse',
    'progression',
    'combat',
    'loot',
    'game_over',
    'game',
    'prestige',
    'colors',
    'speed',
    'score',
    'levels',
    'background',
    'boss',
    'wind_boss',
    'jelly_boss',
    'tree_boss',
    'owl_boss',
    'difficulty',
    'bird_stats',
)

# Sections that have defaults when the config omits them
_SECTION_DEFAULTS = {
    'background': {'enabled': True, 'parallax': True},
}

# Tables looked up with .get(): they must stay dicts even if their keys are strings
_DICT_ATTRIBUTES = (
    ('prestige', 'modifiers'),
    ('bat_enemy', 'hp_by_tier'),
    ('obstacle', 'max_hp_by_tier'),
    ('eggs', 'rarity_candidates'),
)

# Difficulty index (0=EASY, 1=NORMAL, 2=HARD, 3=HELL) -> override file.
# NORMAL is the base configuration itself.
DIFFICULTY_CONFIG_FILES = {
    0: 'config_easy.yml',
    2: 'config_hard.yml',
    3: 'config_hell.yml',
}

# Sections a difficulty preset may override (eggs: which bird hatches at each rarity)
DIFFICULTY_SECTIONS = ('game', 'bat_enemy', 'obstacle', 'progression', 'speed', 'score', 'eggs')

# Fallback transform limits when the config has no transform.limits table
_DEFAULT_TRANSFORM_LIMITS = {BirdType.YELLOW: 5, BirdType.RED: 3, BirdType.BLUE: 2}

# Colour limits are keyed by bird colour code, not by config key
transform = SimpleNamespace(limits={})

for _name in SECTIONS:
    globals()[_name] = SimpleNamespace()


def _namespace_to_dict(value):
    """Plain-dict view of a namespace (or of namespaces nested one level in a dict)."""
    if isinstance(value, SimpleNamespace):
        return dict(vars(value))
    if isinstance(value, dict):
        return {k: dict(vars(v)) if isinstance(v, SimpleNamespace) else v for k, v in value.items()}
    return value


def _apply(merged):
    """Populate every namespace from a full configuration mapping."""
    module = globals()
    for name in SECTIONS:
        config_loader.reset_namespace(module[name], merged.get(name, _SECTION_DEFAULTS.get(name, {})))

    for section, attr in _DICT_ATTRIBUTES:
        namespace = module[section]
        if hasattr(namespace, attr):
            setattr(namespace, attr, _namespace_to_dict(getattr(namespace, attr)))

    # YAML has no tuples: colours arrive as lists
    colors = module['colors']
    for attr in ('bats_base_rgb', 'obstacles_base_rgb'):
        if isinstance(getattr(colors, attr, None), list):
            setattr(colors, attr, tuple(getattr(colors, attr)))

    limits = merged.get('transform', {}).get('limits') or _DEFAULT_TRANSFORM_LIMITS
    transform.limits = {
        get_color_for_bird_type(getattr(BirdType, bird_type)): limit
        for bird_type, limit in limits.items()
        if hasattr(BirdType, bird_type)
    }


def compose(difficulty_index=1, base=None, overrides=None):
    """The configuration for a game: base config, difficulty preset, overrides.

    Args:
        difficulty_index: 0=EASY, 1=NORMAL, 2=HARD, 3=HELL
        base: configuration mapping to start from (default: the one loaded at startup)
        overrides: mapping merged last, e.g. {'bat_enemy': {'max_on_screen': 3}}
    """
    merged = config if base is None else base
    override_file = DIFFICULTY_CONFIG_FILES.get(difficulty_index)
    if override_file:
        path = paths.find(override_file)
        if path:
            preset = config_loader.load_yaml(path)
            merged = config_loader.deep_merge(merged, {k: v for k, v in preset.items() if k in DIFFICULTY_SECTIONS})
    if overrides:
        merged = config_loader.deep_merge(merged, overrides)
    return merged


def configure(difficulty_index=1, base=None, overrides=None):
    """Apply a composed configuration to every namespace of this module (in place)."""
    _apply(compose(difficulty_index, base, overrides))


def reload_for_difficulty(difficulty_index):
    """Re-apply the configuration with the overrides of a difficulty preset.

    Args:
        difficulty_index: 0=EASY, 1=NORMAL, 2=HARD, 3=HELL
    """
    configure(difficulty_index)


_apply(config)
