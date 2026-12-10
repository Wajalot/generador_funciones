"""iBGenP's launcher icon, in the family of iBDoe (AK550-APP/app/icono/make_icon.py):
a round emblem with a cyan ring on the night background, iBarra's iB logo and,
under it, a magenta plate with a white square pulse (iBDoe's plate says AK).

    python3 make_icon.py logo-ib.png ../app/src/main/res [pulse|text]

Writes the mipmaps of every density, the adaptive icon's foreground and
preview-512.png (also for the Qt GUI later). Needs Pillow and, for the text
plate, the Noto Sans Display font of Debian (fonts-noto-extra).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

LOGO = Image.open(sys.argv[1]).convert('RGBA')
RES = sys.argv[2]
PLATE = sys.argv[3] if len(sys.argv) > 3 else 'pulse'
FONT = '/usr/share/fonts/truetype/noto/NotoSansDisplay-SemiCondensedExtraBold.ttf'
NIGHT = (11, 18, 32, 255)
CYAN = (0, 169, 255, 255)
MAGENTA = (255, 4, 225, 255)
WHITE = (255, 255, 255, 255)


def emblem(size, ring_d, with_bg):
    """Emblem whose ring's outer edge has diameter ring_d, centred in size x size; drawn at 4x and reduced."""
    S = 4
    W = size * S
    D = ring_d * S
    im = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = W / 2
    r = D / 2
    ring = D * 6 / 168
    if with_bg:
        d.ellipse([c - r, c - r, c + r, c + r], fill=NIGHT)
    d.ellipse([c - r, c - r, c + r, c + r], outline=CYAN, width=round(ring))
    # The logo, without its transparent margins, at 0.56 of the diameter (as in iBDoe).
    lg = LOGO.crop(LOGO.getbbox())
    lw = D * 0.56
    lh = lw * lg.height / lg.width
    lg = lg.resize((round(lw), round(lh)), Image.LANCZOS)
    # The plate under the logo, the size of iBDoe's "AK" plate.
    if PLATE == 'text':
        font = ImageFont.truetype(FONT, round(D * 0.13))
        tb = d.textbbox((0, 0), 'GenP', font=font)
        cw, ch = tb[2] - tb[0], tb[3] - tb[1]
    else:
        cw, ch = D * 0.20, D * 0.105
    pw, ph = cw + D * 0.09, ch + D * 0.06
    gap = D * 0.035
    top = c - (lh + gap + ph) / 2
    im.alpha_composite(lg, (round(c - lw / 2), round(top)))
    py = top + lh + gap
    d.rounded_rectangle([c - pw / 2, py, c + pw / 2, py + ph], radius=D * 0.05, fill=MAGENTA)
    if PLATE == 'text':
        d.text((c - cw / 2 - tb[0], py + (ph - ch) / 2 - tb[1]), 'GenP', font=font, fill=WHITE)
    else:
        # One whole pulse with its low ends: _|‾|_
        x0, x1 = c - cw / 2, c + cw / 2
        y_hi, y_lo = py + (ph - ch) / 2, py + (ph + ch) / 2
        a, b = x0 + cw * 0.28, x1 - cw * 0.28
        w = D * 0.022
        d.line([(x0, y_lo), (a, y_lo), (a, y_hi), (b, y_hi), (b, y_lo), (x1, y_lo)], fill=WHITE, width=round(w),
               joint='curve')
    return im.resize((size, size), Image.LANCZOS)


densities = {'mdpi': 1, 'hdpi': 1.5, 'xhdpi': 2, 'xxhdpi': 3, 'xxxhdpi': 4}
for name, k in densities.items():
    out = os.path.join(RES, 'mipmap-' + name)
    os.makedirs(out, exist_ok=True)
    s = round(48 * k)
    full = emblem(s, s * 0.96, True)
    full.save(os.path.join(out, 'ic_launcher.png'))
    full.save(os.path.join(out, 'ic_launcher_round.png'))
    f = round(108 * k)
    emblem(f, 68 * k, False).save(os.path.join(out, 'ic_launcher_foreground.png'))
here = os.path.dirname(os.path.abspath(__file__))
emblem(512, 500, True).save(os.path.join(here, 'preview-512.png'))
# For the app's header (as ibdoe_emblem in iBDoe).
nodpi = os.path.join(RES, 'drawable-nodpi')
os.makedirs(nodpi, exist_ok=True)
emblem(512, 500, True).resize((192, 192), Image.LANCZOS).save(os.path.join(nodpi, 'ibgenp_emblem.png'))
