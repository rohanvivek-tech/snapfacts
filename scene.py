"""Full-frame cartoon scenes for @marvel_verse_shots (original art, drawn in code)."""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920
HORIZON = 1150

PALETTES = [  # sky top, sky bottom, glow, far city, near city, floor top, floor bottom, grid, clouds, accent
    dict(sky=((118, 58, 22), (232, 146, 62)), glow=(255, 205, 130), far=(196, 116, 52), near=(156, 84, 36),
         floor=((176, 98, 42), (84, 40, 16)), grid=(222, 148, 84), cloud=(62, 30, 12), accent=(255, 196, 84)),
    dict(sky=((28, 70, 150), (96, 156, 228)), glow=(210, 235, 255), far=(76, 126, 196), near=(52, 98, 168),
         floor=((62, 112, 188), (20, 44, 100)), grid=(118, 168, 236), cloud=(14, 34, 80), accent=(130, 196, 255)),
    dict(sky=((48, 18, 108), (156, 72, 206)), glow=(255, 176, 255), far=(114, 52, 176), near=(86, 36, 142),
         floor=((98, 42, 156), (34, 12, 70)), grid=(168, 96, 226), cloud=(24, 8, 54), accent=(226, 146, 255)),
    dict(sky=((100, 14, 30), (214, 64, 62)), glow=(255, 178, 146), far=(164, 42, 52), near=(128, 26, 40),
         floor=((144, 32, 42), (60, 8, 16)), grid=(214, 86, 86), cloud=(40, 5, 12), accent=(255, 128, 120)),
    dict(sky=((18, 88, 60), (94, 192, 124)), glow=(222, 255, 204), far=(62, 152, 98), near=(40, 120, 76),
         floor=((52, 142, 88), (14, 58, 34)), grid=(116, 206, 146), cloud=(10, 44, 26), accent=(146, 255, 176)),
    dict(sky=((10, 68, 90), (62, 172, 194)), glow=(204, 250, 255), far=(42, 132, 152), near=(26, 106, 128),
         floor=((32, 122, 142), (8, 50, 66)), grid=(96, 194, 214), cloud=(5, 34, 46), accent=(126, 240, 255)),
]
BURST = [(255, 80, 80), (255, 190, 60), (90, 220, 120), (80, 170, 255), (200, 110, 255), (255, 120, 200)]


def _grad(img_arr, y0, y1, c0, c1):
    t = np.linspace(0, 1, y1 - y0)[:, None, None]
    img_arr[y0:y1] = (np.array(c0, np.float32) * (1 - t) + np.array(c1, np.float32) * t)


def backdrop(pal_i, variant, seed):
    P = PALETTES[pal_i % len(PALETTES)]
    rnd = np.random.default_rng(seed)
    arr = np.zeros((H, W, 3), np.float32)
    _grad(arr, 0, HORIZON, *P["sky"])
    _grad(arr, HORIZON, H, *P["floor"])
    im = Image.fromarray(arr.clip(0, 255).astype(np.uint8)).convert("RGBA")

    glow = Image.new("RGBA", (W, H))
    g = ImageDraw.Draw(glow)
    for r, a in ((470, 50), (360, 80), (250, 120)):
        g.ellipse((W / 2 - r, 900 - r, W / 2 + r, 900 + r), fill=P["glow"] + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(40))
    im = Image.alpha_composite(im, glow)
    d = ImageDraw.Draw(im)
    for r in (300, 380):  # faint rings
        d.ellipse((W / 2 - r, 900 - r, W / 2 + r, 900 + r), outline=P["glow"] + (60,), width=6)

    if variant == "burst":
        layer = Image.new("RGBA", (W, H))
        ld = ImageDraw.Draw(layer)
        cx, cy = W / 2, 1000
        for k in range(46):
            ang = -math.pi * (0.02 + 0.96 * rnd.random())
            ln = rnd.uniform(380, 900)
            col = BURST[k % len(BURST)]
            pts = []
            for s in np.linspace(0, 1, 18):
                bend = 0.25 * math.sin(s * 3 + k)
                pts.append((cx + math.cos(ang + bend * s) * ln * s, cy + math.sin(ang + bend * s) * ln * s))
            ld.line(pts, fill=col + (230,), width=5)
            ex, ey = pts[-1]
            ld.ellipse((ex - 9, ey - 9, ex + 9, ey + 9), fill=(255, 255, 255, 255))
        im = Image.alpha_composite(im, layer.filter(ImageFilter.GaussianBlur(1)))
        d = ImageDraw.Draw(im)
    else:  # city skyline, two layers
        for col, hmin, hmax, wmin, wmax, windows in ((P["far"], 220, 460, 70, 130, False),
                                                      (P["near"], 120, 300, 90, 170, True)):
            x = -20
            while x < W:
                bw, bh = rnd.uniform(wmin, wmax), rnd.uniform(hmin, hmax)
                top = HORIZON - bh
                d.rectangle((x, top, x + bw, HORIZON), fill=col)
                if rnd.random() < 0.35:
                    d.polygon([(x, top), (x + bw / 2, top - bw * 0.35), (x + bw, top)], fill=col)
                if windows:
                    lite = tuple(min(255, c + 34) for c in col)
                    for wy in np.arange(top + 22, HORIZON - 30, 46):
                        for wx in np.arange(x + 16, x + bw - 24, 34):
                            if rnd.random() < 0.55:
                                d.rectangle((wx, wy, wx + 14, wy + 20), fill=lite)
                x += bw + rnd.uniform(4, 20)

    # floor: perspective grid
    vx, vy = W / 2, HORIZON - 380
    for k in range(-12, 13):
        x_bottom = W / 2 + k * 190
        t0 = (HORIZON - vy) / (H - vy)
        d.line((vx + (x_bottom - vx) * t0, HORIZON, x_bottom, H), fill=P["grid"] + (110,), width=3)
    y, step = HORIZON + 18, 26
    while y < H:
        d.line((0, y, W, y), fill=P["grid"] + (110,), width=3)
        step *= 1.32
        y += step
    # bottom clouds
    for k in range(16):
        cx, r = k * 75 + rnd.uniform(-20, 20), rnd.uniform(70, 120)
        d.ellipse((cx - r, 1800 - r * 0.6, cx + r, 1800 + r * 1.4), fill=P["cloud"])
    d.rectangle((0, 1860, W, H), fill=P["cloud"])
    # darker header band
    arr = np.array(im.convert("RGB"), np.float32)
    shade = np.ones(H, np.float32)
    shade[:560] = 0.55
    ramp = np.linspace(0.55, 1, 80)
    shade[560:640] = ramp
    arr *= shade[:, None, None]
    return arr.clip(0, 255).astype(np.uint8)


def head(chibi_rgba, size=60, box=(40, 20, 260, 240)):
    """Round avatar from the top of a chibi sprite."""
    crop = Image.fromarray(chibi_rgba).crop(box).resize((size, size), Image.LANCZOS)
    bg = Image.new("RGBA", (size, size), (255, 255, 255, 0))
    mask = Image.new("L", (size, size))
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    disc = Image.new("RGBA", (size, size), (30, 22, 40, 255))
    disc.alpha_composite(crop)
    bg.paste(disc, (0, 0), mask)
    ring = ImageDraw.Draw(bg)
    ring.ellipse((1, 1, size - 2, size - 2), outline=(255, 255, 255, 255), width=3)
    return np.array(bg)
