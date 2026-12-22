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
import scene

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
            for attempt in range(4):  # the free voice service sometimes drops a request
                try:
                    words = asyncio.run(tts(line, path))
                    if words:
                        break
                except Exception as e:
                    print(f"  voice retry {attempt + 1}: {e}")
                import time
                time.sleep(8 * (attempt + 1))
            else:
                raise RuntimeError(f"voice service failed for: {line}")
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


PROP_WORDS = [
    ("money", ("$", "dollar", "million", "billion", "money", "price", "paid", "bought", "cents", "loan")),
    ("comic", ("comic", "issue", "cover", "publisher")),
    ("trophy", ("record", "oscar", "won", "number one", "biggest", "first ever", "history")),
    ("contract", ("rights", "deal", "contract", "studio", "sold", "trademark", "secure")),
    ("clapper", ("filming", "filmed", "shoot", "cast", "director", "role", "actor", "played", "scene")),
    ("film", ("film", "movie", "cinema", "premiere", "saga", "screen", "credits", "box office")),
]


def pick_prop(shot):
    if shot["kind"] == "counter" and shot.get("prefix") == "$":
        return "money"
    text = " ".join(shot["lines"]).lower()
    for name, words in PROP_WORDS:
        if any(w in text for w in words):
            return name
    return None


class Reel:
    """Full-frame cartoon layout: header + multi-track timeline, headline, scene with big heroes, captions."""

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
        self.eras = [str(e) for e in data.get("eras", [])]
        self.tracks = data.get("tracks") or ["THE COMICS", "THE MOVIES", "THE RECORDS"]
        self.chibis = [chibi.cast_member(i) for i in range(len(chibi.CAST))]
        self.heads = [scene.head(c, 58, (110, 70, 330, 290)) for c in self.chibis]
        self.props = {}
        self.bg = {}
        for i, s in enumerate(self.shots):
            variant = "burst" if s["kind"] == "title" and s.get("stamp") is None and i % 4 == 2 else "city"
            key = (s.get("glow", i) + i, variant)
            if key not in self.bg:
                self.bg[key] = scene.backdrop(key[0], variant, seed=i * 7 + 3)
            s["bgkey"] = key
            s["accent"] = scene.PALETTES[key[0] % len(scene.PALETTES)]["accent"]
        rnd = np.random.default_rng(5)
        self.dots = [(rnd.uniform(0, W), rnd.uniform(600, 1800), rnd.uniform(8, 30), rnd.uniform(2, 5))
                     for _ in range(40)]
        self.handle = text_layer("@marvel_verse_shots", 34, name="Poppins-Bold.ttf", stroke=0, lh=1.3, maxw=700)
        self.fanmade = pill("FAN-MADE · UNOFFICIAL", bg=(40, 34, 52), fg=(230, 226, 240), size=24)
        self.track_labels = [text_layer(t, 34, fill=c, name="ArchivoBlack-Regular.ttf", stroke=5, lh=1.2, maxw=600)
                             for t, c in zip(self.tracks, ((255, 200, 70), (110, 170, 255), (255, 90, 110)))]
        sh = Image.new("RGBA", (300, 70))
        ImageDraw.Draw(sh).ellipse((20, 15, 280, 55), fill=(0, 0, 0, 255))
        self.shadow = np.array(sh.filter(ImageFilter.GaussianBlur(10)))
        self.cache, self.hits = {}, []
        for i, s in enumerate(self.shots):
            self.prepare(i, s)

    def at(self, shot, key, lead=0.0):
        if not key:
            return shot["start"]
        for line in shot["my"]:
            for w, a, _ in line["words"]:
                if norm(w).startswith(norm(key)):
                    return max(shot["start"], a - lead)
        return shot["start"]

    def headline(self, text, size=100):
        return text_layer(" ".join(text.split("\\n")) if "\\n" in text else text.replace("\n", " "), size,
                          name="ArchivoBlack-Regular.ttf", stroke=10, maxw=980, lh=1.12)

    def prepare(self, i, s):
        k, L = s["kind"], {}
        s["L"] = L
        year = self.eras[s["era"]] if self.eras and isinstance(s.get("era"), int) and s["era"] < len(self.eras) else ""
        tag = s.get("tag", "")
        label = tag if (not year or tag == year or not tag) else f"{year} · {tag}"
        label = label or year
        if label:
            L["era"] = self.era_pill(label.upper(), s["accent"])
        if isinstance(s.get("sub"), str):
            s["sub"] = {"text": s["sub"]}
        if s.get("sub"):
            L["sub"] = text_layer(s["sub"]["text"], 46, fill=GOLD, name="Poppins-Bold.ttf", stroke=6, lh=1.3)
            s["sub_t"] = self.at(s, s["sub"].get("at")) + (0.5 if not s["sub"].get("at") else 0)
        if s.get("stamp"):
            L["stamp"] = stamp_layer(s["stamp"]["text"])
            s["stamp_t"] = self.at(s, s["stamp"]["at"])
            self.hits.append((s["stamp_t"], 1.4))
        # cast for this shot
        who = s.get("heroes") or ("team" if k == "title" else None)
        if k in ("list", "bars"):
            who = None
        heroes = len(self.chibis) - 1  # the last cast member, NOX, is the villain
        s["cast"] = [(i + j) % heroes for j in range(3 if who == "team" else 1)] if who else []
        if s.get("stamp") and s["cast"]:
            s["cast"][len(s["cast"]) // 2] = heroes
        s["prop"] = pick_prop(s) if who == "solo" else None
        if s["prop"] and s["prop"] not in self.props:
            self.props[s["prop"]] = chibi.prop(s["prop"])
        if k == "title":
            s["states_t"] = []
            for j, st in enumerate(s["states"]):
                t0 = self.at(s, st.get("at"), 0.1)
                s["states_t"].append(t0)
                L[f"state{j}"] = self.headline(st["text"])
                if j:
                    self.hits.append((t0, 1.0))
        elif k == "counter":
            s["count_t"] = min(self.at(s, s.get("at"), 0.1), s["start"] + 0.3)
            self.hits.append((s["count_t"] + 1.3, 0.8))
        elif k == "list":
            L["header"] = self.headline(s["header"], 84)
            s["items_t"] = [self.at(s, it["at"], 0.15) for it in s["items"]]
            for j, it in enumerate(s["items"]):
                L[f"item{j}"] = card(it["name"], it["sub"])
        elif k == "bars":
            L["header"] = self.headline(s["header"], 84)
            s["items_t"] = [self.at(s, it["at"], 0.15) for it in s["items"]]
            for j, it in enumerate(s["items"]):
                L[f"label{j}"] = text_layer(it["label"], 46, name="Poppins-Bold.ttf", stroke=5, lh=1.3)
                L[f"value{j}"] = text_layer(it["display"], 110, fill=GOLD, glow=(255, 150, 40))

    def era_pill(self, text, accent):
        f = font("ArchivoBlack-Regular.ttf", 38)
        tw = PROBE.textlength(text, font=f)
        img = Image.new("RGBA", (int(tw + 90), 78))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((3, 3, img.width - 4, 74), 37, fill=(16, 12, 26, 235), outline=accent, width=5)
        d.text((img.width / 2, 40), text, font=f, anchor="mm", fill=(255, 230, 150))
        return np.array(img)

    def num_layer(self, text):
        if text not in self.cache:
            self.cache[text] = text_layer(text, 170, fill=GOLD, glow=(255, 140, 30), maxw=1000)
        return self.cache[text]

    def header(self, f, s, t):
        over(f, self.handle, 40 + self.handle.shape[1] / 2 - 70, 92)
        left = max(0, self.total - t)
        key = ("clock", int(left))
        if key not in self.cache:
            self.cache[key] = text_layer(f"{int(left) // 60}:{int(left) % 60:02d}", 34, name="Poppins-Bold.ttf",
                                         stroke=0, lh=1.3)
        clock = self.cache[key]
        over(f, clock, W - 40 - clock.shape[1] / 2 + 70, 92)
        over(f, self.fanmade, 40 + self.fanmade.shape[1] / 2, 148)
        if "era" in s["L"]:
            lt = t - s["start"]
            over(f, s["L"]["era"], W / 2, 232 - 20 * (1 - ease(lt / 0.3)), 1, min(1, lt / 0.2))
        # three tracks merging into one node
        ys, node = (310, 368, 426), (986, 368)
        cols = ((255, 200, 70), (90, 160, 255), (255, 80, 100))
        x_end = 820
        for y, c in zip(ys, cols):
            cv2.line(f, (36, y), (x_end, y), (14, 10, 22), 14, cv2.LINE_AA)
            cv2.line(f, (36, y), (x_end, y), c, 6, cv2.LINE_AA)
            pts = np.array([(x_end + (node[0] - x_end) * u, y + (node[1] - y) * (u * u * (3 - 2 * u)))
                            for u in np.linspace(0, 1, 20)], np.int32)
            cv2.polylines(f, [pts], False, c, 6, cv2.LINE_AA)
        for lab, y in zip(self.track_labels, ys):
            over(f, lab, x_end - lab.shape[1] / 2 + 50, y - 2)
        pulse = int(16 + 3 * math.sin(t * 5))
        cv2.circle(f, node, pulse + 6, (14, 10, 22), -1, cv2.LINE_AA)
        cv2.circle(f, node, pulse, (60, 230, 110), 5, cv2.LINE_AA)
        # progress along the main track, with hero avatars riding it
        x = 60 + (x_end - 260 - 60) * min(1, t / self.total)
        cv2.line(f, (36, ys[1]), (int(x), ys[1]), (210, 235, 255), 10, cv2.LINE_AA)
        for yy in range(286, 452, 14):
            cv2.line(f, (int(x) + 40, yy), (int(x) + 40, yy + 7), (220, 220, 235), 2)
        n = 2 + min(3, int(3 * t / self.total))
        for j in range(n):
            over(f, self.heads[j % len(self.heads)], x - j * 44 + 10, ys[1])

    def cast(self, f, s, t, lt, bottom=1430):
        ids = s["cast"]
        if not ids:
            return
        if len(ids) == 1:
            x0 = W / 2 - 130 if s.get("prop") else W / 2
            spots = [(x0, 1.2 if s["kind"] != "counter" else 0.95)]
        else:
            spots = [(250, 0.95), (W / 2, 1.12), (830, 0.95)]
        order = [0, 2, 1] if len(ids) == 3 else [0]
        for j in order:
            cid, (x, sc) = ids[j], spots[j]
            p = ease((lt - 0.08 * j) / 0.45)
            bob = 10 * abs(math.sin(t * 3.1 + j * 1.7))
            sprite = self.chibis[cid]
            h = sprite.shape[0] * sc
            slide = (1 - p) * (380 if x < W / 2 else -380 if x > W / 2 else 0)
            y = bottom - h / 2 - bob + (1 - p) * (260 if x == W / 2 else 0)
            # shadow
            if p > 0.5:
                over(f, self.shadow, x + slide, bottom + 4, sc, 0.45 * p)
            over(f, sprite, x + slide, y, sc, min(1, p * 1.5))
        if s.get("prop"):
            p = ease((lt - 0.25) / 0.4)
            if p > 0:
                bob = 14 * math.sin(t * 2.4)
                spin = 1 + 0.06 * math.sin(t * 3)
                over(f, self.props[s["prop"]], W / 2 + 250, 1130 + bob + 200 * (1 - p), 1.15 * spin, p)

    def draw_shot(self, f, s, t):
        L, lt, k = s["L"], t - s["start"], s["kind"]
        self.cast(f, s, t, lt)
        if k == "title":
            idx = max(i for i, t0 in enumerate(s["states_t"]) if t0 <= t or i == 0)
            t0 = max(s["start"], s["states_t"][idx]) if idx else s["start"]
            dt = t - t0
            p = ease(dt / 0.28)
            shake = 16 * max(0, 1 - dt / 0.3)
            rnd = random.Random(int(t * 1000))
            layer = L[f"state{idx}"]
            over(f, layer, W / 2 + rnd.uniform(-shake, shake), 690 + rnd.uniform(-shake, shake),
                 1 + 0.4 * (1 - p), min(1, dt / 0.1))
            sub_y = 690 + layer.shape[0] / 2 - 40
        elif k == "counter":
            p = ease((t - s["count_t"]) / 1.3)
            text = f'{s.get("prefix", "")}{s["value"] * p:,.0f}{s.get("suffix", "")}'
            done = t - s["count_t"] - 1.3
            pop = 1 + 0.12 * max(0, 1 - done / 0.25) if done > 0 else 1
            layer = self.num_layer(text)
            over(f, layer, W / 2, 700, pop * (1 + 0.3 * (1 - ease(lt / 0.25))), min(1, lt / 0.1))
            sub_y = 700 + layer.shape[0] / 2 - 30
        elif k == "list":
            over(f, L["header"], W / 2, 690, 1 + 0.3 * (1 - ease(lt / 0.25)), min(1, lt / 0.1))
            for j, t0 in enumerate(s["items_t"]):
                if t >= t0:
                    p = ease((t - t0) / 0.35)
                    over(f, L[f"item{j}"], W / 2 + 700 * (1 - p), 880 + 190 * j, 1, p)
            sub_y = None
        else:  # bars
            over(f, L["header"], W / 2, 690, 1 + 0.3 * (1 - ease(lt / 0.25)), min(1, lt / 0.1))
            top = max(it["value"] for it in s["items"])
            for j, (it, t0) in enumerate(zip(s["items"], s["items_t"])):
                if t < t0:
                    continue
                y = 860 + 260 * j
                p = ease((t - t0) / 0.9)
                over(f, L[f"label{j}"], W / 2, y, 1, min(1, (t - t0) / 0.2))
                x1 = 90 + int(900 * it["value"] / top * p)
                cv2.rectangle(f, (90, y + 50), (max(91, x1), y + 150), GOLD, -1, cv2.LINE_AA)
                cv2.rectangle(f, (90, y + 50), (max(91, x1), y + 70), (255, 236, 160), -1, cv2.LINE_AA)
                if p > 0.6:
                    val = L[f"value{j}"]
                    vw = val.shape[1] - 120
                    cx = x1 - vw / 2 if x1 - vw > 120 else x1 + vw / 2 + 20
                    over(f, val, min(W - vw / 2 - 20, cx), y + 100, 1, (p - 0.6) / 0.4)
            sub_y = None
        if "sub" in L and sub_y and t >= s["sub_t"]:
            p = ease((t - s["sub_t"]) / 0.4)
            over(f, L["sub"], W / 2, sub_y + 30 * (1 - p), 1, p)
        if "stamp" in L and t >= s["stamp_t"]:
            dt = t - s["stamp_t"]
            p = ease(dt / 0.18)
            over(f, L["stamp"], W / 2, 1000 if k != "list" else 1050, 2.2 - 1.2 * p, min(1, dt / 0.08))

    def captions(self, f, s, t):
        line = next((l for l in self.lines if l["start"] - 0.05 <= t <= l["end"] + 0.3), None)
        if not line:
            return
        words = line["words"]
        cur = max([i for i, w in enumerate(words) if w[1] <= t] or [0])
        g = cur // 6 * 6
        key = ("cap", id(line), cur)
        if key not in self.cache:
            group = [w[0] for w in words[g:g + 6]]
            fnt = font("Poppins-Bold.ttf", 66)
            rows, row = [], []
            for w in group:
                trial = " ".join(row + [w])
                if row and PROBE.textlength(trial, font=fnt) > 900:
                    rows.append(row)
                    row = [w]
                else:
                    row.append(w)
            rows.append(row)
            img = Image.new("RGBA", (W, 100 * len(rows) + 40))
            d = ImageDraw.Draw(img)
            idx = 0
            for r, ws in enumerate(rows):
                x = (W - PROBE.textlength(" ".join(ws), font=fnt)) / 2
                for w in ws:
                    active = g + idx == cur
                    d.text((x, 70 + 92 * r), w, font=fnt, anchor="lm", fill=GOLD if active else WHITE,
                           stroke_width=10, stroke_fill=(10, 8, 16))
                    x += PROBE.textlength(w + " ", font=fnt)
                    idx += 1
            self.cache[key] = np.array(img)
        layer = self.cache[key]
        y = 1330 if s["kind"] not in ("list", "bars") else 1520
        pop = 0.92 + 0.08 * ease((t - words[g][1]) / 0.12)
        over(f, layer, W / 2, y, pop)

    def frame(self, n):
        t = n / FPS
        i = max(k for k, s in enumerate(self.shots) if s["start"] <= t or k == 0)
        s = self.shots[i]
        f = self.bg[s["bgkey"]].copy()
        for x, y, speed, r in self.dots:
            yy = (y - speed * t) % 1300 + 560
            cv2.circle(f, (int(x), int(yy)), int(r), (255, 255, 255), -1, cv2.LINE_AA)
        self.draw_shot(f, s, t)
        self.header(f, s, t)
        self.captions(f, s, t)
        cv2.rectangle(f, (0, 0), (int(W * t / self.total), 8), GOLD, -1)
        lt = t - s["start"]
        if i and lt < 0.1:
            a = 0.3 * (1 - lt / 0.1)
            f = cv2.addWeighted(f, 1 - a, np.full_like(f, 255), a, 0)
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
        global VOICE
        for vname in (VOICE, VOICE, "en-US-BrianNeural", "en-US-ChristopherNeural"):
            VOICE = vname
            try:
                voice, timeline = free_voice(lines, args.mock_voice)
                break
            except RuntimeError as e:
                print(f"  {e}; trying the whole narration again with {vname}")
                import time
                time.sleep(30)
        else:
            sys.exit("voice service unavailable")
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
