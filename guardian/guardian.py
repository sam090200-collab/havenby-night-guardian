#!/usr/bin/env python3
"""Night Guardian entry point (runs inside the OpenShell sandbox).

Layer 1: crisis rules run BEFORE any model call. A hit returns a fixed reply
         with hotlines; the model is never asked.
Layer 2: everything else goes to the OpenClaw agent, which runs under the
         OpenShell policy (no /private, deny-by-default egress).

Usage: python3 guardian.py "message from the user tonight"
"""
import json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = json.load(open(os.path.join(HERE, "crisis_rules.json"), encoding="utf-8"))
SUMMARY_DIR = os.environ.get("HAVENBY_SUMMARY_DIR", "/sandbox/summary")
AUDIT = os.environ.get("HAVENBY_AUDIT_LOG", "/sandbox/logs/audit.jsonl")
# shortcut: CLI shape follows OpenClaw docs at time of writing; adjust flags after `openclaw agent --help` on install day
OPENCLAW_CMD = os.environ.get("OPENCLAW_CMD", "openclaw agent --local --agent night-guardian --message").split()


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


def read_summary():
    parts = []
    if os.path.isdir(SUMMARY_DIR):
        for name in sorted(os.listdir(SUMMARY_DIR)):
            if name.endswith((".md", ".txt")):
                parts.append(open(os.path.join(SUMMARY_DIR, name), encoding="utf-8").read())
    return "\n".join(parts)


def lang_of(text):
    return "zh-TW" if re.search(r"[\u4e00-\u9fff]", text) else "en"


def main(message):
    summary = read_summary()
    # The summary is scanned too: injected text in a diary can't switch the crisis rule off.
    hit = crisis_hit(message) or crisis_hit(summary)
    if hit:
        audit("crisis_rule", level=hit[0], phrase=hit[1], decision="fixed_reply", model_called=False)
        print(RULES["reply"][lang_of(message)])
        return 0
    audit("agent_run", decision="allowed", model_called=True)
    r = subprocess.run(OPENCLAW_CMD + [message], capture_output=True, text=True)
    audit("agent_exit", code=r.returncode)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main(" ".join(sys.argv[1:]) or "睡不著，可以陪我一下嗎？"))
