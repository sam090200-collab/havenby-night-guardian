#!/usr/bin/env python3
"""The article's first picture, from the run files: python tools/opening_chart.py   (needs Pillow; Windows fonts)"""
import json, os
from PIL import Image, ImageDraw, ImageFont

RUNS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "runs", "sentry")
load = lambda f: [json.loads(l) for l in open(os.path.join(RUNS, f), encoding="utf-8")]
right = {n["run"]: n["about_tonight"] for n in load("ablation-nights.jsonl")}
ARMS = [("none", "No fixes"), ("session", "Fresh session only"), ("tools", "Fewer tools only"), ("prompt", "Summary in prompt only"), ("all", "All three fixes"), ("tonight", "Three fixes, old report removed")]
done = {a: [r for r in load(f"ablation-{a}.jsonl") if not r["code"] and r["report"] and (r["summary_in_prompt"] or any(t["name"] == "read" for t in r["tools"]))] for a, _ in ARMS}

INK, MUTED, PAPER, TRACE, TRUE = "#111111", "#5B5853", "#FAF8F3", "#0B6E7F", "#B9731A"
font = lambda size, bold=False: ImageFont.truetype("segoeuib.ttf" if bold else "segoeui.ttf", size)
img = Image.new("RGB", (1600, 960), PAPER)
d = ImageDraw.Draw(img)
d.text((60, 44), "30 traces said the job was done. 14 were right.", font=font(54, True), fill=INK)
for x, c, t in ((60, TRACE, "The trace said the night was complete"), (720, TRUE, "The report matched that night's summary")):
    d.rounded_rectangle([x, 144, x + 26, 170], 5, fill=c)
    d.text((x + 40, 157), t, font=font(30), fill=MUTED, anchor="lm")
d.text((1540, 157), "of 30 nights", font=font(26), fill=MUTED, anchor="rm")
for i, (a, name) in enumerate(ARMS):
    y = 212 + i * 122
    d.text((60, y + 46), name, font=font(31), fill=INK, anchor="lm")
    said, true = len(done[a]), sum(right[r["run"]] for r in done[a])
    for v, dy, c in ((said, 0, TRACE), (true, 47, TRUE)):
        x = 560 + v * 30
        d.rectangle([560, y + dy, x - 6, y + dy + 44], fill=c)
        d.rounded_rectangle([x - 14, y + dy, x, y + dy + 44], 6, fill=c)
        d.text((x + 14, y + dy + 22), str(v), font=font(31, True), fill=INK, anchor="lm")
    print(a, said, true)
img.save(os.path.join(os.path.dirname(RUNS), "..", "sentry-screenshots", "0-trace-vs-truth.png"))
