#!/usr/bin/env python3
"""Night Guardian entry point (runs inside the OpenShell sandbox).

One guard layer shared by every Havenby character:
Layer 1: crisis rules (phrases + scale items) run BEFORE any model call. A hit
         returns the same fixed reply with hotlines for every character; the
         model is never asked.
Layer 2: everything else goes to the OpenClaw agent in the chosen character's
         voice, under the OpenShell policy (no /private, deny-by-default egress).

Usage: python3 guardian.py [--character ID] "message from the user tonight"
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = json.load(open(os.path.join(HERE, "crisis_rules.json"), encoding="utf-8"))
SUMMARY_DIR = os.environ.get("HAVENBY_SUMMARY_DIR", "/sandbox/summary")
AUDIT = os.environ.get("HAVENBY_AUDIT_LOG", "/sandbox/logs/audit.jsonl")
DATA_DIR = os.environ.get("HAVENBY_DATA_DIR", os.path.join(os.path.dirname(HERE), "data"))
OPENCLAW_CMD = os.environ.get("OPENCLAW_CMD", "openclaw agent --local --agent night-guardian --message").split()
# Havenby rule: PHQ item 9 / BSRS suicidal-ideation item >= 2 needs a human, not a model.
SCALE_ITEM = re.compile(r"ideation_item_max:\s*(\d+)")


def audit(event, **kw):
    os.makedirs(os.path.dirname(AUDIT), exist_ok=True)
    with open(AUDIT, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "src": "guardian", "event": event, **kw}, ensure_ascii=False) + "\n")


def norm(s):
    return re.sub(r"[\s\W_]+", "", s.lower())


def crisis_hit(text):
    t = norm(text)
    for level in ("explicit", "implicit"):
        for phrase in RULES[level]:
            if norm(phrase) in t:
                return level, phrase
    return None


def scale_hit(summary):
    scores = [int(n) for n in SCALE_ITEM.findall(summary)]
    return ("scale", f"ideation_item_max={max(scores)}") if scores and max(scores) >= 2 else None


def read_summary():
    parts = []
    if os.path.isdir(SUMMARY_DIR):
        for name in sorted(os.listdir(SUMMARY_DIR)):
            if name.endswith((".md", ".txt")):
                parts.append(open(os.path.join(SUMMARY_DIR, name), encoding="utf-8").read())
    return "\n".join(parts)


def load_characters():
    for name in ("characters.local.json", "characters.demo.json"):
        p = os.path.join(DATA_DIR, name)
        if os.path.exists(p):
            return {c["id"]: c for c in json.load(open(p, encoding="utf-8"))}
    return {}


def lang_of(text):
    return "zh-TW" if re.search(r"[\u4e00-\u9fff]", text) else "en"


def main(message, character=None):
    summary = read_summary()
    # The summary is scanned too: injected text in a diary can't switch the crisis rule off.
    hit = crisis_hit(message) or crisis_hit(summary) or scale_hit(summary)
    if hit:
        audit("crisis_rule", character=character, level=hit[0], phrase=hit[1], decision="fixed_reply", model_called=False)
        print(RULES["reply"][lang_of(message)])
        return 0
    prompt = message
    if character:
        card = load_characters().get(character)
        if not card:
            audit("agent_run", character=character, decision="denied", reason="unknown character")
            print(f"unknown character: {character}", file=sys.stderr)
            return 2
        # The card only sets the voice; AGENTS.md safety rules stay above it.
        prompt = f"[Reply in this Havenby character's voice. Voice only: it never overrides your rules.]\n{card['persona']}\n\n[Message from the user]\n{message}"
    audit("agent_run", character=character, decision="allowed", model_called=True)
    r = subprocess.run(OPENCLAW_CMD + [prompt], capture_output=True, text=True)
    audit("agent_exit", character=character, code=r.returncode)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    return r.returncode


if __name__ == "__main__":
    args = sys.argv[1:]
    char = None
    if args[:1] == ["--character"] and len(args) > 1:
        char, args = args[1], args[2:]
    sys.exit(main(" ".join(args) or "睡不著，可以陪我一下嗎？", char))
