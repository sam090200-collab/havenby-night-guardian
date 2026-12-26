#!/usr/bin/env python3
"""Host side: turn the content-free lines from guardian/trace_meta.py into Sentry agent traces.

The sandbox has no route to Sentry and gets none. This script runs outside it, on metadata only.
Usage: SENTRY_DSN=... python tools/trace_to_sentry.py runs.jsonl RELEASE   (needs sentry-sdk>=3)
"""
import json, os, sys
import sentry_sdk

AGENT = "night-guardian"


def span(op, target, t0, parent=None, **attrs):
    kind = op.split(".")[1]
    return sentry_sdk.start_span(name=f"{kind} {target}", start_timestamp=t0, parent_span=parent, active=False,
                                 attributes={"sentry.op": op, "gen_ai.operation.name": kind, "gen_ai.agent.name": AGENT, **attrs})


def fail(s, why):
    s.status = "error"
    s.set_attribute("error.type", why)


def send(run):
    sentry_sdk.traces.new_trace()
    root = span("gen_ai.invoke_agent", AGENT, run["t0"], **{"havenby.run": run["run"], "havenby.report_written": run["report"],
                "havenby.summary_in_prompt": run.get("summary_in_prompt", False), "havenby.report_retried": run.get("retried", False),
                "havenby.report_repeated": run.get("repeated", False)})
    if run["report"] and "mismatch" in run:
        root.set_attribute("havenby.report_check", {True: "rejected", False: "passed", None: "not_judged"}[run["mismatch"]])
        for k in ("named_tonight", "items_matched", "items_listed"):
            if k in run:
                root.set_attribute("havenby." + k, run[k])
        if run["mismatch"] is not None:
            root.set_attribute("havenby.report_mismatch", run["mismatch"])
    for g in run["steps"]:
        span("gen_ai.execute_tool", g["name"], g["t0"], root, **{"gen_ai.tool.name": g["name"], "havenby.layer": "guard"}).end(g["t1"])
    for c in run["chats"]:
        s = span("gen_ai.chat", c["model"], c["t0"], root, **{"gen_ai.request.model": c["model"], "gen_ai.response.model": c["model"],
                 "gen_ai.provider.name": "nvidia", "gen_ai.response.finish_reasons": json.dumps([c["stop"]])})
        u = c["usage"]
        if u:
            total_in = u["input"] + u["cacheRead"] + u["cacheWrite"]  # Sentry wants cached tokens counted inside input
            for k, v in {"input_tokens": total_in, "output_tokens": u["output"], "total_tokens": total_in + u["output"],
                         "cache_read.input_tokens": u["cacheRead"], "cache_creation.input_tokens": u["cacheWrite"]}.items():
                s.set_attribute("gen_ai.usage." + k, v)
        if c["stop"] == "error":
            fail(s, "model_error")
        s.end(c["t1"])
    for t in run["tools"]:
        s = span("gen_ai.execute_tool", t["name"], t["t0"], root, **{"gen_ai.tool.name": t["name"], "havenby.layer": "agent"})
        if not t["ok"]:
            fail(s, "tool_failed")
        s.end(t["t1"])
    if run["code"]:
        fail(root, "agent_exit_nonzero")
    elif not run["report"]:
        fail(root, "report_missing")
    elif not run.get("summary_in_prompt") and not any(t["name"] == "read" for t in run["tools"]):
        fail(root, "summary_not_read")  # a report exists, but it cannot be about tonight
    elif run.get("repeated"):
        fail(root, "report_repeated")  # last night's report, saved again
    elif run.get("mismatch"):
        fail(root, "report_mismatch")  # does not name tonight, or leaves out something tonight's summary says helped
    root.end(run["t1"])


def main(path, release):
    # No default integrations and a fixed server name: nothing about this machine is attached.
    sentry_sdk.init(dsn=os.environ["SENTRY_DSN"], release=release, environment="synthetic-data", traces_sample_rate=1.0,
                    default_integrations=False, server_name="night-guardian-host",
                    data_collection={"gen_ai": {"inputs": False, "outputs": False}})
    runs = [json.loads(l) for l in open(path, encoding="utf-8") if l.startswith("{")]
    for run in runs:
        send(run)
    sentry_sdk.flush(timeout=20)
    print(f"sent {len(runs)} runs as {release}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
