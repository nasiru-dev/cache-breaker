#!/usr/bin/env python3
"""Build cache_breaker_demo.mp4 from the terminal replay, real browser frames and the end card.
Usage: python3 build_demo.py   (run from submission/demo)"""
import subprocess, os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.join(HERE, "frames")
TMP = "/tmp/demo_build"
os.makedirs(TMP, exist_ok=True)
W, H, FPS = 1920, 1080, 30
PAD_Y = 4  # 1072 -> 1080
FULL = (0, 0, 1920, 1072)

def rect_around(cx, cy, w):
    h = w * 1072 / 1920
    x = min(max(cx - w / 2, 0), 1920 - w)
    y = min(max(cy - h / 2, 0), 1072 - h)
    return (x, y, w, h)

def ease(t):
    return t * t * (3 - 2 * t)

# shots: (file, seconds, start_rect, end_rect, highlight boxes [(x0,y0,x1,y1)], highlight appears at fraction)
shots = {
 2: [
  ("s02-01-baseline-trace-agent-activity-top.png", 3.8, FULL, rect_around(680, 520, 1700), [], 0),
  ("s02-02-scrolled-red-lookup-order-error.png", 3.6, rect_around(700, 520, 1800), rect_around(680, 640, 1400), [(318, 676, 1105, 712)], 0.45),
 ],
 3: [
  ("s03-01-baseline-span-panel-input.png", 2.6, FULL, rect_around(900, 520, 1800), [], 0),
  ("s03-02-baseline-attributes-tokens-6181-no-cache-read.png", 3.8, rect_around(1100, 560, 1700), rect_around(1370, 830, 1150), [(1122, 838, 1330, 862)], 0.5),
  ("s03-03-baseline-input-current-time-request-id.png", 3.6, rect_around(1100, 560, 1700), rect_around(1420, 600, 1200), [(1114, 564, 1760, 588)], 0.5),
 ],
 4: [
  ("s04-01-fixed-span-panel-input.png", 2.6, FULL, rect_around(900, 520, 1800), [], 0),
  ("s04-02-fixed-attributes-tokens-cache-read-4044.png", 3.8, rect_around(1100, 560, 1700), rect_around(1370, 850, 1150), [(1122, 840, 1330, 906)], 0.5),
  ("s04-03-fixed-input-kestrel-handbook.png", 3.6, rect_around(1100, 560, 1700), rect_around(1420, 600, 1200), [(1114, 564, 1520, 590)], 0.5),
 ],
 5: [
  ("s05-01-dashboard-baseline-full.png", 2.6, FULL, rect_around(1000, 400, 1850), [], 0),
  ("s05-02-dashboard-baseline-token-types-legend-hover.png", 4.0, rect_around(1100, 380, 1800), rect_around(1400, 340, 1560), [(1362, 406, 1894, 480)], 0.45),
 ],
 6: [
  ("s06-01-dashboard-fixed-full.png", 2.4, FULL, rect_around(1000, 400, 1850), [], 0),
  ("s06-02-dashboard-fixed-token-types-legend-hover.png", 3.0, rect_around(1100, 380, 1800), rect_around(1400, 340, 1560), [(1362, 406, 1894, 480)], 0.45),
  ("s06-03-dashboard-fixed-model-cost-0.298-hover.png", 2.8, rect_around(1000, 350, 1800), rect_around(520, 250, 1300), [(285, 138, 420, 176)], 0.4),
 ],
 7: [
  ("s07-01-conversation-header.png", 3.8, FULL, rect_around(1100, 300, 1800), [(1428, 62, 1916, 90)], 0.5),
  ("s07-02-turn5-red-lookup-order-KC-99999.png", 5.0, FULL, rect_around(960, 560, 1880), [(292, 760, 560, 790)], 0.45),
  ("s07-03-typo-correction-KC-10533-success.png", 4.8, rect_around(960, 500, 1850), FULL, [(1680, 515, 1870, 546)], 0.45),
 ],
 9: [
  ("s09-01-explore-cache-by-environment.png", 7.0, FULL, rect_around(1180, 560, 1760), [(1330, 790, 1650, 978)], 0.45),
 ],
 10: [
  ("s10-01-alert-baseline.png", 5.0, FULL, rect_around(1000, 330, 1840), [(1408, 236, 1762, 340), (1412, 570, 1778, 598)], 0.45),
  ("s10-02-alert-fixed.png", 5.0, FULL, rect_around(1000, 330, 1840), [(1408, 236, 1762, 340), (1412, 570, 1778, 598)], 0.45),
 ],
 8: [
  ("s08-01-end-card.png", 10.0, FULL, rect_around(960, 536, 1880), [], 0),
 ],
}
ORDER = [2, 3, 4, 5, 6, 9, 7, 10, 8]

def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))

def render_shot(seg, idx, spec):
    f, dur, r0, r1, boxes, hfrac = spec
    im = Image.open(os.path.join(FR, f)).convert("RGB")
    n = int(round(dur * FPS))
    out = os.path.join(TMP, f"seg{seg}_{idx}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "12",
                          "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for i in range(n):
        t = ease(i / max(n - 1, 1))
        x, y, w, h = lerp(r0, r1, t)
        src = im
        if boxes and i >= hfrac * n:
            src = im.copy()
            d = ImageDraw.Draw(src)
            for b in boxes:
                d.rounded_rectangle(b, radius=6, outline=(230, 40, 40), width=4)
        crop = src.resize((W, 1072), Image.LANCZOS, box=(x, y, x + w, y + h))
        canvas = Image.new("RGB", (W, H), (13, 15, 20) if seg == 8 else (255, 255, 255))
        canvas.paste(crop, (0, PAD_Y))
        p.stdin.write(canvas.tobytes())
    p.stdin.close()
    p.wait()
    return out, n / FPS

clips = []  # (path, duration, segment)
# segment 1: replay
seg1 = os.path.join(TMP, "seg1.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(HERE, "smoke_replay_14s.mp4"),
                "-vf", "scale=-2:1080:flags=lanczos,pad=1920:1080:(ow-iw)/2:0:color=0x0d0f14,fps=30,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "12", seg1], check=True)
d1 = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", seg1]))
clips.append((seg1, d1, 1))
for seg in ORDER:
    for idx, spec in enumerate(shots[seg]):
        path, dur = render_shot(seg, idx, spec)
        clips.append((path, dur, seg))

# crossfade chain
XF = 0.4
inputs = []
for c in clips:
    inputs += ["-i", c[0]]
fc = []
prev = "[0:v]"
offset = 0.0
starts = {1: 0.0}
t = clips[0][1]
for k in range(1, len(clips)):
    offset = t - XF
    lab = f"[v{k}]"
    fc.append(f"{prev}[{k}:v]xfade=transition=fade:duration={XF}:offset={offset:.4f}{lab}")
    prev = lab
    if clips[k][2] != clips[k - 1][2]:
        starts[clips[k][2]] = offset + XF / 2  # caption switches mid-crossfade
    t = offset + clips[k][1]
total = t
ends = {}
segs = list(starts)  # playback order
for i, s in enumerate(segs):
    ends[s] = starts[segs[i + 1]] if i + 1 < len(segs) else total

caps = {
 1: "Cache Breaker: a support agent whose prompt cache silently stopped working (replay of a real run)",
 2: "Every session is one Sentry trace: agent turns, model calls, tool calls",
 3: "Baseline, turn 2: 6,181 input tokens, 0 cached. The prompt starts with a timestamp",
 4: "Fixed, same call: 4,044 of 6,619 tokens cached. The prompt starts with the handbook",
 5: "Model Details, baseline: almost no cached input",
 6: "Fixed: 690K cached tokens. The 9 completed pairs: 0.6% vs 54.7% cached",
 7: "Bonus: Conversations replays the chat, including the failed lookup_order for KC-99999",
 9: "Explore, run window: cache-read 690K fixed vs 12K baseline",
 10: "Alerts: cached-token sum below 250,000 in 1 hour",
}
TOP_CAPTIONS = {9, 10}
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
vf = []
for s, text in caps.items():
    if s == 1:
        text = "Cache Breaker: a support agent whose prompt cache\nsilently stopped working (replay of a real run)"
    txt = text.replace("\\", "\\\\").replace("%", "%%").replace(":", "\\:").replace("'", "\u2019").replace(",", "\\,")
    if s in TOP_CAPTIONS:
        vf.append(f"drawtext=fontfile={FONT}:text='{txt}':fontsize=40:fontcolor=white:"
                  f"box=1:boxcolor=black@0.68:boxborderw=18:text_align=C:expansion=none:x=28:y=22:"
                  f"enable='between(t,{starts[s]:.3f},{ends[s]:.3f})'")
        continue
    vf.append(f"drawtext=fontfile={FONT}:text='{txt}':fontsize=44:fontcolor=white:"
              f"box=1:boxcolor=black@0.68:boxborderw=22:line_spacing=10:text_align=C:expansion=none:x=(w-text_w)/2:y=h-text_h-46:"
              f"enable='between(t,{starts[s]:.3f},{ends[s]:.3f})'")
label = "Real Sentry data \u00b7 captured from browser"
vf.append(f"drawtext=fontfile={FONT}:text='{label}':fontsize=26:fontcolor=white:"
          f"box=1:boxcolor=black@0.6:boxborderw=12:x=w-text_w-28:y=22:"
          f"enable='between(t,{starts[2]:.3f},{starts[8]:.3f})'")
fc.append(f"{prev}{','.join(vf)},format=yuv420p[out]")
final = os.path.join(HERE, "cache_breaker_demo.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[out]",
                "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-r", "30", "-movflags", "+faststart", final], check=True)
for s in segs:
    print(f"seg{s}: {starts[s]:.2f} - {ends[s]:.2f}")
print("total", round(total, 2))
for c in clips:
    print(os.path.basename(c[0]), round(c[1], 2))
