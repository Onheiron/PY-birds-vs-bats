"""Configuration files, schema validation and difficulty presets."""

import subprocess
import sys

import pytest

from src.core import config, constants
from tests.conftest import ROOT

SHIPPED_CONFIGS = [
    'config.yml',
    'config.sample.yml',
    'config_easy.yml',
    'config_hard.yml',
    'config_hell.yml',
    'hardmode.yml',
]


@pytest.fixture
def normal_difficulty():
    yield
    constants.reload_for_difficulty(1)


@pytest.mark.parametrize('name', SHIPPED_CONFIGS)
def test_shipped_config_loads_and_validates(name):
    loaded = config.load_config(name)
    # Partial files are merged over the defaults, so every section is present
    assert {'layout', 'birds', 'timing', 'bat_enemy', 'obstacle', 'speed', 'levels', 'boss'} <= set(loaded)
    assert loaded['layout']['width'] > 0


def test_schema_is_up_to_date():
    result = subprocess.run(
        [sys.executable, str(ROOT / 'tools' / 'gen_config_schema.py'), '--check'], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr


def test_deep_merge_overrides_nested_values_without_touching_base():
    base = {'a': {'x': 1, 'y': 2}, 'b': [1, 2]}
    merged = config.deep_merge(base, {'a': {'y': 3}, 'b': [9]})
    assert merged == {'a': {'x': 1, 'y': 3}, 'b': [9]}
    assert base == {'a': {'x': 1, 'y': 2}, 'b': [1, 2]}


@pytest.mark.parametrize(
    'override, expected',
    [
        ({'layuot': {'width': 10}}, 'layuot'),
        ({'layout': {'width': 'wide'}}, 'layout -> width'),
        ({'bat_enemy': {'hp_by_tier': {1: 'lots'}}}, 'hp_by_tier'),
    ],
)
def test_invalid_config_is_rejected_with_location(override, expected):
    broken = config.deep_merge(config.load_config('config.yml'), override)
    with pytest.raises(config.ConfigError, match=expected):
        config.validate(broken)


def test_custom_config_is_merged_over_defaults(tmp_path):
    custom = tmp_path / 'mine.yml'
    custom.write_text('bat_enemy:\n  max_on_screen: 1\n', encoding='utf-8')
    loaded = config.load_config(str(custom))
    assert loaded['bat_enemy']['max_on_screen'] == 1
    assert loaded['bat_enemy']['hp_by_tier'] == config.load_config('config.yml')['bat_enemy']['hp_by_tier']


def test_missing_and_malformed_config_raise(tmp_path):
    with pytest.raises(config.ConfigError, match='not found'):
        config.load_config(str(tmp_path / 'nope.yml'))
    bad = tmp_path / 'bad.yml'
    bad.write_text('layout: [unclosed', encoding='utf-8')
    with pytest.raises(config.ConfigError, match='not valid YAML'):
        config.load_config(str(bad))


def test_unknown_cli_options_are_ignored():
    args = config.parse_args(['--config', 'x.yml', '--co', '-q', 'tests'])
    assert args.config == 'x.yml'
    assert args.theme == 'theme.yml'


def test_namespace_conversion_keeps_numeric_tables_as_dicts():
    from types import SimpleNamespace

    ns = SimpleNamespace()
    config.apply_to_namespace(ns, {'a': {'b': 1}, 'tiers': {1: 10, 2: 20}})
    assert ns.a.b == 1
    assert ns.tiers == {1: 10, 2: 20}


def test_difficulty_presets_apply_and_revert(normal_difficulty):
    layout = constants.layout
    normal_hp = dict(constants.bat_enemy.hp_by_tier)
    assert constants.game.life_recovery_on_spawn is True

    constants.reload_for_difficulty(2)  # HARD = SURVIVAL: no life recovery
    assert constants.game.life_recovery_on_spawn is False
    assert constants.bat_enemy.hp_by_tier == normal_hp

    constants.reload_for_difficulty(3)  # HELL
    assert constants.game.difficulty_name == 'LEGENDARY'
    assert constants.bat_enemy.hp_by_tier[1] > normal_hp[1]

    constants.reload_for_difficulty(0)  # EASY
    assert constants.bat_enemy.hp_by_tier[1] < normal_hp[1]

    constants.reload_for_difficulty(1)
    assert constants.bat_enemy.hp_by_tier == normal_hp
    assert constants.game.life_recovery_on_spawn is True
    # Namespaces are updated in place: references held by other modules stay valid
    assert constants.layout is layout


def test_difficulty_presets_change_the_birds_not_the_egg_rarities(normal_difficulty):
    eggs = constants.eggs.rarity_candidates
    weights = vars(constants.cards.rarity_weights).copy()
    constants.reload_for_difficulty(3)
    assert constants.eggs.rarity_candidates != eggs  # LEGENDARY: its own birds at each rarity
    assert vars(constants.cards.rarity_weights) == weights


def test_stat_sheets_tool_prints_every_bird_and_enemy():
    import subprocess
    import sys

    out = subprocess.run([sys.executable, 'tools/stat_sheets.py'], capture_output=True, text=True, check=True).stdout
    for name in ('Yellow', 'Dinosaur', 'Rock', 'Armored T4', 'Spellcaster T2', 'Barrier T4'):
        assert f'| {name} |' in out


def test_difficulties_change_the_bats_of_every_world():
    from src.core import constants
    from src.engine import enemy_stats

    def bats(difficulty):
        constants.configure(difficulty)
        return [enemy_stats.world_table(w)['max_bats'] for w in range(1, 7)]

    try:
        normal, easy, hell = bats(1), bats(0), bats(3)
        assert all(e <= n for e, n in zip(easy, normal)) and sum(easy) < sum(normal)
        assert all(h >= n for h, n in zip(hell, normal)) and sum(hell) > sum(normal)
    finally:
        constants.configure(1)


def test_config_files_only_use_known_bat_settings():
    import yaml

    stale = ('spawn_rate_by_level', 'max_bats_by_level', 'tier_weights_by_level', 'spawn_probability_by_level')
    for name in (
        'config.yml',
        'config_easy.yml',
        'config_hard.yml',
        'config_hell.yml',
        'hardmode.yml',
        'config.sample.yml',
    ):
        text = (ROOT / name).read_text()
        yaml.safe_load(text)
        assert not any(key in text for key in stale), name


def test_harder_difficulties_bring_more_and_tougher_bats_and_slower_grades():
    from src.core import constants

    def waves_of(d):
        constants.configure(d)
        w = constants.bat_enemy.waves
        bats = [p * s for p, s in zip(w.per_level_by_world, w.size_by_world, strict=True)]
        return bats, list(w.hp_mult_by_world), constants.progression.grade_exp_factor

    try:
        peaceful, adventure, survival, legendary = (waves_of(d) for d in range(4))
    finally:
        constants.configure(1)
    assert sum(peaceful[0]) < sum(adventure[0]) == sum(survival[0]) < sum(legendary[0])
    assert survival[1][1] > adventure[1][1]
    assert peaceful[2] < adventure[2] < survival[2] < legendary[2]


def plain(node):
    return node if isinstance(node, dict) else vars(node)


def test_each_difficulty_has_its_birds_for_every_rarity():
    from src.core import constants
    from src.engine.enemy_stats import RARITIES

    try:
        for d in range(4):
            constants.configure(d)
            table = plain(constants.eggs.rarity_candidates)
            for rarity in RARITIES:
                assert plain(table[rarity]), (d, rarity)
        constants.configure(0)
        peaceful = plain(plain(constants.eggs.rarity_candidates)['common'])['yellow_egg']
        constants.configure(3)
        legendary = plain(plain(constants.eggs.rarity_candidates)['common'])['yellow_egg']
        assert peaceful > legendary  # the easy birds come first on PEACEFUL
    finally:
        constants.configure(1)


def test_every_section_of_the_config_is_loaded():
    """A section missing from constants.SECTIONS is silently ignored: the code's fallbacks win."""
    import yaml

    from src.core import constants

    sections = yaml.safe_load((ROOT / 'config.yml').read_text(encoding='utf-8'))
    assert [name for name in sections if name not in constants.SECTIONS] == []
