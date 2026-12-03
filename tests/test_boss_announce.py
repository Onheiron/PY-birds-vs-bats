"""The boss is announced in the right panel like a wave, and its health shows on the playfield."""

from src.engine.logic import waves
from src.engine.logic.bosses import announce, director
from src.ui.layout import GAME_X_OFFSET, HEADER_HEIGHT
from tests.harness import Simulation


def test_the_boss_card_counts_down_then_announces_it():
    with Simulation(seed=4, level=6, near_boss=True, key_rate=0) as sim:
        state = sim.state
        state.game.miles = director.boss_point() - 0.0001
        card = waves.card()
        assert card['title'].startswith('Boss in ') and card['text'] == announce.name(announce.coming_type())
        state.game.miles = director.boss_point() + 0.001
        director.spawn_boss()
        assert waves.card()['title'] == 'Boss!'
        sim.clock.advance(announce.CARD_SECONDS + 0.5)
        assert waves.card() is None  # then only its health bar


def test_the_boss_health_bar_is_on_the_first_row_of_the_playfield():
    with Simulation(seed=4, level=6, near_boss=True, key_rate=0) as sim:
        state = sim.state
        state.game.miles = director.boss_point() + 0.001
        director.spawn_boss()
        hp, top = announce.health()
        sim.screen.feed(sim.render_frame())
        row = sim.screen.text().splitlines()[HEADER_HEIGHT]
        name = announce.name(state.enemies.boss['boss_type']).upper()
        assert row[GAME_X_OFFSET:].startswith(f' {name} ') and f'{int(hp)}/{int(top)}' in row
        assert '█' in row
        state.enemies.boss['hp'] = 0
        _, full, empty, numbers = announce.bar(60)
        assert full == '' and empty and numbers.strip() == f'0/{int(top)}'


def test_the_boss_health_turns_from_bright_purple_to_dark_red():
    from src.ui.colors import _rgb_escape, apply_bold
    from src.ui.layers.hud import BOSS_BAR_FULL_RGB, BOSS_BAR_LOW_RGB, boss_bar_color

    assert boss_bar_color(1.0) == apply_bold(_rgb_escape(*BOSS_BAR_FULL_RGB))
    assert boss_bar_color(0.0) == apply_bold(_rgb_escape(*BOSS_BAR_LOW_RGB))
