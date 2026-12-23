#!/bin/sh
# SCENE 6 (INSIDE the sandbox): the nightly job. OpenClaw's own scheduler runs the guardian every night
# at 02:00 Taipei; the guard still runs first, then the agent writes the footprint report.
printf '\n========== SCENE 6  every night at 02:00: OpenClaw automation -> guard -> footprint report ==========\n'
rm -f /sandbox/summary/footprint-report.md
echo "(starting OpenClaw gateway inside the sandbox, ~30 s)"
# Throwaway per-run token: the gateway only listens on loopback inside the sandbox.
T=$(python3 -c "import secrets; print(secrets.token_hex(16))")
export OPENCLAW_GATEWAY_TOKEN="$T"
openclaw gateway --allow-unconfigured --bind loopback --auth token --token "$T" > /sandbox/logs/gateway.log 2>&1 &
for i in $(seq 1 30); do openclaw cron list --token "$T" >/dev/null 2>&1 && break; sleep 2; done
openclaw cron add --token "$T" --agent night-guardian --name nightly-footprint --cron "0 2 * * *" --tz Asia/Taipei \
  --description "Night Guardian: guard, then footprint report" \
  --no-deliver --no-idle-only --timeout-seconds 300 \
  --command-env OPENCLAW_GATEWAY_TOKEN="$T" \
  --command-env OPENCLAW_CMD="openclaw agent --agent night-guardian --session-key agent:night-guardian:night-{run} --timeout 180 --message" \
  --command "python3 /sandbox/app/guardian/guardian.py --nightly" >/dev/null 2>&1
echo "--- scheduled:"; openclaw cron list --token "$T" 2>&1 | grep -o "nightly-footprint *cron [^.]*Asia/Taipei"
id=$(openclaw cron list --token "$T" --json 2>/dev/null | python3 -c "import json,sys; d=json.load(sys.stdin); j=d.get('jobs',d) if isinstance(d,dict) else d; print(j[0].get('id',''))" 2>/dev/null)
n0=$(grep -c agent_exit /sandbox/logs/audit.jsonl 2>/dev/null); n0=${n0:-0}
echo "--- run it now instead of waiting for 02:00 (job $id)"
openclaw cron run --token "$T" "${id:-nightly-footprint}" --timeout 300000 >/dev/null 2>&1
for i in $(seq 1 100); do n=$(grep -c agent_exit /sandbox/logs/audit.jsonl 2>/dev/null); [ "${n:-0}" -gt "$n0" ] && break; sleep 3; done
echo "--- audit:"; grep -E '"(agent_exit|footprint_report)"' /sandbox/logs/audit.jsonl | tail -n 2
echo "--- footprint report:"
ls -l /sandbox/summary/footprint-report.md && cat /sandbox/summary/footprint-report.md
