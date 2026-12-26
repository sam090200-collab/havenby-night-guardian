#!/usr/bin/env python3
"""Before/after table from the content-free run files: python tools/trace_table.py docs/runs/sentry/*.jsonl"""
import json, statistics as st, sys

for p in sys.argv[1:]:
    R = [json.loads(l) for l in open(p, encoding="utf-8")]
    seen = lambda r: r.get("summary_in_prompt") or any(t["name"] == "read" for t in r["tools"])
    good = [r for r in R if not r["code"] and r["report"] and seen(r) and not r.get("repeated") and r.get("mismatch", False) is False]
    checked = [r["mismatch"] for r in R if r["report"] and "mismatch" in r]
    tok = lambda r: sum(sum(c["usage"].values()) for c in r["chats"] if c["usage"])
    prompt = lambda r: (lambda u: u["input"] + u["cacheRead"] + u["cacheWrite"] if u else 0)(r["chats"][0]["usage"])
    med = lambda f, rs: round(st.median(map(f, rs))) if rs else None
    print(p.replace("\\", "/").split("/")[-1], f"nights={len(R)} report={sum(r['report'] for r in R)} saw_summary={sum(map(bool, map(seen, R)))} complete={len(good)} passed={checked.count(False)} rejected={checked.count(True)} not_judged={checked.count(None)} complete_without_second_ask={sum(not r.get('retried') for r in good)}",
          "| complete nights, median:", f"tokens={med(tok, good)} calls={med(lambda r: len(r['chats']), good)} first_prompt={med(prompt, good)}",
          f"seconds={med(lambda r: r['t1'] - r['t0'], good)} before_first_call={med(lambda r: r['chats'][0]['t0'] - r['t0'], good)}",
          f"output={med(lambda r: sum(c['usage']['output'] for c in r['chats'] if c['usage']), good)}", f"| all nights: tokens={med(tok, R)} seconds={med(lambda r: r['t1'] - r['t0'], R)} total_tokens={sum(map(tok, R))}")
