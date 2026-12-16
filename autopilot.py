#!/usr/bin/env python3
"""Snap Facts autopilot: idea -> script -> voice -> video -> GitHub -> Instagram Reel, on a schedule.

    python autopilot.py                  # make and post the next Reel now
    python autopilot.py --no-post        # make it, push it, but don't post
    python autopilot.py --ideas 10       # just add 10 fresh ideas to topics.txt
    python autopilot.py --install 18:30  # run every day at 18:30 on this computer
"""
import argparse, json, os, platform, shutil, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import make  # noqa: E402

GRAPH = "https://graph.facebook.com/v21.0"
IDEA_PROMPT = """You run @marvel_verse_shots, an unofficial Instagram page of true Marvel behind-the-scenes stories (one per 60s Reel).
Suggest {n} NEW topics: surprising, verifiable, story-shaped (a hook, a turn, a payoff). Mix eras: comics history, casting,
box office, deals, near-misses, and what leads into Avengers: Doomsday and Secret Wars.
Already done, do not repeat: {done}
Reply with ONLY the topics, one per line, 3 to 7 words each, no numbering."""


def log(msg):
    line = f"[{time.strftime('%Y-%m-%d %H:%M')}] {msg}"
    print(line)
    with open(ROOT / "autopilot.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def topics():
    return [l.strip() for l in (ROOT / "topics.txt").read_text(encoding="utf-8").splitlines() if l.strip()]


def add_ideas(n):
    exe = shutil.which("claude")
    if not exe:
        sys.exit("Install Claude Code (`claude`) and log in, so the autopilot can invent topics.")
    out = subprocess.run([exe, "-p", "--allowedTools", "WebSearch"],
                         input=IDEA_PROMPT.format(n=n, done="; ".join(topics())),
                         capture_output=True, text=True, encoding="utf-8", timeout=300)
    new = [l.strip(" -•*0123456789.").strip() for l in out.stdout.splitlines()]
    new = [l for l in new if 2 <= len(l.split()) <= 9 and l.lower() not in {t.lower() for t in topics()}][:n]
    with open(ROOT / "topics.txt", "a", encoding="utf-8") as f:
        f.writelines(t + "\n" for t in new)
    log(f"added {len(new)} ideas: {new}")
    return new


def next_topic():
    for t in topics():
        if not (ROOT / "output" / f"{make.slugify(t)}.mp4").exists():
            return t
    add_ideas(7)
    return next_topic()


def git_push(name):
    if not (ROOT / ".git").exists():
        log("not a git repo, skipping push")
        return
    for cmd in (["git", "add", "output", "scripts", "topics.txt", "posted.json"],
                ["git", "commit", "-m", f"Reel: {name}"], ["git", "push"]):
        subprocess.run(cmd, cwd=ROOT, check=False)


def api(path, params, method="POST"):
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}" + ("" if method == "POST" else "?" + data.decode())
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method)
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def post_reel(name, caption):
    token, user = os.environ.get("IG_ACCESS_TOKEN"), os.environ.get("IG_USER_ID")
    base = os.environ.get("VIDEO_BASE_URL")
    if not base and os.environ.get("GITHUB_REPO"):  # jsDelivr serves the committed file as video/mp4
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        base = f"https://cdn.jsdelivr.net/gh/{os.environ['GITHUB_REPO']}@{sha}/output"
    if not (token and user and base):
        log("Instagram keys missing in .env: video made, post it by hand")
        return None
    url = f"{base}/{name}.mp4"
    time.sleep(30)  # let the CDN pick up the freshly pushed file
    box = api(f"{user}/media", {"media_type": "REELS", "video_url": url, "caption": caption,
                                "share_to_feed": "true", "access_token": token})["id"]
    for _ in range(60):  # Instagram downloads and processes the video
        status = api(box, {"fields": "status_code", "access_token": token}, "GET").get("status_code")
        if status == "FINISHED":
            break
        if status == "ERROR":
            raise RuntimeError("Instagram could not process the video")
        time.sleep(10)
    media = api(f"{user}/media_publish", {"creation_id": box, "access_token": token})["id"]
    log(f"posted to Instagram: media {media}")
    return media


def install(at):
    hh, mm = at.split(":")
    py, here = sys.executable, str(ROOT)
    if platform.system() == "Windows":
        cmd = ["schtasks", "/create", "/f", "/tn", "SnapFactsAutopilot", "/sc", "DAILY", "/st", f"{hh}:{mm}",
               "/tr", f'cmd /c cd /d "{here}" && "{py}" autopilot.py >> autopilot.log 2>&1']
        subprocess.run(cmd, check=True)
    else:
        line = f'{int(mm)} {int(hh)} * * * cd "{here}" && "{py}" autopilot.py >> autopilot.log 2>&1'
        old = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
        keep = [l for l in old.splitlines() if "autopilot.py" not in l]
        subprocess.run(["crontab", "-"], input="\n".join(keep + [line]) + "\n", text=True, check=True)
    print(f"Scheduled: a new Reel every day at {at}. The computer must be on and online then.")


def main():
    make.load_env()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-post", action="store_true")
    ap.add_argument("--ideas", type=int)
    ap.add_argument("--install", metavar="HH:MM")
    a = ap.parse_args()
    if a.install:
        return install(a.install)
    if a.ideas:
        return add_ideas(a.ideas)
    topic = next_topic()
    name = make.slugify(topic)
    log(f"making: {topic}")
    subprocess.run([sys.executable, str(ROOT / "make.py"), topic], cwd=ROOT, check=True)
    posted = ROOT / "posted.json"
    history = json.loads(posted.read_text()) if posted.exists() else []
    history.append({"topic": topic, "file": f"output/{name}.mp4", "made": time.strftime("%Y-%m-%d %H:%M")})
    posted.write_text(json.dumps(history, indent=2))
    git_push(name)
    if not a.no_post:
        caption = (ROOT / "output" / f"{name}.txt").read_text(encoding="utf-8")
        history[-1]["instagram_id"] = post_reel(name, caption)
        posted.write_text(json.dumps(history, indent=2))
        git_push(name)


if __name__ == "__main__":
    main()
