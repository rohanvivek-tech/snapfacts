#!/usr/bin/env python3
"""Snap Facts: one topic in, one finished 1080x1920 Instagram Reel out.

    python make.py "marvel bet"   ->  output/marvel-bet.mp4 + output/marvel-bet.txt (post caption)
"""
import argparse, asyncio, json, math, random, re, shutil, subprocess, sys, wave
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import chibi

ROOT = Path(__file__).resolve().parent
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS, SR = 1080, 1920, 30, 44100
VOICE = "en-US-AndrewNeural"             # free voice: warm, laid-back US male, close to the ElevenLabs "Roger" voice
GOLD, WHITE, RED, INK = (255, 206, 40), (255, 255, 255), (255, 40, 40), (10, 4, 6)
GLOWS = [(226, 36, 36), (200, 20, 30), (240, 60, 40), (180, 16, 40)]
MRED = (226, 36, 36)
HERO_Y, CAPTION_Y = 800, 1290
PROBE = ImageDraw.Draw(Image.new("L", (1, 1)))
_fonts = {}


def font(name, size):
    if (name, size) not in _fonts:
        _fonts[name, size] = ImageFont.truetype(str(ROOT / "assets" / name), size)
    return _fonts[name, size]


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:50] or "reel"


def norm(word):
    return re.sub(r"[^a-z0-9]", "", word.lower())


def ease(p):
    p = min(1.0, max(0.0, p))
    return 1 - (1 - p) ** 3


# ============ 1. script ============
PROMPT = """Write a 45 to 60 second Instagram Reel script for @marvel_verse_shots, an unofficial Marvel fan facts page.
The caption must end with "Follow @marvel_verse_shots for a new Marvel story every day."
Topic: {topic}
Search the web and verify every fact, number and date. Hook in the first line (under 10 words).
One idea, told as a story with a payoff. End with a question and "follow for more".
No film quotes or lyrics. On-screen text is UPPERCASE, max 2 short lines (use \\n).
Reply with ONLY JSON in this exact shape (kinds: title, counter, list, bars; glow is 0-3):
{{"topic": "...", "caption": "post caption + hashtags",
 "shots": [
  {{"kind": "title", "glow": 0, "tag": "TRUE STORY", "states": [{{"text": "BIG\\nWORDS"}}, {{"text": "SECOND\\nREVEAL", "at": "spokenword"}}],
   "sub": {{"text": "small line", "at": "spokenword"}}, "stamp": {{"text": "BANKRUPT", "at": "spokenword"}},
   "lines": ["spoken sentence one.", "spoken sentence two."]}},
  {{"kind": "counter", "glow": 3, "tag": "LABEL", "prefix": "$", "value": 525000000, "at": "spokenword", "sub": "what it means", "lines": ["..."]}},
  {{"kind": "list", "glow": 1, "header": "HEADER", "items": [{{"name": "NAME", "sub": "detail", "at": "spokenword"}}], "lines": ["..."]}},
  {{"kind": "bars", "glow": 3, "header": "HEADER", "items": [{{"label": "LABEL", "value": 1.5, "display": "$1.5B", "at": "spokenword"}}], "lines": ["..."]}}
 ]}}
Also add at the top level "eras": 3 to 7 years in story order (shown on a timeline), and on every shot
"era": the index of its year in "eras", and "heroes": "team" or "solo" on title and counter shots (cartoon mascots, not on list or bars).
"sub" and "stamp" are optional. Every "at" must be a word from that shot's lines. 8 to 12 shots, 45 to 60 seconds spoken."""


def get_script(topic):
    path = ROOT / "scripts" / f"{slugify(topic)}.json"
    if not path.exists():
        exe = shutil.which("claude")
        if not exe:
            sys.exit(f"'claude' not found. Install Claude Code, or write {path} by hand.")
        print("writing script with claude -p ...")
        out = subprocess.run([exe, "-p", "--allowedTools", "WebSearch"], input=PROMPT.format(topic=topic),
                             capture_output=True, text=True, encoding="utf-8", timeout=300)
        match = re.search(r"\{.*\}", out.stdout, re.S)
        if out.returncode or not match:
            sys.exit(f"claude failed:\n{out.stdout}\n{out.stderr}")
        path.write_text(json.dumps(json.loads(match.group()), indent=2), encoding="utf-8")
    print(f"script: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


# ============ 2. voice + timing ============
def decode(path):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def spread(text, a, b):
    """Estimated word timings across a spoken span."""
    words = text.split()
    weights = [len(norm(w)) + 2 for w in words]
    out, t = [], a
    for w, n in zip(words, weights):
        d = (b - a) * n / sum(weights)
        out.append([w, t, t + d])
        t += d
    return out


def speech_spans(audio, thresh=0.018, min_gap=0.2):
    hop = SR // 100
    n = len(audio) // hop
    loud = np.abs(audio[:n * hop]).reshape(n, hop).max(1) > thresh
    spans, i = [], 0
    while i < n:
        if loud[i]:
            j = i
            while j < n and loud[j]:
                j += 1
            if spans and i / 100 - spans[-1][1] < min_gap:
                spans[-1][1] = j / 100
            else:
                spans.append([i / 100, j / 100])
            i = j
        else:
            i += 1
    return [s for s in spans if s[1] - s[0] > 0.12]


def align(lines, audio):
    """Match each script line to a stretch of speech in the recording."""
    spans = speech_spans(audio)
    if len(spans) > len(lines):        # join at the biggest pauses
        cut = sorted(sorted(range(len(spans) - 1), key=lambda k: spans[k][1] - spans[k + 1][0])[:len(lines) - 1])
        groups, s = [], 0
        for k in cut:
            groups.append([spans[s][0], spans[k][1]])
            s = k + 1
        spans = groups + [[spans[s][0], spans[-1][1]]]
    elif len(spans) < len(lines):      # not enough pauses: split by text length
        a, b = spans[0][0], spans[-1][1]
        sizes = [len(l) for l in lines]
        spans, t = [], a
        for n in sizes:
            d = (b - a) * n / sum(sizes)
            spans.append([t, t + d])
            t += d
    print(f"voice: {len(audio) / SR:.1f}s, {len(lines)} lines matched")
    return [{"text": l, "start": a, "end": b, "words": spread(l, a, b)} for l, (a, b) in zip(lines, spans)]


async def tts(text, path):
    import edge_tts
    words = []
    com = edge_tts.Communicate(text, VOICE, rate="+4%", boundary="WordBoundary")
    with open(path, "wb") as f:
        async for c in com.stream():
            if c["type"] == "audio":
                f.write(c["data"])
            elif c["type"] == "WordBoundary":
                s = c["offset"] / 1e7
                words.append([c["text"], s, s + c["duration"] / 1e7])
    return words


def elevenlabs(text, path):
    """Optional: set ELEVENLABS_API_KEY (and ELEVENLABS_VOICE_ID) in .env to use ElevenLabs instead of edge-tts."""
    import os, urllib.request
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "CwhRBWXzGAHq8TQ4Fs17")  # "Roger", the voice used for the first Reel
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
        data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2"}).encode(),
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        path.write_bytes(r.read())
    audio = decode(path)
    loud = np.flatnonzero(np.abs(audio) > 0.02)
    audio = audio[max(0, loud[0] - SR // 50): loud[-1] + SR // 10]
    return audio, spread(text, 0, len(audio) / SR)


def free_voice(lines, mock):
    import os
    (ROOT / "build").mkdir(exist_ok=True)
    chunks, timeline, t = [], [], 0.0
    for i, line in enumerate(lines):
        if mock:
            words = spread(line, 0, 0.32 * len(line.split()))
            samples = np.zeros(int(words[-1][2] * SR), np.float32)
        elif os.environ.get("ELEVENLABS_API_KEY"):
            samples, words = elevenlabs(line, ROOT / "build" / f"line{i}.mp3")
        else:
            path = ROOT / "build" / f"line{i}.mp3"
            words = asyncio.run(tts(line, path))
            audio = decode(path)
            a, b = max(0, words[0][1] - 0.03), words[-1][2] + 0.1
            samples = audio[int(a * SR):int(b * SR)]
            src = line.split()
            words = [[src[k] if len(src) == len(words) else w, s - a, e - a] for k, (w, s, e) in enumerate(words)]
        timeline.append({"text": line, "start": t, "end": t + len(samples) / SR,
                         "words": [[w, s + t, e + t] for w, s, e in words]})
        chunks += [samples, np.zeros(int(0.35 * SR), np.float32)]
        t += len(samples) / SR + 0.35
    return np.concatenate(chunks), timeline


# ============ 3. sound: music + effects, all generated here (no copyrighted audio) ============
def tone_hit(n_sec, heavy=1.0):
    x = np.arange(int(n_sec * SR)) / SR
    boom = np.sin(2 * np.pi * (38 + 90 * np.exp(-x * 28)) * x) * np.exp(-x * 5)
    return boom * heavy


def whoosh(length=0.45):
    n = int(length * SR)
    noise = np.random.default_rng(1).standard_normal(n)
    noise = np.convolve(noise, np.ones(24) / 24, mode="same")
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return noise * env * 2.2


def soundtrack(voice, cuts, hits, total):
    n = int(total * SR)
    t = np.arange(n) / SR
    drone = sum(np.sin(2 * np.pi * f * t + k) for k, f in enumerate((73.42, 110.0, 146.83, 174.61))) / 4
    drone *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 9) ** 2
    eighth = t % 0.25
    pulse = np.sin(2 * np.pi * 146.83 * t) * np.exp(-eighth * 16)
    beat = t % 0.5
    kick = np.sin(2 * np.pi * (45 + 75 * np.exp(-beat * 35)) * beat) * np.exp(-beat * 11)
    music = 0.07 * drone + 0.03 * pulse + 0.10 * kick
    music *= np.minimum(1, np.minimum(t / 1.0, (total - t) / 1.5)).clip(0)
    sfx = np.zeros(n, np.float32)

    def place(sound, at, gain):
        a = int(at * SR)
        if 0 <= a < n:
            m = min(len(sound), n - a)
            sfx[a:a + m] += sound[:m] * gain

    for c in cuts:
        place(whoosh(), c - 0.3, 0.05)
        place(tone_hit(1.2), c, 0.22)
    for h, heavy in hits:
        place(tone_hit(1.2, heavy), h, 0.28)
    v = np.zeros(n, np.float32)
    v[:min(n, len(voice))] = voice[:n]
    env = np.convolve(np.abs(v), np.ones(SR // 5) / (SR // 5), mode="same")
    duck = 1 - 0.55 * np.clip(env / 0.05, 0, 1)
    mix = v * 1.0 + music * duck + sfx
    return (mix / max(1.0, np.abs(mix).max() / 0.97)).astype(np.float32)


def write_wav(samples, path):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((samples * 32767).astype(np.int16).tobytes())


# ============ 4. graphics ============
def text_layer(text, size, fill=WHITE, name="Anton-Regular.ttf", stroke=6, glow=None, last=None,
               maxw=940, lh=1.04, outline_only=False):
    lines = text.split("\n")
    while True:
        f = font(name, size)
        widths = [PROBE.textlength(l, font=f) for l in lines]
        if max(widths) <= maxw or size <= 30:
            break
        size -= 4
    step, pad = int(size * lh), 70
    w, h = int(max(widths)) + 2 * pad + 2 * stroke, step * len(lines) + 2 * pad
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        color = last if last and i == len(lines) - 1 else fill
        if outline_only:
            d.text((w / 2, pad + step * i + step / 2), line, font=f, anchor="mm", fill=(0, 0, 0, 0),
                   stroke_width=stroke, stroke_fill=color)
        else:
            d.text((w / 2, pad + step * i + step / 2), line, font=f, anchor="mm", fill=color,
                   stroke_width=stroke, stroke_fill=(0, 0, 0))
    if glow:
        halo = Image.new("RGBA", (w, h), glow + (0,))
        halo.putalpha(img.split()[3].filter(ImageFilter.GaussianBlur(26)).point(lambda v: min(255, v * 2)))
        img = Image.alpha_composite(halo, img)
    return np.array(img)


def pill(text, bg=(226, 36, 36), fg=(255, 255, 255), size=44):
    f = font("Poppins-Bold.ttf", size)
    tw = PROBE.textlength(text, font=f)
    img = Image.new("RGBA", (int(tw + 90), size + 50))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, img.width - 1, img.height - 1), fill=bg)
    d.text((img.width / 2, img.height / 2 + 2), text, font=f, anchor="mm", fill=fg)
    return np.array(img)


def stamp_layer(text):
    f = font("Anton-Regular.ttf", 190)
    tw = PROBE.textlength(text, font=f)
    img = Image.new("RGBA", (int(tw + 120), 300))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((10, 10, img.width - 10, 290), 26, outline=RED + (255,), width=16, fill=(0, 0, 0, 120))
    d.text((img.width / 2, 152), text, font=f, anchor="mm", fill=RED)
    return np.array(img.rotate(9, expand=True, resample=Image.BICUBIC))


def card(name, sub):
    img = Image.new("RGBA", (880, 180))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 879, 179), 28, fill=(22, 20, 34, 235), outline=(255, 255, 255, 40), width=2)
    d.rectangle((0, 0, 22, 179), fill=MRED)
    f = font("Anton-Regular.ttf", 84)
    size = 84
    while PROBE.textlength(name, font=f) > 780:
        size -= 4
        f = font("Anton-Regular.ttf", size)
    d.text((60, 72), name, font=f, anchor="lm", fill=WHITE)
    d.text((62, 145), sub, font=font("Poppins-Bold.ttf", 36), anchor="lm", fill=GOLD)
    return np.array(img)


def over(frame, layer, cx, cy, scale=1.0, alpha=1.0):
    if alpha <= 0.01:
        return
    if abs(scale - 1) > 0.002:
        layer = cv2.resize(layer, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    h, w = layer.shape[:2]
    x0, y0 = int(cx - w / 2), int(cy - h / 2)
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if fx0 >= fx1 or fy0 >= fy1:
        return
    part = layer[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = part[:, :, 3:4].astype(np.uint16)
    if alpha < 1:
        a = (a * alpha).astype(np.uint16)
    region = frame[fy0:fy1, fx0:fx1]
    region[:] = ((part[:, :, :3] * a + region * (255 - a)) // 255).astype(np.uint8)


def background(glow):
    yy = (np.linspace(0, 1, H)[:, None] - HERO_Y / H) * (H / W)
    xx = np.linspace(-1, 1, W)[None, :]
    r = np.sqrt(xx ** 2 + yy ** 2)
    light = np.clip(1 - r / 1.25, 0, 1) ** 2
    img = np.array(INK, np.float32) + np.array(glow, np.float32) * light[..., None] * 0.6
    yy2, xx2 = np.mgrid[0:H, 0:W]
    cell = 18
    cx, cy = (xx2 % cell) - cell / 2, (yy2 % cell) - cell / 2
    radius = 2 + 6 * np.clip(1 - r / 1.4, 0, 1)
    dots = (cx ** 2 + cy ** 2) < radius ** 2
    img[dots] += np.array(glow, np.float32) * 0.35
    img *= (1 - 0.6 * np.clip(r - 0.7, 0, 1))[..., None]
    cv2.rectangle(img, (18, 18), (W - 18, H - 18), (255, 255, 255), 6)
    return img.clip(0, 255).astype(np.uint8)


def rays_layer():
    s = 2400
    y, x = np.mgrid[-s // 2:s // 2, -s // 2:s // 2].astype(np.float32)
    ang = np.arctan2(y, x)
    r = np.sqrt(x ** 2 + y ** 2)
    rays = (0.5 + 0.5 * np.cos(ang * 14)) ** 6 * np.clip(1 - r / 1300, 0, 1) ** 1.5
    return (rays * 26).astype(np.uint8)


class Reel:
    def __init__(self, data, lines, total):
        self.total, self.lines = total, lines
        self.shots, k = [], 0
        for s in data["shots"]:
            n = len(s["lines"])
            self.shots.append({**s, "my": lines[k:k + n]})
            k += n
        for i, s in enumerate(self.shots):
            s["start"] = 0.0 if i == 0 else s["my"][0]["start"] - 0.15
        for i, s in enumerate(self.shots):
            s["end"] = self.shots[i + 1]["start"] if i + 1 < len(self.shots) else total
        self.bgs = {g: chibi.scenery(g) for g in range(len(chibi.PALETTES))}
        rnd = np.random.default_rng(3)
        self.grain = [rnd.integers(0, 6, (H, W, 1), dtype=np.uint8).repeat(3, 2) for _ in range(6)]
        self.embers = [(rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(30, 140), rnd.uniform(1.5, 4.5),
                        rnd.uniform(0, 6.28)) for _ in range(70)]
        b = Image.new("RGBA", (420, 110), MRED + (255,))
        ImageDraw.Draw(b).text((210, 58), "SNAP FACTS", font=font("Anton-Regular.ttf", 84), anchor="mm", fill=WHITE)
        self.brand = np.array(b)
        self.brand_sub = text_layer("unofficial fan page", 28, fill=(180, 176, 200), name="Poppins-Bold.ttf",
                                    stroke=0, lh=1.2)
        self.chibis = [chibi.hero(i) for i in range(len(chibi.HEROES))]
        self.big = cv2.resize(self.chibis[0], None, fx=1.5, fy=1.5, interpolation=cv2.INTER_AREA)
        self.clouds = [(rnd.uniform(0, W), rnd.uniform(380, 900), rnd.uniform(15, 40), rnd.uniform(0.7, 1.3))
                       for _ in range(5)]
        self.eras = [str(e) for e in data.get("eras", [])][:7]
        self.badge = pill("@marvel_verse_shots · FAN-MADE", bg=(20, 16, 30), size=30)
        self.era_labels = [text_layer(e, 30, name="Poppins-Bold.ttf", stroke=4, lh=1.2) for e in self.eras]
        self.cache, self.hits = {}, []
        for s in self.shots:
            self.prepare(s)

    def at(self, shot, key, lead=0.0):
        if not key:
            return shot["start"]
        for line in shot["my"]:
            for w, a, _ in line["words"]:
                if norm(w).startswith(norm(key)):
                    return max(shot["start"], a - lead)
        return shot["start"]

    def prepare(self, s):
        k = s["kind"]
        s["L"] = {}
        if s.get("tag"):
            s["L"]["tag"] = pill(s["tag"])
        if s.get("year"):
            s["L"]["year"] = text_layer(s["year"], 520, fill=GOLD, stroke=4, outline_only=True, maxw=1000)
        if s.get("stamp"):
            s["L"]["stamp"] = stamp_layer(s["stamp"]["text"])
            s["stamp_t"] = self.at(s, s["stamp"]["at"])
            self.hits.append((s["stamp_t"], 1.4))
        if isinstance(s.get("sub"), str):
            s["sub"] = {"text": s["sub"]}
        if s.get("sub"):
            s["L"]["sub"] = text_layer(s["sub"]["text"], 50, fill=GOLD, name="Poppins-Bold.ttf", stroke=4, lh=1.3)
            s["sub_t"] = self.at(s, s["sub"].get("at")) + (0.5 if not s["sub"].get("at") else 0)
        if k == "title":
            s["states_t"] = []
            for i, st in enumerate(s["states"]):
                t0 = self.at(s, st.get("at"), 0.1)
                s["states_t"].append(t0)
                s["L"][f"state{i}"] = text_layer(st["text"], 180, last=GOLD, glow=(255, 150, 40) if i else None)
                if i:
                    self.hits.append((t0, 1.0))
        elif k == "counter":
            s["count_t"] = self.at(s, s.get("at"), 0.1)
            self.hits.append((s["count_t"] + 1.3, 0.8))
        elif k == "list":
            s["L"]["header"] = text_layer(s["header"], 110, fill=WHITE, last=GOLD)
            s["items_t"] = [self.at(s, it["at"], 0.15) for it in s["items"]]
            for i, it in enumerate(s["items"]):
                s["L"][f"item{i}"] = card(it["name"], it["sub"])
        elif k == "bars":
            s["L"]["header"] = text_layer(s["header"], 110, fill=WHITE, last=GOLD)
            s["items_t"] = [self.at(s, it["at"], 0.15) for it in s["items"]]
            for i, it in enumerate(s["items"]):
                s["L"][f"label{i}"] = text_layer(it["label"], 46, name="Poppins-Bold.ttf", stroke=4, lh=1.3)
                s["L"][f"value{i}"] = text_layer(it["display"], 110, fill=GOLD, glow=(255, 150, 40))

    def num_layer(self, text):
        if text not in self.cache:
            self.cache[text] = text_layer(text, 230, fill=GOLD, glow=(255, 140, 30), maxw=980)
        return self.cache[text]

    # ---- shot drawing ----
    def hero_motion(self, t, t0):
        dt = t - t0
        p = ease(dt / 0.3)
        scale = 1 + 0.45 * (1 - p) + 0.012 * max(0, dt)
        shake = 22 * max(0, 1 - dt / 0.35)
        rnd = random.Random(int(t * 1000))
        dx = rnd.uniform(-shake, shake) + 6 * math.sin(t * 1.3)
        dy = rnd.uniform(-shake, shake) + 5 * math.sin(t * 0.9)
        return scale, dx, dy, min(1, dt / 0.1)

    def draw_shot(self, f, s, t):
        L, lt = s["L"], t - s["start"]
        who = s.get("heroes")
        if who:
            p = ease(lt / 0.6)
            if who == "team":
                for k, (x, sc) in enumerate(zip((150, 335, 540, 745, 930), (0.8, 0.9, 1.05, 0.9, 0.8))):
                    bob = 12 * abs(math.sin(t * 3.2 + k * 1.3))
                    over(f, self.chibis[k], x, 1610 - bob + 500 * (1 - ease((lt - 0.08 * k) / 0.5)), sc)
            else:
                bob = 14 * abs(math.sin(t * 3))
                over(f, self.big, W / 2, 1560 - bob + 600 * (1 - p), 1)

        if "tag" in L:
            p = ease(lt / 0.35)
            over(f, L["tag"], W / 2, 430 - 40 * (1 - p), 1, p)
        k = s["kind"]
        if k == "title":
            idx = max(i for i, t0 in enumerate(s["states_t"]) if t0 <= t or i == 0)
            t0 = max(s["start"], s["states_t"][idx]) if idx else s["start"]
            sc, dx, dy, a = self.hero_motion(t, t0)
            layer = L[f"state{idx}"]
            over(f, layer, W / 2 + dx, HERO_Y + dy, sc, a)
            bottom = HERO_Y + layer.shape[0] / 2 - 40
        elif k == "counter":
            p = ease((t - s["count_t"]) / 1.3)
            text = f'{s.get("prefix", "")}{s["value"] * p:,.0f}{s.get("suffix", "")}'
            layer = self.num_layer(text)
            done = t - s["count_t"] - 1.3
            pop = 1 + 0.12 * max(0, 1 - done / 0.25) if done > 0 else 1
            sc, dx, dy, a = self.hero_motion(t, s["start"])
            over(f, layer, W / 2 + dx, HERO_Y + dy, sc * pop, a)
            bottom = HERO_Y + layer.shape[0] / 2 - 5
        elif k == "list":
            sc, dx, dy, a = self.hero_motion(t, s["start"])
            over(f, L["header"], W / 2 + dx, 530 + dy, sc, a)
            for i, t0 in enumerate(s["items_t"]):
                p = ease((t - t0) / 0.35)
                if t >= t0:
                    over(f, L[f"item{i}"], W / 2 + 700 * (1 - p), 760 + 185 * i, 1, p)
            bottom = None
        elif k == "bars":
            sc, dx, dy, a = self.hero_motion(t, s["start"])
            over(f, L["header"], W / 2 + dx, 530 + dy, sc, a)
            top = max(it["value"] for it in s["items"])
            for i, (it, t0) in enumerate(zip(s["items"], s["items_t"])):
                if t < t0:
                    continue
                y = 720 + 280 * i
                p = ease((t - t0) / 0.9)
                over(f, L[f"label{i}"], W / 2, y, 1, min(1, (t - t0) / 0.2))
                x1 = 90 + int(900 * it["value"] / top * p)
                cv2.rectangle(f, (90, y + 50), (max(91, x1), y + 150), GOLD, -1, cv2.LINE_AA)
                cv2.rectangle(f, (90, y + 50), (max(91, x1), y + 70), (255, 236, 160), -1, cv2.LINE_AA)
                if p > 0.6:
                    val = L[f"value{i}"]
                    vw = val.shape[1] - 120
                    cx = x1 - vw / 2 if x1 - vw > 120 else x1 + vw / 2 + 20
                    over(f, val, min(W - vw / 2 - 20, cx), y + 100, 1, (p - 0.6) / 0.4)
            bottom = None
        if "sub" in L and t >= s["sub_t"] and bottom:
            p = ease((t - s["sub_t"]) / 0.4)
            over(f, L["sub"], W / 2, bottom + 40 * (1 - p), 1, p)
        if "stamp" in L and t >= s["stamp_t"]:
            dt = t - s["stamp_t"]
            p = ease(dt / 0.18)
            y = HERO_Y if k != "list" else 1000
            over(f, L["stamp"], W / 2, y + 30, 2.2 - 1.2 * p, min(1, dt / 0.08))

    def tracker(self, f, s, t):
        over(f, self.badge, W / 2, 95)
        if len(self.eras) < 2:
            return
        x0, x1, y = 110, 970, 300
        xs = [x0 + (x1 - x0) * k / (len(self.eras) - 1) for k in range(len(self.eras))]
        i = self.shots.index(s)
        prev = self.shots[i - 1].get("era", 0) if i else 0
        cur = prev + (s.get("era", 0) - prev) * ease((t - s["start"]) / 0.6)
        pos = x0 + (x1 - x0) * cur / (len(self.eras) - 1)
        cv2.line(f, (x0, y), (x1, y), (30, 22, 40), 16, cv2.LINE_AA)
        cv2.line(f, (x0, y), (x1, y), (255, 255, 255), 8, cv2.LINE_AA)
        cv2.line(f, (x0, y), (int(pos), y), MRED, 8, cv2.LINE_AA)
        for k, x in enumerate(xs):
            cv2.circle(f, (int(x), y), 13, (30, 22, 40), -1, cv2.LINE_AA)
            cv2.circle(f, (int(x), y), 9, MRED if x <= pos + 1 else (255, 255, 255), -1, cv2.LINE_AA)
            over(f, self.era_labels[k], x, y + 42)
        r = int(20 + 4 * math.sin(t * 6))
        cv2.circle(f, (int(pos), y), r + 5, (30, 22, 40), -1, cv2.LINE_AA)
        cv2.circle(f, (int(pos), y), r, (255, 206, 40), -1, cv2.LINE_AA)

    def captions(self, f, t):
        line = next((l for l in self.lines if l["start"] - 0.05 <= t <= l["end"] + 0.3), None)
        if not line:
            return
        words = line["words"]
        cur = max([i for i, w in enumerate(words) if w[1] <= t] or [0])
        g = cur // 3 * 3
        key = ("cap", id(line), cur)
        if key not in self.cache:
            group = words[g:g + 3]
            size = 76
            text = " ".join(w[0] for w in group)
            while PROBE.textlength(text, font=font("Poppins-Bold.ttf", size)) > 960 and size > 40:
                size -= 4
            fnt = font("Poppins-Bold.ttf", size)
            img = Image.new("RGBA", (W, 200))
            d = ImageDraw.Draw(img)
            x = (W - PROBE.textlength(text, font=fnt)) / 2
            for i, (w, *_) in enumerate(group):
                active = i == cur - g
                d.text((x, 100), w, font=fnt, anchor="lm", fill=(255, 206, 40) if active else WHITE,
                       stroke_width=9, stroke_fill=(0, 0, 0))
                x += PROBE.textlength(w + " ", font=fnt)
            self.cache[key] = np.array(img)
        start = words[g][1]
        pop = 0.9 + 0.1 * ease((t - start) / 0.12)
        over(f, self.cache[key], W / 2, CAPTION_Y, pop)

    def frame(self, n):
        t = n / FPS
        i = max(k for k, s in enumerate(self.shots) if s["start"] <= t or k == 0)
        s = self.shots[i]
        f = self.bgs[s.get("glow", 0) % len(GLOWS)].copy()
        for x, y, speed, sc in self.clouds:
            xx = int((x + speed * t) % (W + 300) - 150)
            for dx, dy, r in ((0, 0, 50), (45, -20, 60), (95, 0, 48)):
                cv2.circle(f, (xx + int(dx * sc), int(y + dy * sc)), int(r * sc), (255, 255, 255), -1, cv2.LINE_AA)
        self.draw_shot(f, s, t)
        self.tracker(f, s, t)
        cv2.rectangle(f, (0, 0), (int(W * t / self.total), 12), GOLD, -1)
        self.captions(f, t)
        g = n // 3

        lt = t - s["start"]
        if i and lt < 0.1:
            f = cv2.addWeighted(f, 1 - 0.3 * (1 - lt / 0.1), np.full_like(f, 255), 0.3 * (1 - lt / 0.1), 0)
        return f


def render(reel, wav, out):
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames = int(reel.total * FPS)
    for n in range(frames):
        proc.stdin.write(reel.frame(n).tobytes())
        if n % 300 == 0:
            print(f"  frame {n}/{frames}")
    proc.stdin.close()
    if proc.wait():
        sys.exit("ffmpeg failed")


def next_topic():
    for line in (ROOT / "topics.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not (ROOT / "output" / f"{slugify(line)}.mp4").exists():
            return line.strip()
    sys.exit("All topics are done. Add more to topics.txt.")


def load_env():
    import os
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def main():
    load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic", nargs="?", help="default: next unmade line in topics.txt")
    ap.add_argument("--mock-voice", action="store_true", help="silent layout test, no network")
    ap.add_argument("--frames", help="only save stills at these seconds, e.g. 1,10,30")
    args = ap.parse_args()
    topic = args.topic or next_topic()
    name = slugify(topic)
    data = get_script(topic)
    lines = [l for s in data["shots"] for l in s["lines"]]
    own = ROOT / "voices" / f"{name}.mp3"
    if own.exists() and not args.mock_voice:
        voice = decode(own)
        timeline = align(lines, voice)
    else:
        voice, timeline = free_voice(lines, args.mock_voice)
    total = len(voice) / SR + 0.8
    reel = Reel(data, timeline, total)
    for d in ("build", "output"):
        (ROOT / d).mkdir(exist_ok=True)
    if args.frames:
        for sec in args.frames.split(","):
            cv2.imwrite(str(ROOT / "build" / f"still_{sec}.jpg"),
                        cv2.cvtColor(reel.frame(int(float(sec) * FPS)), cv2.COLOR_RGB2BGR))
        return
    wav = ROOT / "build" / "audio.wav"
    write_wav(soundtrack(voice, [s["start"] for s in reel.shots[1:]], reel.hits, total), wav)
    out = ROOT / "output" / f"{name}.mp4"
    render(reel, wav, out)
    out.with_suffix(".txt").write_text(data.get("caption", ""), encoding="utf-8")
    print(f"done: {out.relative_to(ROOT)} ({total:.1f}s)")


if __name__ == "__main__":
    main()
