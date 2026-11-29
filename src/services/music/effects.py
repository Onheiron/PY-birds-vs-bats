"""Sound effects, played with the instruments of the music (sampler.py).

Each effect is a few notes; ``render(name)`` makes it once (stereo float32)
and keeps it. The bounce has none: it would play all the time.
"""

import numpy as np

from src.services.music import sampler
from src.services.music.score import note as N  # noqa: N812

SECOND = 60  # tempo for effects: a beat is a second


def _notes(instrument, events, seconds):
    """Mono audio of events (start s, length s, [notes], velocity)."""
    return sampler.render_part(events, instrument, SECOND, seconds)


def _run(instrument, names, start, step, length, velocity):
    return [(start + i * step, length, [N(n)], velocity) for i, n in enumerate(names)]


def hit():
    """A short dry "tok" (a low tom): it plays all the time, so it stays small."""
    return [(_notes('drums', [(0, 0.1, [45], 90)], 0.3), 1.0, 0)]


def destroy():
    """One damped timpani stroke: short, it plays often."""
    return [(_notes('timpani', [(0, 0.2, [N('G2')], 105)], 0.5), 1.0, 0)]


def powerup():
    """A harp glissando up and a celesta on top."""
    harp = _run('harp', ['C5', 'D5', 'E5', 'G5', 'A5', 'C6', 'D6', 'E6'], 0, 0.035, 0.4, 85)
    return [
        (_notes('harp', harp, 1.2), 0.9, -0.2),
        (_notes('celesta', [(0.3, 0.6, [N('G6'), N('C7')], 90)], 1.2), 0.8, 0.2),
    ]


def egg():
    """A celesta chime and a glockenspiel sparkle."""
    return [
        (_notes('celesta', [(0, 0.3, [N('E6')], 95), (0.12, 0.6, [N('G6')], 95)], 1.0), 0.9, 0),
        (_notes('glockenspiel', [(0.25, 0.4, [N('C7')], 80)], 1.0), 0.6, 0.3),
    ]


def level_up():
    """A trumpet arpeggio into a brass chord and a crash."""
    return [
        (_notes('trumpet', _run('trumpet', ['C5', 'E5', 'G5'], 0, 0.09, 0.12, 100), 1.8), 0.9, 0.2),
        (_notes('brass', [(0.3, 0.9, [N('C4'), N('E4'), N('G4'), N('C5')], 105)], 1.8), 0.9, 0),
        (_notes('drums', [(0.3, 1, [49], 85)], 1.8), 0.5, 0),
    ]


def game_over():
    """The sad trombone."""
    trombone = [
        (0, 0.45, [N('G3')], 95),
        (0.5, 0.45, [N('F#3')], 92),
        (1.0, 0.45, [N('F3')], 90),
        (1.5, 1.4, [N('E3')], 95),
    ]
    return [(_notes('trombone', trombone, 3.2), 1.0, 0), (_notes('timpani', [(1.5, 1, [N('E2')], 90)], 3.2), 0.6, 0)]


def bird_lost():
    """A clarinet falling a minor third, a soft thud."""
    return [
        (_notes('clarinet', [(0, 0.18, [N('E5')], 95), (0.2, 0.5, [N('C#5')], 90)], 1.0), 0.9, 0),
        (_notes('drums', [(0.2, 0.3, [45], 70)], 1.0), 0.5, 0),
    ]


def bat_death():
    """A tiny chiptune squeak sliding down: short, it plays often."""
    return [(sampler.glide('square', N('C6'), N('G5'), 0.15, 0.2, 95), 0.9, 0)]


def boss_scream():
    """A choir and a tremolo cluster sliding down, a taiko under it."""
    return [
        (sampler.glide('tremolo', N('C4'), N('A2'), 1.3, 1.6, 120), 1.0, -0.2),
        (sampler.glide('tremolo', N('C#4'), N('Bb2'), 1.3, 1.6, 120), 1.0, 0.2),
        (sampler.glide('choir', N('F#4'), N('D#3'), 1.2, 1.6, 110), 0.8, 0),
        (_notes('taiko', [(0, 0.5, [N('C2')], 120), (0.4, 0.5, [N('C2')], 110)], 1.6), 0.9, 0),
    ]


def jumpscare():
    """A jumpscare's scream: a shrill squeal sliding down over a dissonant tremolo, a hit."""
    return [
        (sampler.glide('square', N('D7'), N('F5'), 0.4, 0.5, 115), 0.8, -0.15),
        (sampler.glide('tremolo', N('C#6'), N('C5'), 0.4, 0.5, 110), 0.7, 0.15),
        (_notes('drums', [(0, 0.3, [49], 105)], 0.5), 0.5, 0),
    ]


def boss_death():
    """A timpani roll into a big major chord, a crash, a harp run up."""
    roll = [(i * 0.07, 0.1, [N('C2')], 70 + i * 5) for i in range(10)] + [(0.75, 1, [N('C2')], 125)]
    harp = _run('harp', ['C5', 'E5', 'G5', 'C6', 'E6', 'G6', 'C7'], 0.8, 0.04, 0.4, 80)
    return [
        (_notes('timpani', roll, 2.6), 1.0, 0),
        (_notes('brass', [(0.75, 1.6, [N('C4'), N('E4'), N('G4'), N('C5')], 110)], 2.6), 0.9, 0),
        (_notes('strings', [(0.75, 1.8, [N('C3'), N('G3'), N('E4'), N('C5')], 100)], 2.6), 0.6, 0),
        (_notes('drums', [(0.75, 1, [49], 95)], 2.6), 0.6, 0),
        (_notes('harp', harp, 2.6), 0.7, 0.3),
    ]


# --------------------------------------------------------------------------- the bosses' own


def tree_arrive():
    """Old wood creaking: two cellos bending down, a deep timpani."""
    return [
        (sampler.glide('cello', N('D3'), N('A2'), 0.9, 1.6, 115), 1.0, -0.2),
        (sampler.glide('cello', N('Eb3'), N('Bb2'), 0.9, 1.6, 105, delay=0.15), 0.8, 0.2),
        (_notes('timpani', [(0.5, 1, [N('C2')], 120)], 1.6), 0.9, 0),
    ]


def wind_arrive():
    """A gust rising: a piccolo and strings sweeping up, the choir swelling."""
    return [
        (sampler.glide('piccolo', N('C5'), N('C7'), 0.8, 1.4, 95), 0.7, 0.3),
        (sampler.glide('strings', N('C4'), N('C6'), 0.9, 1.4, 100), 0.8, -0.3),
        (_notes('choir', [(0.4, 0.9, [N('C4'), N('Eb4'), N('G4')], 90)], 1.4), 0.6, 0),
    ]


def jelly_arrive():
    """A big low "blorp": a synth bass bending down, a wobbling vibraphone cluster."""
    return [
        (sampler.glide('synth_bass', N('G2'), N('C2'), 0.4, 1.2, 120), 1.0, 0),
        (_notes('vibraphone', [(0.25, 0.6, [N('C4'), N('Db4'), N('E4')], 85)], 1.2), 0.6, 0.2),
    ]


def owl_arrive():
    """The owl's call: "hoo... hoo-hoo" on the ocarina, a low choir under it."""
    call = [(0, 0.45, [N('E5')], 95), (0.65, 0.2, [N('C5')], 90), (0.9, 0.45, [N('C5')], 95)]
    return [
        (_notes('ocarina', call, 1.8), 0.9, 0),
        (_notes('choir', [(0, 1.5, [N('C3'), N('G3')], 75)], 1.8), 0.5, 0),
    ]


def branch_break():
    """A branch snaps: a dry tom and a timpani, a cello cracking down."""
    return [
        (_notes('drums', [(0, 0.1, [45], 110), (0.05, 0.1, [45], 95)], 0.8), 0.9, 0),
        (_notes('timpani', [(0.05, 0.4, [N('F2')], 110)], 0.8), 0.8, 0),
        (sampler.glide('cello', N('A3'), N('D3'), 0.25, 0.8, 100), 0.6, 0.2),
    ]


def flower_bloom():
    """A flower opens: three music box notes up (small: they bloom often)."""
    return [(_notes('music_box', _run('music_box', ['C6', 'E6', 'A6'], 0, 0.06, 0.2, 70), 0.5), 0.6, 0)]


def wind_gust():
    """The wind turns: a pan flute sliding up and away."""
    return [(sampler.glide('pan_flute', N('A4'), N('E6'), 0.35, 0.6, 80), 0.5, 0)]


def jelly_spawn():
    """The jelly spits a bat: a short squish up."""
    return [(sampler.glide('synth_bass', N('C2'), N('G2'), 0.15, 0.4, 110), 0.9, 0)]


def owl_spell():
    """A spell: a diminished chord on the celesta and the choir."""
    return [
        (_notes('celesta', _run('celesta', ['B5', 'D6', 'F6', 'Ab6'], 0, 0.05, 0.5, 85), 1.2), 0.8, 0.2),
        (_notes('choir', [(0.1, 0.9, [N('B3'), N('D4'), N('F4')], 85)], 1.2), 0.6, 0),
    ]


def meteor():
    """Meteors fall: tremolo strings diving, a timpani impact."""
    return [
        (sampler.glide('tremolo', N('G4'), N('C3'), 0.5, 1.0, 110), 0.8, 0),
        (_notes('timpani', [(0.5, 0.4, [N('C2')], 120)], 1.0), 0.9, 0),
    ]


def swap():
    """A pan flute swooping up and back."""
    return [
        (sampler.glide('pan_flute', N('G5'), N('D6'), 0.18, 0.5, 90), 0.8, -0.3),
        (sampler.glide('pan_flute', N('D6'), N('G5'), 0.18, 0.5, 90, delay=0.12), 0.8, 0.3),
    ]


def card_take():
    """A quick harp arpeggio and a celesta."""
    return [
        (_notes('harp', _run('harp', ['G4', 'B4', 'D5', 'G5'], 0, 0.05, 0.4, 90), 0.9), 0.9, 0),
        (_notes('celesta', [(0.2, 0.5, [N('B6')], 80)], 0.9), 0.6, 0.2),
    ]


def menu_move():
    return [(_notes('music_box', [(0, 0.15, [N('E6')], 70)], 0.3), 0.7, 0)]


def menu_select():
    return [(_notes('celesta', [(0, 0.12, [N('C6')], 90), (0.08, 0.3, [N('G6')], 90)], 0.6), 0.8, 0)]


def menu_back():
    return [(_notes('celesta', [(0, 0.12, [N('G6')], 85), (0.08, 0.3, [N('C6')], 80)], 0.6), 0.8, 0)]


EFFECTS = {
    'hit': hit,
    'destroy': destroy,
    'powerup': powerup,
    'egg': egg,
    'level_up': level_up,
    'game_over': game_over,
    'bird_lost': bird_lost,
    'bat_death': bat_death,
    'boss_scream': boss_scream,
    'jumpscare': jumpscare,
    'boss_death': boss_death,
    'tree_arrive': tree_arrive,
    'wind_arrive': wind_arrive,
    'jelly_arrive': jelly_arrive,
    'owl_arrive': owl_arrive,
    'branch_break': branch_break,
    'flower_bloom': flower_bloom,
    'wind_gust': wind_gust,
    'jelly_spawn': jelly_spawn,
    'owl_spell': owl_spell,
    'meteor': meteor,
    'swap': swap,
    'card_take': card_take,
    'menu_move': menu_move,
    'menu_select': menu_select,
    'menu_back': menu_back,
}
QUIET = {'menu_move', 'menu_select', 'menu_back'}  # little room: they are dry and close
# Effects that play very often: cut to this many seconds, dry and softer (seconds, gain),
# so they never cover the music
FREQUENT = {
    'hit': (0.12, 0.5),
    'destroy': (0.3, 0.6),
    'bat_death': (0.18, 1.6),
    'flower_bloom': (0.4, 0.6),
    'wind_gust': (0.5, 1.5),
    'jelly_spawn': (0.3, 0.8),
}
FADE = 0.04  # seconds of fade at the cut

_made = {}


def render(name):
    """Stereo float32 audio of an effect, made once; None for an unknown (or silent) one."""
    if name not in EFFECTS:
        return None
    if name not in _made:
        if name in FREQUENT:
            seconds, gain = FREQUENT[name]
            audio = sampler.one_shot(EFFECTS[name](), wet=0.0, tail=0.0)[: int(seconds * sampler.SAMPLE_RATE)]
            fade = min(len(audio), int(FADE * sampler.SAMPLE_RATE))
            audio[len(audio) - fade :] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
            _made[name] = audio * gain
        else:
            _made[name] = sampler.one_shot(EFFECTS[name](), wet=0.06 if name in QUIET else 0.12)
    return _made[name]
