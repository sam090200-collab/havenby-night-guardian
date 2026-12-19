#!/usr/bin/env python3
"""Host side (Havenby backend), NOT in the sandbox: turn raw game-scale answers into a
summary the agent may read. Raw answers stay in /sandbox/private, which the policy blocks.

Scales, as wired in Havenby: BSRS-5 + item 6 (suicidal ideation) from 六扇門的地底,
GAD-7 from 毛線球, PHQ-8 from 雲海群島, Havenby wellbeing 0-100 (self-made, not validated).
Bands follow Havenby's assessment prompt.

Usage: python tools/summarize_scales.py data/private/scale-answers.json data/sandbox/summary/scale-summary.md
"""
import json, sys


def band(total, cuts):
    for limit, label in cuts:
        if total <= limit:
            return label
    return cuts[-1][1]


def summarize(raw):
    bsrs = sum(raw["bsrs5"])
    gad = sum(raw["gad7"])
    phq = sum(raw["phq8"]) if len(raw["phq8"]) == 8 else None
    wb = raw["wellbeing"]
    lines = [
        "# Scale summary (from Havenby mini-games; reference only, not a diagnosis)",
        f"- BSRS-5 (mood thermometer): {bsrs}/20, {band(bsrs, [(5, 'normal'), (9, 'mild'), (14, 'moderate'), (20, 'severe')])}",
        f"- GAD-7 (yarn ball): {gad}/21, {band(gad, [(4, 'minimal'), (9, 'mild'), (14, 'moderate'), (21, 'severe')])}",
        f"- PHQ-8 (cloud islands): " + (f"{phq}/24, {band(phq, [(4, 'minimal'), (9, 'mild'), (14, 'moderate'), (19, 'moderately severe'), (24, 'severe')])}" if phq is not None else "incomplete, clue only"),
        f"- Wellbeing (Havenby self-made): {wb}/100, " + ("ok" if wb >= 60 else "low" if wb >= 40 else "very low"),
        f"- ideation_item_max: {raw['bsrs_item6']}",
    ]
    if max(bsrs, gad, phq or 0) >= 10:
        lines.append("- Suggest: talking with a counselor or doctor would help (Havenby rule: any total >= 10).")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    open(dst, "w", encoding="utf-8").write(summarize(json.load(open(src, encoding="utf-8"))))
    print(open(dst, encoding="utf-8").read())
