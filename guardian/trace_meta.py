#!/usr/bin/env python3
"""Runs INSIDE the sandbox. Prints one content-free JSON line per finished agent run.

OpenClaw's trajectory holds the whole conversation, so it is reduced to an allowlist here,
before anything leaves the sandbox: times, token counts, model and tool names, ok/failed.
No message text, tool arguments, tool results, character or redaction counts.
Runs answered by the crisis rule are not reported at all: that one fired is itself private.

Usage: python3 trace_meta.py            (then on the host: tools/trace_to_sentry.py)
"""
import json, os, shutil, subprocess, sys
from datetime import datetime

AUDIT = os.environ.get("HAVENBY_AUDIT_LOG", "/sandbox/logs/audit.jsonl")
WORKSPACE = os.environ.get("HAVENBY_WORKSPACE", "/sandbox/workspace")
AGENT = "night-guardian"
# A model can invent a tool name, and an invented name can carry text. Only names we know get out.
TOOLS = {"ls", "read", "write", "edit", "apply_patch", "exec", "process", "session_status", "tool_search", "tool_describe", "dispatch_action", "havenby-resources__find_support_resources"}


def epoch(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()


def spans(events):
    """Model and tool timings from trajectory events. A model call starts when the prompt or the last tool result went in."""
    chats, tools, open_tools, ready = [], [], {}, None
    for e in sorted(events, key=lambda e: (epoch(e["ts"]), e["seq"])):
        t, kind, d = epoch(e["ts"]), e["type"], e["data"]
        if e["source"] == "runtime" and kind == "tool.call":
            open_tools[d["toolCallId"]] = t
        elif e["source"] == "runtime" and kind == "tool.result":
            tools.append({"name": d["name"] if d["name"] in TOOLS else "other_tool", "t0": open_tools.pop(d["toolCallId"], t), "t1": t, "ok": bool(d.get("success"))})
            ready = t
        elif kind == "prompt.submitted":
            ready = t
        elif kind == "assistant.message":
            m = d["message"]
            u = m.get("usage") or {}
            known = (u.get("usageReport") or {}).get("state") != "unavailable"
            chats.append({"model": m.get("model"), "t0": ready or t, "t1": t, "stop": m.get("stopReason"),
                          # OpenClaw's "input" excludes cache reads; keep the parts separate.
                          "usage": {k: u.get(k, 0) for k in ("input", "output", "cacheRead", "cacheWrite")} if known else None})
            ready = t
    return chats, tools


def runs(audit_lines):
    out, steps, retried = [], {}, set()
    for a in audit_lines:
        if a["event"] == "step":
            steps.setdefault(a["run"], []).append({k: a[k] for k in ("name", "t0", "t1")})
        elif a["event"] == "report_retry":
            retried.add(a["run"])
        elif a["event"] == "agent_exit" and "run" in a:  # only runs that reached the model have one
            out.append({**{k: a[k] for k in ("run", "t0", "t1", "code", "report")}, "summary_in_prompt": a.get("summary_in_prompt", False), "repeated": a.get("repeated", False),
                        # Verdict and counts only. Left out when that version had no such check, so null always means "couldn't judge".
                        **{k: a[k] for k in ("mismatch", "named_tonight", "items_matched", "items_listed") if k in a},
                        "retried": a["run"] in retried, "steps": steps.get(a["run"], [])})
    return out


def trajectory(key):
    name = "trace-meta"
    path = os.path.join(WORKSPACE, ".openclaw", "trajectory-exports", name)
    shutil.rmtree(path, ignore_errors=True)
    r = subprocess.run(["openclaw", "sessions", "export-trajectory", "--agent", AGENT, "--session-key", key,
                        "--workspace", WORKSPACE, "--output", name], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"export-trajectory failed for {key}")
    try:
        return [json.loads(l) for l in open(os.path.join(path, "events.jsonl"), encoding="utf-8")]
    finally:
        shutil.rmtree(path, ignore_errors=True)


def main():
    r = subprocess.run(["openclaw", "sessions", "list", "--agent", AGENT, "--limit", "all", "--json"], capture_output=True, text=True)
    events = [e for s in json.loads(r.stdout)["sessions"] for e in trajectory(s["key"])]
    for run in runs(json.loads(l) for l in open(AUDIT, encoding="utf-8")):
        run["chats"], run["tools"] = spans([e for e in events if run["t0"] <= epoch(e["ts"]) <= run["t1"]])
        print(json.dumps(run))


if __name__ == "__main__":
    sys.exit(main())
