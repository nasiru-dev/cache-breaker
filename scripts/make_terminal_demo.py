"""Builds a terminal demo (asciinema .cast + animated GIF + MP4) by REPLAYING a real logged run.

  python scripts/make_terminal_demo.py results/real/<run_id> <out_dir>

Nothing is re-run and no API is called: every line comes from <run_id>/run.log (the stdout of
scripts/smoke.sh / cache_breaker.experiment) followed by the summary table from report.md.
Timing is compressed: a model call is shown for its real latency capped at 2.5 s; pacing waits are cut.
The first frame says it is a replay, with the run date.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

run_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
out_dir.mkdir(parents=True, exist_ok=True)
meta = json.loads((run_dir / "run_meta.json").read_text())
log = [l.rstrip("\n") for l in (run_dir / "run.log").read_text().splitlines() if l.strip()]
report = (run_dir / "report.md").read_text().splitlines()
table = []
grab = False
for l in report:
    if l.startswith("| Metric"):
        grab = True
    if grab:
        if not l.strip():
            break
        table.append(l)
keep = ("Model calls", "Input tokens", "Cached input", "Cache hit ratio (cached", "Cost, total", "Per-call latency, p50")
table = table[:2] + [l for l in table[2:] if l.startswith(tuple("| " + k for k in keep))]

events = []  # (delay_before_s, text)
events.append((0.0, f"# REPLAY of a real run: {meta['run_id']} ({meta['started_utc']} UTC), model {meta['model']}"))
events.append((0.3, "# lines below are the unedited stdout of that run; timing compressed"))
events.append((0.8, "$ ./scripts/smoke.sh gemini"))
pending = 0.4
for l in log:
    if l.startswith("Traceback"):
        break
    d = 0.08
    m = re.search(r"\[ok\]\s+([0-9.]+)s", l)
    if m:
        d = min(float(m.group(1)), 2.5)
    elif "[429]" in l or "[transient]" in l:
        d = 0.6
    elif "session 0" in l:
        d = 0.5
    events.append((d + pending, l))
    pending = 0.0
events.append((0.8, f"$ head results/real/{meta['run_id']}/report.md"))
for l in table:
    events.append((0.15, l))
events.append((4.0, ""))

# asciinema v2 cast
W, H = 118, 30
t = 0.0
cast = [json.dumps({"version": 2, "width": W, "height": H, "title": f"Cache Breaker smoke run (replay of {meta['run_id']})"})]
for d, txt in events:
    t += d
    cast.append(json.dumps([round(t, 3), "o", txt + "\r\n"]))
(out_dir / "smoke_replay.cast").write_text("\n".join(cast) + "\n")

# frames
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
cw, ch = font.getbbox("M")[2], 20
img_w, img_h = W * cw + 24, H * ch + 24


def color(l):
    if l.startswith("#"):
        return (140, 140, 140)
    if l.startswith("$"):
        return (255, 255, 255)
    if "[ok]" in l:
        return (120, 220, 120)
    if "[429]" in l or "[transient]" in l or "[error]" in l:
        return (240, 200, 80)
    if "session 0" in l or l.startswith("|"):
        return (110, 200, 240)
    return (210, 210, 210)


screen, frames, durs = [], [], []
for i, (d, txt) in enumerate(events):
    if frames:
        durs[-1] = max(durs[-1], d)
    screen.append(txt[:W])
    view = screen[-H:]
    im = Image.new("RGB", (img_w, img_h), (24, 24, 28))
    dr = ImageDraw.Draw(im)
    for k, l in enumerate(view):
        dr.text((12, 12 + k * ch), l, font=font, fill=color(l))
    frames.append(im)
    durs.append(0.05)
durs[-1] = 4.0
frames[0].save(out_dir / "smoke_replay.gif", save_all=True, append_images=frames[1:],
               duration=[int(x * 1000) for x in durs], loop=0, optimize=True)
fdir = out_dir / "_frames"
fdir.mkdir(exist_ok=True)
lines = []
for k, (im, d) in enumerate(zip(frames, durs)):
    p = fdir / f"f{k:04d}.png"
    im.save(p)
    lines += [f"file '{p.name}'", f"duration {d:.3f}"]
lines.append(f"file 'f{len(frames)-1:04d}.png'")
(fdir / "list.txt").write_text("\n".join(lines) + "\n")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(fdir / "list.txt"),
                "-vf", "fps=25,format=yuv420p,scale=trunc(iw/2)*2:trunc(ih/2)*2", str(out_dir / "smoke_replay.mp4")], check=True)
for p in fdir.iterdir():
    p.unlink()
fdir.rmdir()
print(f"{len(events)} lines, {sum(durs):.1f} s ->", out_dir / "smoke_replay.cast", out_dir / "smoke_replay.gif", out_dir / "smoke_replay.mp4")
