"""Original chibi heroes and cartoon scenery, all designed for Snap Facts (not existing characters)."""
import math
import numpy as np
from PIL import Image, ImageDraw

INK = (28, 18, 30)
HEROES = [  # suit, accent, skin, hair, cape, emblem, mask
    ((214, 48, 49), (255, 196, 40), (247, 205, 170), (110, 60, 30), (255, 196, 40), "diamond", None),
    ((0, 168, 168), (255, 140, 30), (225, 170, 130), (25, 20, 30), None, "ring", (255, 140, 30)),
    ((120, 70, 200), (255, 230, 90), (250, 215, 185), (255, 220, 90), (60, 40, 140), "hex", None),
    ((60, 160, 80), (230, 240, 120), (140, 90, 60), (30, 20, 20), None, "bars", (40, 110, 60)),
    ((240, 120, 40), (255, 255, 255), (235, 190, 150), (160, 70, 210), (40, 90, 200), "tri", None),
]


def hero(i):
    suit, acc, skin, hair, cape, emb, mask = HEROES[i]
    k = 2
    img = Image.new("RGBA", (300 * k, 430 * k))
    d = ImageDraw.Draw(img)
    S = lambda *v: [x * k for x in v]
    o = dict(outline=INK, width=6 * k)
    if cape:
        d.polygon(S(95, 235, 205, 235, 250, 410, 50, 410), fill=cape, **o)
    d.rounded_rectangle(S(108, 370, 145, 420), 10 * k, fill=acc, **o)                # boots
    d.rounded_rectangle(S(155, 370, 192, 420), 10 * k, fill=acc, **o)
    d.rounded_rectangle(S(62, 250, 100, 340), 18 * k, fill=suit, **o)                 # arms
    d.rounded_rectangle(S(200, 250, 238, 340), 18 * k, fill=suit, **o)
    d.ellipse(S(60, 322, 98, 358), fill=skin, **o)
    d.ellipse(S(202, 322, 240, 358), fill=skin, **o)
    d.rounded_rectangle(S(92, 230, 208, 385), 34 * k, fill=suit, **o)                  # body
    d.rectangle(S(95, 335, 205, 350), fill=acc)
    cx, cy = 150, 285
    if emb == "diamond":
        d.polygon(S(cx, cy - 26, cx + 22, cy, cx, cy + 26, cx - 22, cy), fill=acc, **o)
    elif emb == "ring":
        d.ellipse(S(cx - 24, cy - 24, cx + 24, cy + 24), outline=acc, width=10 * k)
    elif emb == "hex":
        pts = []
        for a in range(6):
            pts += [cx + 24 * math.cos(a * math.pi / 3), cy + 24 * math.sin(a * math.pi / 3)]
        d.polygon(S(*pts), fill=acc, **o)
    elif emb == "bars":
        for dx in (-16, 0, 16):
            d.rectangle(S(cx + dx - 5, cy - 22, cx + dx + 5, cy + 22), fill=acc)
    else:
        d.polygon(S(cx, cy - 24, cx + 26, cy + 20, cx - 26, cy + 20), fill=acc, **o)
    d.ellipse(S(48, 30, 252, 238), fill=skin, **o)                                     # head
    d.chord(S(44, 18, 256, 170), 180, 360, fill=hair, **o)                              # hair
    d.polygon(S(70, 95, 120, 60, 110, 110), fill=hair)
    if mask:
        d.rounded_rectangle(S(58, 118, 242, 168), 22 * k, fill=mask, **o)
    for ex in (112, 188):                                                               # eyes
        d.ellipse(S(ex - 20, 125, ex + 20, 168), fill=(255, 255, 255), **o)
        d.ellipse(S(ex - 10, 136, ex + 10, 162), fill=INK)
        d.ellipse(S(ex - 6, 138, ex + 1, 146), fill=(255, 255, 255))
    d.arc(S(128, 170, 172, 205), 20, 160, fill=INK, width=6 * k)                        # smile
    d.ellipse(S(70, 172, 98, 190), fill=(255, 150, 150, 140))
    d.ellipse(S(202, 172, 230, 190), fill=(255, 150, 150, 140))
    return np.array(img.resize((300, 430), Image.LANCZOS))


PALETTES = [  # sky top, sky bottom, sun, hills (far..near), night
    ((120, 20, 45), (245, 120, 80), (255, 215, 140), ((120, 40, 50), (90, 26, 40), (60, 14, 28)), False),
    ((60, 140, 230), (175, 220, 250), (255, 245, 190), ((110, 185, 110), (70, 150, 80), (45, 115, 60)), False),
    ((14, 12, 45), (75, 50, 130), (240, 232, 255), ((52, 40, 90), (34, 26, 66), (20, 14, 44)), True),
    ((235, 130, 35), (255, 215, 120), (255, 250, 215), ((170, 95, 35), (135, 70, 28), (95, 45, 20)), False),
]


def scenery(idx, W=1080, H=1920):
    top, bot, sun, hills, night = PALETTES[idx % len(PALETTES)]
    y = np.linspace(0, 1, H)[:, None, None]
    img = (np.array(top, np.float32) * (1 - y) + np.array(bot, np.float32) * y).repeat(W, 1)
    im = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(im)
    rnd = np.random.default_rng(idx)
    if night:
        for _ in range(160):
            x, yy = rnd.uniform(0, W), rnd.uniform(0, H * 0.6)
            r = rnd.uniform(1, 3)
            d.ellipse((x - r, yy - r, x + r, yy + r), fill=(255, 255, 255))
    glow = Image.new("RGBA", (W, H))
    gd = ImageDraw.Draw(glow)
    for r, a in ((330, 40), (250, 70), (190, 255)):
        gd.ellipse((W / 2 - r, 1180 - r, W / 2 + r, 1180 + r), fill=sun + (a,))
    im = Image.alpha_composite(im.convert("RGBA"), glow)
    d = ImageDraw.Draw(im)
    xs = np.arange(0, W + 20, 20)
    for k, (col, base, amp, freq) in enumerate(zip(hills, (1150, 1300, 1480), (90, 70, 55), (0.006, 0.009, 0.012))):
        pts = [(0, H)] + [(x, base - amp * math.sin(x * freq + idx + k * 2) - 30 * math.sin(x * freq * 2.7 + k))
                          for x in xs] + [(W, H)]
        d.polygon(pts, fill=col)
    return np.array(im.convert("RGB"))
