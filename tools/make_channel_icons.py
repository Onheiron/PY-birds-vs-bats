#!/usr/bin/env python3
"""Make the icons of the canary and beta builds from the official one (media/icons/bvb.png):

    python3 tools/make_channel_icons.py

The yellow turns to the channel's colour (canary: magenta, beta: cyan) and a ribbon with its
name crosses the top right corner, so a canary or beta build never looks like the release on
the Dock, the taskbar or the Steam Deck (src/core/channel.py). Writes, for each channel,
media/icons/bvb_<channel>.png (1024), bvb_<channel>_256.png, .ico and .icns.
"""

import colorsys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / 'media' / 'icons'
FONT = ROOT / 'media' / 'fonts' / 'DejaVuSansMono-Bold.ttf'
# channel: (hue the yellow, about 0.14, becomes; the ribbon's colour)
CHANNELS = {
    'canary': (0.86, (255, 64, 160, 255)),  # magenta, as the alpha's was
    'beta': (0.52, (0, 160, 210, 255)),  # cyan
}


def recolor(image, hue):
    """Yellow-ish pixels (the logo, the bird) to magenta; the rest as it is."""
    out = image.copy()
    pixels = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = pixels[x, y]
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if 0.09 < h < 0.20 and s > 0.35 and v > 0.35:
                nr, ng, nb = colorsys.hsv_to_rgb(hue, s, v)
                pixels[x, y] = (int(nr * 255), int(ng * 255), int(nb * 255), a)
    return out


def ribbon(image, text, colour):
    """A diagonal band with ``text`` over the top right corner, cut to the icon's shape."""
    size = image.width
    band = Image.new('RGBA', (size * 2, size // 7), (0, 0, 0, 0))
    draw = ImageDraw.Draw(band)
    draw.rectangle([0, 0, band.width, band.height], fill=colour)
    font = ImageFont.truetype(str(FONT), int(band.height * 0.62))
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    draw.text(
        ((band.width - (right - left)) / 2 - left, (band.height - (bottom - top)) / 2 - top),
        text,
        font=font,
        fill=(255, 255, 255, 255),
    )
    band = band.rotate(-45, expand=True, resample=Image.BICUBIC)
    layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    # Centre of the band on the corner's diagonal, a quarter of the way in
    cx, cy = int(size * 0.80), int(size * 0.20)
    layer.paste(band, (cx - band.width // 2, cy - band.height // 2), band)
    # Only where the icon is (its rounded square), not outside it
    mask = image.getchannel('A')
    layer.putalpha(Image.composite(layer.getchannel('A'), Image.new('L', image.size, 0), mask))
    return Image.alpha_composite(image, layer)


def main():
    base = Image.open(ICONS / 'bvb.png').convert('RGBA')
    for name, (hue, colour) in CHANNELS.items():
        icon = ribbon(recolor(base, hue), name.upper(), colour)
        icon.save(ICONS / f'bvb_{name}.png')
        icon.resize((256, 256), Image.LANCZOS).save(ICONS / f'bvb_{name}_256.png')
        icon.save(ICONS / f'bvb_{name}.ico', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        icon.save(ICONS / f'bvb_{name}.icns')
        print('written:', ', '.join(p.name for p in sorted(ICONS.glob(f'bvb_{name}*'))))


if __name__ == '__main__':
    main()
