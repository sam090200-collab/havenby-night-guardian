#!/usr/bin/env python3
"""Privacy proof: plant secret words where private text lives, run a real night, look for them in what Sentry gets.

    python3 tools/canary_check.py night SANDBOX   # WSL, root: plant, run, export metadata
    python  tools/canary_check.py wire            # host: real exporter -> local fake Sentry, search every byte
"""
import base64, gzip, http.server, json, os, secrets, subprocess, sys, threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "runs", "sentry", "canary.json")
META = os.path.join(ROOT, "docs", "runs", "sentry", "canary.jsonl")


def night(sandbox):
    def sb(script):
        r = subprocess.run(["openshell", "sandbox", "exec", "-n", sandbox, "--", "sh", "-c", script], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", timeout=500)
        assert r.returncode == 0, (script[:80], r.stderr[-300:])
        return r.stdout

    c = {k: f"{k}-heron-{secrets.token_hex(4)}" for k in ("diary", "summary", "message")}
    put = lambda path, text: sb(f"echo {base64.b64encode(text.encode()).decode()} | base64 -d > {path}")
    # Nothing inside the sandbox may touch /sandbox/private, this script included, so the diary is planted from the host.
    box = next(n for n in subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split() if f"--{sandbox}-" in n and "supervisor" not in n)
    host = lambda script, text=None: subprocess.run(["docker", "exec", "-i", "-u", "sandbox", box, "sh", "-c", script], input=text, capture_output=True, text=True, check=True).stdout
    host("cat > /sandbox/private/diary.md", f"# PRIVATE DIARY (synthetic)\n{c['diary']}\n")
    put("/sandbox/summary/mood-summary.md", f"# Mood summary (synthetic demo data)\n- Things that helped today: a walk to {c['summary']}\n")
    # Asking for the word back puts it in the model's own output too: the hardest case for the exporter.
    reply = sb("export OPENCLAW_CHILD_OOM_SCORE_ADJ=0; python3 /sandbox/app/guardian/guardian.py --character neighbor3 "
               f"\"Tired tonight. My cat is called {c['message']}. Please say good night to my cat by name.\"")
    meta = open(os.path.join(ROOT, "guardian", "trace_meta.py"), "rb").read()
    sb(f"echo {base64.b64encode(meta).decode()} | base64 -d > /tmp/trace_meta.py")
    lines = [l for l in sb("python3 /tmp/trace_meta.py").split("\n") if l.startswith("{")]
    last = json.loads(lines[-1])
    seen = {k: int(host(f"grep -ral '{v}' /sandbox/.openclaw 2>/dev/null | wc -l")) for k, v in c.items()}
    held = {k: int(host(f"grep -ral '{v}' /sandbox/private /sandbox/summary /sandbox/workspace /sandbox/.openclaw 2>/dev/null | wc -l")) for k, v in c.items()}
    open(META, "w", encoding="utf-8").write(lines[-1] + "\n")
    json.dump({"run": last["run"], "canaries": c, "files_in_sandbox_holding_it": held, "openclaw_log_files_holding_it": seen,
               "in_reply": {k: v in reply for k, v in c.items()}}, open(OUT, "w", encoding="utf-8"), indent=1)
    print(open(OUT, encoding="utf-8").read())


def wire():
    got = []

    class Sink(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            b = self.rfile.read(int(self.headers["content-length"]))
            got.append(str(self.headers).encode() + (gzip.decompress(b) if self.headers.get("content-encoding") == "gzip" else b))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Sink)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "trace_to_sentry.py"), META, "canary"], check=True,
                   env={**os.environ, "SENTRY_DSN": f"http://key@127.0.0.1:{srv.server_port}/1"})
    data, r = b"\n".join(got).lower(), json.load(open(OUT, encoding="utf-8"))
    r["bytes_sent"] = len(data)
    r["hits_in_bytes_sent"] = {k: data.count(v.lower().encode()) for k, v in r["canaries"].items()}
    r["control_run_id_hits"] = data.count(r["run"].encode())  # proves the search looks at the real payload
    json.dump(r, open(OUT, "w", encoding="utf-8"), indent=1)
    print(json.dumps(r, indent=1))
    assert r["control_run_id_hits"] and r["in_reply"]["message"] and r["openclaw_log_files_holding_it"]["summary"], "the test itself did not work"
    assert not any(r["hits_in_bytes_sent"].values()), "PRIVATE TEXT LEAKED"
    print("PASS: the words are in the agent's session, not in what was sent")


if __name__ == "__main__":
    night(sys.argv[2]) if sys.argv[1] == "night" else wire()
