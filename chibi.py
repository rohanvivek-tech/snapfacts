"""Original chibi heroes and cartoon scenery, all designed for Snap Facts (not existing characters)."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


# ---------- The @marvel_verse_shots cast: original heroes, each with a signature prop ----------
CAST = [  # name, suit, accent, skin, hair, cape, emblem, mask, gear
    ("BOOMER", (0, 150, 160), (120, 255, 240), (240, 196, 160), (40, 30, 30), None, "ring", (0, 110, 120), "boomerang"),
    ("BYTE", (60, 70, 90), (90, 200, 255), (250, 214, 182), (230, 120, 40), None, "bars", None, "drone"),
    ("VOLT", (250, 200, 30), (30, 30, 40), (205, 150, 110), (30, 20, 20), None, "tri", (30, 30, 40), "lightning"),
    ("EMBER", (200, 60, 30), (255, 200, 60), (250, 210, 180), (255, 110, 30), (120, 30, 20), "diamond", None, "flame"),
    ("NOX", (70, 40, 110), (90, 255, 220), (190, 170, 210), (40, 20, 60), (40, 20, 70), "hex", None, "crown"),
]


def _glow(img, color, radius=14):
    a = img.split()[3].filter(ImageFilter.GaussianBlur(radius))
    halo = Image.new("RGBA", img.size, color + (0,))
    halo.putalpha(a)
    return Image.alpha_composite(halo, img)


def cast_member(i):
    name, suit, acc, skin, hair, cape, emb, mask, gear = CAST[i % len(CAST)]
    HEROES.append((suit, acc, skin, hair, cape, emb, mask))
    base = Image.fromarray(hero(len(HEROES) - 1))
    HEROES.pop()
    W0, H0, ox, oy = 440, 520, 70, 60
    img = Image.new("RGBA", (W0, H0))
    fx = Image.new("RGBA", (W0, H0))
    d = ImageDraw.Draw(fx)
    if gear == "lightning":
        for k, (x, y) in enumerate(((40, 150), (20, 260), (50, 360))):
            d.polygon([(x + 60, y), (x + 20, y + 50), (x + 45, y + 50), (x + 5, y + 110), (x + 75, y + 40),
                       (x + 48, y + 40), (x + 80, y)], fill=(255, 230, 60, 255), outline=(30, 20, 30, 255))
        for y in (200, 240, 300, 340):
            d.line((0, y, 90, y), fill=(255, 255, 255, 180), width=6)
        fx = _glow(fx, (255, 220, 60), 10)
    img.alpha_composite(fx)
    img.alpha_composite(base, (ox, oy))
    d = ImageDraw.Draw(img)
    ink = (28, 18, 30, 255)
    if gear == "boomerang":
        g = Image.new("RGBA", (W0, H0))
        gd = ImageDraw.Draw(g)
        gd.polygon([(300, 250), (420, 200), (400, 230), (330, 262), (400, 300), (418, 330)],
                   fill=(120, 255, 240, 255), outline=ink, width=5)
        img = Image.alpha_composite(img, _glow(g, (80, 255, 230), 12))
    elif gear == "drone":
        g = Image.new("RGBA", (W0, H0))
        gd = ImageDraw.Draw(g)
        gd.rounded_rectangle((330, 60, 420, 110), 18, fill=(220, 230, 240, 255), outline=ink, width=5)
        gd.ellipse((360, 70, 390, 100), fill=(90, 200, 255, 255), outline=ink, width=4)
        for px in (330, 420):
            gd.line((px, 60, px, 40), fill=ink, width=5)
            gd.line((px - 26, 38, px + 26, 38), fill=(200, 200, 210, 255), width=6)
        gd.polygon([(375, 110), (350, 170), (400, 170)], fill=(90, 200, 255, 70))
        img = Image.alpha_composite(img, _glow(g, (90, 200, 255), 10))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((ox + 70, oy + 112, ox + 230, oy + 150), 16, fill=(255, 140, 30, 255), outline=ink,
                            width=6)
        for ex in (ox + 112, ox + 188):
            d.ellipse((ex - 18, oy + 116, ex + 18, oy + 146), fill=(150, 230, 255, 255), outline=ink, width=4)
    elif gear == "flame":
        g = Image.new("RGBA", (W0, H0))
        gd = ImageDraw.Draw(g)
        for x, h in ((150, 70), (190, 95), (230, 110), (270, 95), (310, 70)):
            gd.polygon([(x - 26, oy + 60), (x, oy + 60 - h), (x + 26, oy + 60)], fill=(255, 150, 30, 255))
            gd.polygon([(x - 13, oy + 60), (x, oy + 60 - h * 0.55), (x + 13, oy + 60)], fill=(255, 230, 90, 255))
        gd.ellipse((ox + 200, oy + 270, ox + 270, oy + 340), fill=(255, 170, 40, 255))
        gd.polygon([(ox + 210, oy + 290), (ox + 235, oy + 230), (ox + 262, oy + 290)], fill=(255, 220, 80, 255))
        img = Image.alpha_composite(_glow(g, (255, 120, 30), 14), img)
    elif gear == "crown":
        g = Image.new("RGBA", (W0, H0))
        gd = ImageDraw.Draw(g)
        cx, top = ox + 150, oy + 8
        pts = [(cx - 95, top + 60), (cx - 80, top - 10), (cx - 45, top + 30), (cx - 20, top - 40), (cx, top + 20),
               (cx + 20, top - 40), (cx + 45, top + 30), (cx + 80, top - 10), (cx + 95, top + 60)]
        gd.polygon(pts, fill=(90, 255, 220, 255), outline=ink, width=6)
        gd.line((cx - 20, top - 30, cx - 8, top + 10, cx - 25, top + 45), fill=ink, width=4)
        img = Image.alpha_composite(img, _glow(g, (90, 255, 220), 16))
        d = ImageDraw.Draw(img)
        for ex in (ox + 112, ox + 188):
            d.ellipse((ex - 16, oy + 130, ex + 16, oy + 160), fill=(90, 255, 220, 255), outline=ink, width=4)
    elif gear == "lightning":
        d.polygon([(ox + 60, oy + 20), (ox + 30, oy - 30), (ox + 95, oy + 30)], fill=(250, 200, 30, 255),
                  outline=ink)
        d.polygon([(ox + 240, oy + 20), (ox + 270, oy - 30), (ox + 205, oy + 30)], fill=(250, 200, 30, 255),
                  outline=ink)
    return np.array(img)


# ---------- story props ----------
def prop(kind):
    S = 240
    img = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(img)
    ink = (28, 18, 30, 255)
    o = dict(outline=ink, width=7)
    if kind == "money":
        d.ellipse((40, 70, 200, 230), fill=(110, 190, 90, 255), **o)
        d.polygon([(85, 80), (120, 40), (155, 80)], fill=(110, 190, 90, 255), **o)
        d.line((90, 82, 150, 82), fill=ink, width=8)
        d.text((120, 158), "$", font=ImageFont.truetype(_FONT, 110), anchor="mm", fill=(255, 240, 160, 255),
               stroke_width=6, stroke_fill=ink)
    elif kind == "film":
        d.ellipse((30, 30, 210, 210), fill=(70, 70, 85, 255), **o)
        for a in range(6):
            x = 120 + 55 * math.cos(a * math.pi / 3)
            y = 120 + 55 * math.sin(a * math.pi / 3)
            d.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(25, 22, 30, 255))
        d.ellipse((105, 105, 135, 135), fill=(200, 200, 210, 255), **o)
    elif kind == "trophy":
        d.rectangle((80, 190, 160, 220), fill=(150, 90, 40, 255), **o)
        d.rectangle((105, 150, 135, 192), fill=(255, 200, 50, 255), **o)
        d.pieslice((55, 20, 185, 170), 0, 180, fill=(255, 200, 50, 255), **o)
        d.rectangle((55, 20, 185, 95), fill=(255, 200, 50, 255), **o)
        d.arc((20, 40, 80, 110), 90, 270, fill=ink, width=8)
        d.arc((160, 40, 220, 110), 270, 90, fill=ink, width=8)
        d.text((120, 70), "1", font=ImageFont.truetype(_FONT, 70), anchor="mm", fill=(255, 255, 255, 255),
               stroke_width=5, stroke_fill=ink)
    elif kind == "comic":
        d.rectangle((50, 20, 200, 225), fill=(255, 240, 200, 255), **o)
        d.rectangle((50, 20, 200, 70), fill=(230, 50, 50, 255), **o)
        d.text((125, 46), "COMIC", font=ImageFont.truetype(_FONT, 34), anchor="mm", fill=(255, 255, 255, 255))
        d.polygon([(125, 95), (175, 150), (140, 150), (160, 205), (95, 135), (130, 135)], fill=(255, 200, 40, 255),
                  **o)
    elif kind == "contract":
        d.rectangle((50, 25, 195, 225), fill=(250, 250, 245, 255), **o)
        for y in range(60, 170, 24):
            d.line((72, y, 175, y), fill=(150, 150, 160, 255), width=6)
        d.line((75, 200, 160, 190), fill=(40, 80, 200, 255), width=6)
        d.ellipse((150, 160, 215, 225), fill=(220, 40, 40, 255), **o)
    elif kind == "clapper":
        d.rectangle((35, 95, 205, 220), fill=(40, 40, 50, 255), **o)
        d.polygon([(30, 95), (200, 50), (210, 90), (40, 135)], fill=(240, 240, 240, 255), **o)
        for k in range(4):
            x = 60 + 38 * k
            d.polygon([(x, 85 - k * 9), (x + 18, 80 - k * 9), (x + 30, 118 - k * 9), (x + 12, 123 - k * 9)],
                      fill=(30, 30, 40, 255))
    return np.array(img)


_FONT = str(__import__("pathlib").Path(__file__).resolve().parent / "assets" / "ArchivoBlack-Regular.ttf")
