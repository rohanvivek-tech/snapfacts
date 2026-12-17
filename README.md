# Marvel Verse Shots

**Instagram: [@marvel_verse_shots](https://www.instagram.com/marvel_verse_shots/)**

An unofficial Marvel fan page on Instagram: one true story behind the films per Reel, under about a minute.

## Run it

    pip install -r requirements.txt
    python make.py "marvel bet"     # uses the checked script in scripts/
    python make.py "any new topic"  # writes the script with claude -p first
    python make.py                  # makes the next unmade topic in topics.txt

Output: `output/<topic>.mp4` (1080x1920, 30 fps, Reel) and a `.txt` post caption. `--frames 1,10,30` saves test stills only.
Python 3.9+. ffmpeg comes with `imageio-ffmpeg`. New topics need Claude Code installed and logged in.
The voice needs an internet connection. No API keys are needed.

## Autopilot (ideas, videos and posts on a schedule)

    python autopilot.py --install 18:30   # every day at 18:30: next topic -> Reel -> GitHub -> Instagram
    python autopilot.py                   # do one run now
    python autopilot.py --no-post         # make and push, post by hand
    python autopilot.py --ideas 10        # Claude invents 10 new topics into topics.txt

When `topics.txt` runs out, Claude invents new, non-repeating topics. Every run is logged to `autopilot.log`
and `posted.json`. To post automatically, copy `.env.example` to `.env` and fill in the Instagram Graph API
values (needs an Instagram Business/Creator account linked to a Facebook Page). Without them it still makes
and pushes the video. Scheduling uses cron on Mac/Linux and Task Scheduler on Windows.

## Daily posting on GitHub (no laptop needed)

`.github/workflows/daily-reel.yml` runs `autopilot.py` each evening (started by a Claude scheduled task, which then
posts the Reel to Instagram through the browser) for 30 days
(17 Dec 2026 to 15 Jan 2027; the first Reel was posted by hand on 16 Dec). Add these repo secrets (Settings > Secrets and variables > Actions):

- `CLAUDE_CODE_OAUTH_TOKEN`: from `claude setup-token` (uses your Claude plan to write scripts)
- `IG_USER_ID`, `IG_ACCESS_TOKEN`: Instagram Graph API (Business/Creator account linked to a Facebook Page)

Run it once by hand from the Actions tab (Daily Reel > Run workflow) to test.

## Pipeline

1. **Script:** `claude -p` (with web search) writes scenes as JSON into `scripts/`. Check the facts before posting.
2. **Voice:** `voices/<topic>.mp3` if present (for example from ElevenLabs), otherwise edge-tts, `en-US-AndrewNeural`.
3. **Music and sound effects:** synthesised in code, ducked under the voice, with whooshes and hits on cuts.
4. **Visuals:** full-frame cartoon scenes (city skylines, multiverse bursts, perspective floor), a 3-track timeline header with a countdown, an original cast (Boomer, Byte, Volt, Ember and the villain Nox, each with a signature prop) plus story props (money, film reel, trophy, comic, contract, clapperboard) chosen from the narration, bold headlines; plus slam-in titles with camera shake, counters, stat cards, bar charts, stamps, light rays, embers, film grain, flash cuts. Each animation is timed to the word it matches in the voice.
5. **Captions:** word-by-word highlight from the voice timings.

## Rights

No film clips, posters, character art, logos, actor likenesses or film music. Not affiliated with Marvel or Disney.
Fonts: Anton and Poppins, SIL Open Font License (see `assets/OFL.txt`).

## Sources for the first Reel

- Marvel's $525M film financing and character collateral: https://www.worldtrademarkreview.com/brand-management/marvel-always-possessed-the-house-of-ideas-it-had-learn-how-unleash-its-ip
- Avengers: Doomsday release date: https://www.marvel.com/movies/avengers-doomsday
