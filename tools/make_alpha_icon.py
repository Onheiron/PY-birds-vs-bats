#!/usr/bin/env python3
"""Make the alpha builds' icon from the official one (media/icons/bvb.png):

    python3 tools/make_alpha_icon.py

The yellow turns magenta and an "ALPHA" ribbon crosses the top right corner, so an alpha
build never looks like the release on the Dock, the taskbar or the Steam Deck. Writes
media/icons/bvb_alpha.png (1024), bvb_alpha_256.png, bvb_alpha.ico and bvb_alpha.icns.
"""

import colorsys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / 'media' / 'icons'
FONT = ROOT / 'media' / 'fonts' / 'DejaVuSansMono-Bold.ttf'
MAGENTA_HUE = 0.86  # yellow (about 0.14) becomes this
RIBBON = (255, 64, 160, 255)


def recolor(image):
    """Yellow-ish pixels (the logo, the bird) to magenta; the rest as it is."""
    out = image.copy()
    pixels = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = pixels[x, y]
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if 0.09 < h < 0.20 and s > 0.35 and v > 0.35:
                nr, ng, nb = colorsys.hsv_to_rgb(MAGENTA_HUE, s, v)
                pixels[x, y] = (int(nr * 255), int(ng * 255), int(nb * 255), a)
    return out


def ribbon(image):
    """A diagonal ALPHA band over the top right corner, cut to the icon's shape."""
    size = image.width
    band = Image.new('RGBA', (size * 2, size // 7), (0, 0, 0, 0))
    draw = ImageDraw.Draw(band)
    draw.rectangle([0, 0, band.width, band.height], fill=RIBBON)
    font = ImageFont.truetype(str(FONT), int(band.height * 0.62))
    text = 'ALPHA'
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
    alpha = ribbon(recolor(base))
    alpha.save(ICONS / 'bvb_alpha.png')
    alpha.resize((256, 256), Image.LANCZOS).save(ICONS / 'bvb_alpha_256.png')
    alpha.save(ICONS / 'bvb_alpha.ico', sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    alpha.save(ICONS / 'bvb_alpha.icns')
    print('written:', ', '.join(p.name for p in sorted(ICONS.glob('bvb_alpha*'))))


if __name__ == '__main__':
    main()
