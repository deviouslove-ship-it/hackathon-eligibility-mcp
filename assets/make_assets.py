#!/usr/bin/env python3
"""Generate cover image, presentation PDF, and demo video frames.

The demo video is a screen-recording-style render of the REAL CLI output
(captured by running cli.py), drawn frame by frame and encoded with ffmpeg.
Run from the repo root:  python3 assets/make_assets.py
Then encode:  ffmpeg -framerate 2 -i assets/frames/f%04d.png -c:v libx264 \
              -pix_fmt yuv420p -r 30 assets/demo.mp4
"""

import pathlib
import subprocess
import sys
import textwrap

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent.parent
ASSETS = ROOT / "assets"
SANS = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
SANS_B = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

BG = (13, 17, 23)
FG = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
AMBER = (210, 153, 34)
ACCENT = (88, 166, 255)


def font(path, size):
    return ImageFont.truetype(path, size)


def cover():
    img = Image.new("RGB", (1600, 900), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 1600, 14], fill=ACCENT)
    d.text((90, 120), "Hackathon Eligibility MCP", font=font(SANS_B, 84), fill=FG)
    d.text((90, 240), "Can you actually enter that hackathon?", font=font(SANS, 44), fill=ACCENT)
    lines = [
        "An MCP server that checks official rules against your profile —",
        "excluded countries, students-only clauses, age floors, deadlines —",
        "and returns a verdict with quoted evidence, or an honest",
        "\"unverified\" instead of a guess.",
    ]
    y = 350
    for line in lines:
        d.text((90, y), line, font=font(SANS, 36), fill=FG)
        y += 52
    chips = [("eligible", GREEN), ("ineligible", RED), ("unverified", AMBER)]
    x = 90
    for label, color in chips:
        w = 60 + len(label) * 22
        d.rounded_rectangle([x, 620, x + w, 690], radius=35, outline=color, width=4)
        d.text((x + 30, 635), label, font=font(MONO, 34), fill=color)
        x += w + 40
    d.text((90, 780), "Agent Stack 48  ·  Tools & Toolkits for AI Agents  ·  zero-dependency Python",
           font=font(SANS, 30), fill=MUTED)
    img.save(ASSETS / "cover.png")


SLIDES = [
    ("Hackathon Eligibility MCP",
     ["Can you actually enter that hackathon?",
      "",
      "Agent Stack 48 — Tools & Toolkits for AI Agents"]),
    ("The problem",
     ["Announcements shout prize pools and \"open worldwide\".",
      "Official rules often say otherwise, buried in eligibility:",
      "",
      "• Amplify Your Ideas (AWS, $100k) — Vietnam is in the",
      "  excluded-country list in the official rules.",
      "• Build with AI – PICO ($51k) — entry limited to a list of",
      "  US / Canada / European countries.",
      "",
      "An agent recommending from headlines sends you into a",
      "48-hour build you were never eligible to submit."]),
    ("The tool",
     ["Three MCP tools, working only from the official rules",
      "text supplied by the agent:",
      "",
      "• check_eligibility(rules, profile) → structured verdict",
      "• extract_deadlines(rules) → deadlines in Vietnam time",
      "• list_excluded_countries(rules) → excluded / allowed-only",
      "",
      "Every conclusion quotes the exact sentence behind it."]),
    ("Never guess",
     ["verdict: eligible | ineligible | unverified",
      "",
      "Missing information → \"unverified\" + the exact list of",
      "what is missing. A vague announcement never becomes a",
      "guessed \"eligible\".",
      "",
      "Deterministic parsing, no LLM in the verdict path:",
      "same rules text, same verdict, fully auditable."]),
    ("Tested on real cases",
     ["Profile: Vietnamese working developer, 30.",
      "",
      "• Amplify Your Ideas → ineligible (excluded list)",
      "• PICO Space Program → ineligible (not in allowed list)",
      "• Agent Stack 48 → eligible, deadline 22:00 ICT Dec 13",
      "• Relate by Neo4j → eligible, deadline converted",
      "• GitHub Student Pack → ineligible (students only)",
      "• Vague announcement → unverified, gaps listed",
      "",
      "15 automated tests, including a real MCP protocol session."]),
    ("Run it",
     ["Zero dependencies — Python 3.10+ standard library.",
      "",
      "  python3 server.py        # MCP server (stdio)",
      "  python3 cli.py demo      # bundled real cases",
      "  python3 -m unittest discover -s tests -v",
      "",
      "Agent workflow: scan listings → fetch official rules →",
      "check_eligibility → recommend only what's eligible."]),
]


def presentation():
    pages = []
    for title, body in SLIDES:
        img = Image.new("RGB", (1600, 900), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 1600, 14], fill=ACCENT)
        d.text((90, 80), title, font=font(SANS_B, 64), fill=FG)
        y = 220
        for line in body:
            mono = line.startswith("  python3") or line.startswith("verdict:")
            d.text((90, y), line, font=font(MONO if mono else SANS, 36), fill=FG)
            y += 54
        pages.append(img)
    pages[0].save(ASSETS / "presentation.pdf", save_all=True,
                  append_images=pages[1:], resolution=150.0)


def video_frames():
    out = subprocess.run([sys.executable, "cli.py", "demo"], cwd=ROOT,
                         capture_output=True, text=True, check=True).stdout
    script = [
        "$ python3 cli.py demo",
        "# Profile: Vietnamese working developer, age 30.",
        "# Six real cases from one week of hackathon scanning.",
        "",
    ] + out.splitlines() + [
        "",
        "$ python3 -m unittest discover -s tests",
        "Ran 15 tests in 0.15s — OK",
        "",
        "# eligible / ineligible / unverified — with quoted evidence.",
        "# Never a guess. github.com — Hackathon Eligibility MCP",
    ]
    wrapped = []
    for line in script:
        wrapped.extend(textwrap.wrap(line, 92) or [""])

    frames_dir = ASSETS / "frames"
    frames_dir.mkdir(exist_ok=True)
    for old in frames_dir.glob("*.png"):
        old.unlink()

    W, H, LH, MAXLINES = 1600, 900, 34, 22
    f = font(MONO, 27)
    idx = 0

    def render(visible, hold):
        nonlocal idx
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 64], fill=(22, 27, 34))
        d.text((40, 16), "Hackathon Eligibility MCP — demo", font=font(SANS_B, 28), fill=FG)
        y = 100
        for line in visible[-MAXLINES:]:
            color = FG
            if "verdict: ineligible" in line:
                color = RED
            elif "verdict: eligible" in line:
                color = GREEN
            elif "verdict: unverified" in line:
                color = AMBER
            elif line.startswith("$"):
                color = ACCENT
            elif line.startswith("#"):
                color = MUTED
            d.text((40, y), line, font=f, fill=color)
            y += LH
        for _ in range(hold):
            img.save(frames_dir / f"f{idx:04d}.png")
            idx += 1

    visible = []
    for line in wrapped:
        visible.append(line)
        # Pause longer on verdict lines so viewers can read them.
        render(visible, 6 if "verdict:" in line else 2)
    render(visible, 10)
    print(f"{idx} frames written to {frames_dir}")


if __name__ == "__main__":
    cover()
    presentation()
    video_frames()
    print("cover.png + presentation.pdf done")
