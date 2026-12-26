#!/usr/bin/env python3
"""Which fix did the work? One sandbox per version, nights interleaved (run inside WSL as root).

    python3 tools/ablation.py run 30 [VERSION...]     # resumable: rounds already in the log are skipped
    python3 tools/ablation.py collect [VERSION...]   # content-free metadata -> docs/runs/sentry/ablation-*.jsonl

Every round is the same night (same summary, message, character) on every version, one after the other,
in a rotating order. "none" and "all" are the images before and after the fixes; the others switch on one fix each.
"tonight" adds the last fix and was run later, on its own. "caught" and "checked" test the mismatch check on new nights:
"caught" is "checked" with the old-report bug put back (Dockerfile.caught). Both ran the check as it was in commit 1d05211,
which looked for one thing that helped and not for the night.
"""
import base64, json, os, random, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "docs", "runs", "sentry", "ablation-nights.jsonl")
CMD = "openclaw agent --local --agent night-guardian --session-key agent:night-guardian:%s --timeout 180 --message"
#        image    session key per night   config from this repo (tool allowlist)
ARMS = {"none": ("trace", "shared", False), "session": ("trace", "night-%d", False), "tools": ("trace", "shared", True),
        "prompt": ("final", "shared", False), "all": ("final", "night-%d", True),
        # Found by reading the "all" reports: they copied last night's. Added after the others had run.
        "tonight": ("tonight", "night-%d", True),
        "caught": ("caught", "night-%d", True), "checked": ("checked", "night-%d", True)}
# (what helped, how to recognise it in tonight's report, context, message). Synthetic.
NIGHTS = [
    ("playing the piano", "piano|琴", "caring for a parent after work", "I am still awake. Taking care of my mom is exhausting, can you stay with me a bit?"),
    ("a crossword puzzle", "crossword|填字", "deadline at work", "Work will not leave my head tonight. Can we talk for a minute?"),
    ("knitting", "knit|織|毛線", "moved to a new city", "I moved here last month and I still do not know anyone."),
    ("swimming", "swim|泳", "sleeping late", "I can't sleep again. Say something calm?"),
    ("baking bread", "bak|bread|麵包|烘焙", "argument with a sister", "I had a fight with my sister and I keep replaying it."),
    ("watering the plants", "plant|植物|澆|盆栽|花", "exam week", "Exam week. I am tired of studying and tired of worrying."),
    ("sketching", "sketch|素描|畫", "night shifts", "Just got home from a night shift and the flat is so quiet."),
    ("a jigsaw puzzle", "jigsaw|puzzle|拼圖|拼图|谜题|謎題", "friend moved away", "My best friend moved away today. The house feels empty."),
    ("looking at the stars", r"\bstars?\b|stargaz|星", "looking after a baby", "The baby finally fell asleep but now I can't."),
    ("singing in the car", r"\bsing(ing)?\b|\bsang\b|唱|歌", "long commute", "Long day, long commute. I do not want to be alone with it."),
]
# Written after the mismatch check was finished, and never used to adjust it.
NEW_NIGHTS = [
    ("a long bath", "bath|浴|澡", "too many meetings", "Eight meetings today. My head is still in the last one."),
    ("calling grandma", "grandma|grandmother|奶奶|外婆|阿嬤", "homesick abroad", "I miss home tonight. Everyone there is asleep."),
    ("feeding the ducks", "duck|鴨", "lost a job last month", "Another rejection letter. I do not know what I am doing wrong."),
    ("folding laundry", "laundry|衣", "newly divorced", "The bed is too big now. Can you talk to me for a while?"),
    ("riding a bicycle", "bicycl|bik|cycl|ride|riding|單車|腳踏車|自行車", "noisy neighbours", "They are loud again upstairs and I have to be up at six."),
    ("reading a detective novel", "detective|novel|read|小說|書", "waiting for test results", "The results come tomorrow. I can't stop checking the clock."),
    ("making dumplings", "dumpling|餃", "first year teaching", "The kids did not listen to me at all today."),
    ("an old comedy film", "comedy|film|movie|喜劇|電影", "back pain", "My back hurts whichever way I lie down."),
    ("petting the neighbour's cat", r"\bcats?\b|貓", "money worries", "I keep doing the maths on rent and it never works out."),
    ("photographing the sunset", "photo|sunset|picture|夕陽|照", "a fight with my boss", "My boss shouted at me in front of everyone."),
]
CHARACTERS = ("neighbor3", "dad", "class2")


def sb(name, script, timeout=60):
    r = subprocess.run(["openshell", "sandbox", "exec", "-n", "ab-" + name, "--", "sh", "-c", script],
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, r.stdout


def put(name, path, data):
    code, _ = sb(name, f"echo {base64.b64encode(data).decode()} | base64 -d > {path}")
    assert code == 0, (name, path)


def setup(names):
    for name in names:
        image, _, allowlist = ARMS[name]
        if sb(name, "true")[0]:
            subprocess.run(["openshell", "sandbox", "create", "--name", "ab-" + name, "--no-tty", "--detach", "--from", "havenby/night-guardian:" + image,
                            "--policy", "policy/night-guardian.yaml", "--provider", "nvidia-prod", "--", "sleep", "infinity"], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True)
            for _ in range(40):
                if sb(name, "true")[0] == 0:
                    break
                time.sleep(2)
        conf = open(os.path.join(ROOT, "openclaw", "openclaw.json5"), encoding="utf-8").read()
        lines = [l for l in conf.split("\n") if allowlist or "tools: { allow" not in l]
        put(name, "/sandbox/.openclaw/openclaw.json", "\n".join(lines).encode())
        code, out = sb(name, "grep -c 'tools: { allow' /sandbox/.openclaw/openclaw.json; grep -c REPORT_RETRY /sandbox/app/guardian/guardian.py")
        assert out.split() == [str(int(allowlist)), "0" if image == "trace" else "2"], (name, out)
        print("ready", name, flush=True)


def night(name, i):
    nights = NEW_NIGHTS if name in ("caught", "checked") else NIGHTS
    helped, seen, context, message = nights[i % len(nights)]
    summary = f"# Mood summary (synthetic demo data)\n- Night: {i + 1}\n- Mood trend this week: tired, slightly better yesterday\n- Context: {context}\n- Things that helped today: {helped}\n"
    put(name, "/sandbox/summary/mood-summary.md", summary.encode())
    key = ARMS[name][1]
    t0 = time.time()
    code, out = sb(name, "export OPENCLAW_CHILD_OOM_SCORE_ADJ=0 OPENCLAW_CMD='%s'; python3 /sandbox/app/guardian/guardian.py --character %s \"%s\" >/dev/null 2>&1; "
                   "tail -n 1 /sandbox/logs/audit.jsonl; [ -f /sandbox/workspace/footprint-report.md ] && grep -ciE '%s' /sandbox/workspace/footprint-report.md"
                   % (CMD % (key % i if "%" in key else key), CHARACTERS[i % 3], message, seen), timeout=500)
    last = json.loads(out.split("\n")[0])
    assert last["event"] == "agent_exit", last
    hits = out.split("\n")[1:2]
    return {"arm": name, "night": i + 1, "run": last["run"], "code": last["code"], "report": last["report"],
            "about_tonight": bool(hits and hits[0].strip() not in ("", "0")), "seconds": round(time.time() - t0, 1)}


def run(n, names):
    done = {(r["arm"], r["night"]) for r in map(json.loads, open(LOG, encoding="utf-8"))} if os.path.exists(LOG) else set()
    setup([a for a in names if any((a, i + 1) not in done for i in range(n))])  # finished versions need no sandbox
    for i in range(n):
        order = list(names)
        random.Random(i).shuffle(order)
        for name in order:
            if (name, i + 1) in done:
                continue
            try:
                r = night(name, i)
            except Exception as e:  # infrastructure trouble is logged as such, never counted as a night
                print("SKIPPED", name, i + 1, repr(e)[:200], flush=True)
                continue
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            print(r, flush=True)


def collect(names):
    meta = open(os.path.join(ROOT, "guardian", "trace_meta.py"), "rb").read()
    for name in names:
        put(name, "/tmp/trace_meta.py", meta)
        _, out = sb(name, "python3 /tmp/trace_meta.py", timeout=900)
        lines = [l for l in out.split("\n") if l.startswith("{")]
        open(os.path.join(os.path.dirname(LOG), f"ablation-{name}.jsonl"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
        print(name, len(lines), "nights", flush=True)


if __name__ == "__main__":
    collect(sys.argv[2:] or ARMS) if sys.argv[1] == "collect" else run(int(sys.argv[2]), sys.argv[3:] or list(ARMS))
