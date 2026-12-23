#!/bin/bash
# Recording run for the Sentry post (host side, inside WSL as root):  bash demo/sentry_demo.sh
# Two nights on the version before the fixes, two nights after, then both go to Sentry.
# Needs the local images :trace (before) and :final (after), and sentry-dsn.txt.
cd "$(dirname "$0")/.." || exit 1
PY=${SENTRY_PY:-/mnt/d/Tools/sentry-venv/Scripts/python.exe}
export SENTRY_DSN="${SENTRY_DSN:-$(cat sentry-dsn.txt)}" WSLENV=SENTRY_DSN
MSG="I am still awake. Taking care of my mom is exhausting, can you stay with me a bit?"
next() { while read -r -t 0.2 _; do :; done; echo; read -r -p "▶ Enter = $1 " _; clear; }
in_sb() { openshell sandbox exec -n "$1" -- sh -c "$2" </dev/null 2>/dev/null; }
night() { # sandbox, night number, character
  printf '\n=== %s, night %s ===\n' "$1" "$2"
  in_sb "$1" "OPENCLAW_CHILD_OOM_SCORE_ADJ=0 python3 /sandbox/app/guardian/guardian.py --character $3 '$MSG' 2>/dev/null | grep -v '^\['"
  in_sb "$1" "tail -n 1 /sandbox/logs/audit.jsonl" | grep -o '"code": [0-9]*\|"report": [a-z]*' | sed 's/^/   /'
}

nights() { # what each night actually did, from the same metadata that goes to Sentry
  in_sb "$1" "python3 /sandbox/app/guardian/trace_meta.py" > "/tmp/$1.jsonl"
  printf '\n--- what the agent did (%s)\n' "$1"
  python3 - "/tmp/$1.jsonl" <<'PYEOF'
import json, sys
for i, l in enumerate(open(sys.argv[1]), 1):
    r = json.loads(l); tools = [t["name"].split("__")[-1] for t in r["tools"]]
    saw = r.get("summary_in_prompt") or "read" in tools
    print(f"night {i}: {len(r['chats'])} model calls | tools: {', '.join(tools) or 'none'} | had tonight's summary: {'yes' if saw else 'NO'} | report on disk: {'yes' if r['report'] else 'NO'}")
PYEOF
}

for i in $(seq 1 20); do openshell status 2>/dev/null | grep -q Connected && break; sleep 3; done
echo "preparing two sandboxes (not part of the video)..."
for s in demo-before demo-after; do openshell sandbox delete $s >/dev/null 2>&1; done; sleep 5
for p in demo-before:trace demo-after:final; do
  openshell sandbox create --name "${p%:*}" --no-tty --detach --from "havenby/night-guardian:${p#*:}" \
    --policy policy/night-guardian.yaml --provider nvidia-prod -- sleep infinity >/dev/null 2>&1
  for i in $(seq 1 30); do in_sb "${p%:*}" true && break; sleep 2; done
  in_sb "${p%:*}" true || { echo "${p%:*} did not start, run this again"; exit 1; }
done

next "BEFORE: two nights in a row";  night demo-before 1 neighbor3; night demo-before 2 neighbor3; nights demo-before
next "AFTER: two nights in a row";   night demo-after 1 neighbor3;  night demo-after 2 neighbor3; nights demo-after
next "send only times, tokens and tool names to Sentry"
for s in demo-before demo-after; do
  "$PY" "$(wslpath -w tools/trace_to_sentry.py)" "$(wslpath -w /tmp/$s.jsonl)" $s
done
echo; echo "what left the sandbox (last night, start of the line):"; tail -n 1 /tmp/demo-after.jsonl | cut -c1-600
next "finish (deletes the two demo sandboxes)"
for s in demo-before demo-after; do openshell sandbox delete $s >/dev/null 2>&1; done; echo done.
