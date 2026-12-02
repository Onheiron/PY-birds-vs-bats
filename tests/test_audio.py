"""The audio engine (SDL audio through pygame-ce), on a silent dummy device."""

import os

import pytest

pytest.importorskip('numpy')
pytest.importorskip('pygame')
os.environ['SDL_AUDIODRIVER'] = 'dummy'

from src.services import audio, synth  # noqa: E402


@pytest.fixture
def engine():
    audio._ready = None
    assert audio.is_audio_available()
    yield audio
    audio.cleanup()


def test_every_sound_effect_is_made_and_plays(engine):
    for name in ('bounce', 'hit', 'destroy', 'powerup', 'egg', 'level_up', 'bat_death', 'boss_death'):
        wave = synth.sfx_wave(name)
        assert wave is not None and len(wave) > 0 and abs(wave).max() <= 1.0
        engine.play_sfx(name)
    assert synth.sfx_wave('no such sound') is None


def test_without_pygame_the_game_says_what_to_install(monkeypatch):
    monkeypatch.setattr(audio, '_ready', None)
    monkeypatch.setattr(audio, '_IMPORTED', False)
    monkeypatch.setattr(audio, '_missing', 'pygame')
    assert not audio.is_audio_available()
    assert audio.unavailable_reason() == 'pygame-ce missing: pip install -r requirements.txt'
    monkeypatch.setattr(audio, '_ready', None)


def test_effects_never_take_the_music_channels_and_the_game_over_plays_alone(engine):
    import pygame

    sound = engine._make_sfx('level_up')
    channels = [pygame.mixer.Channel(i) for i in range(2 + engine.SFX_CHANNELS)]
    for channel in channels[2:]:
        channel.play(sound, loops=-1)  # every effect channel busy
    engine._sfx_last.pop('hit', None)
    engine.play_sfx('hit')
    assert not channels[0].get_busy() and not channels[1].get_busy()  # dropped, not on the music's
    engine._sfx_last.pop('game_over', None)
    engine.play_sfx('game_over')
    playing = [c.get_sound() for c in channels[2:] if c.get_busy()]
    assert playing == [engine._sfx_sounds['game_over']]
    assert not channels[0].get_busy() and not channels[1].get_busy()
