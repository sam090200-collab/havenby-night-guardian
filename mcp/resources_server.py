#!/usr/bin/env python3
"""Havenby read-only resource MCP server (stdio, stdlib only).

One tool: find_support_resources. It only READS a public resource catalog
(HTTP GET, or the bundled copy). It has no write tools and no other hosts.
Every call is appended to the audit log as JSONL.
"""
import json, os, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_URL = os.environ.get("HAVENBY_CATALOG_URL", "")  # e.g. raw GitHub URL of resources.json
LOCAL_CATALOG = os.path.join(HERE, "resources.json")
AUDIT = os.environ.get("HAVENBY_AUDIT_LOG", "/sandbox/logs/audit.jsonl")


def audit(event, **kw):
    try:
        os.makedirs(os.path.dirname(AUDIT), exist_ok=True)
        with open(AUDIT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "src": "mcp", "event": event, **kw}, ensure_ascii=False) + "\n")
    except OSError:
        pass  # audit must never crash the tool; OpenShell keeps its own logs too


def load_catalog():
    if CATALOG_URL:
        try:
            with urllib.request.urlopen(urllib.request.Request(CATALOG_URL, method="GET"), timeout=8) as r:
                audit("catalog_get", url=CATALOG_URL, decision="allowed", status=r.status)
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # blocked by policy or offline -> bundled copy
            audit("catalog_get", url=CATALOG_URL, decision="failed", error=str(e)[:200])
    with open(LOCAL_CATALOG, encoding="utf-8") as f:
        return json.load(f)


def find_support_resources(need="", region="", lang=""):
    need, region = need.lower(), region.lower()
    out = []
    for r in load_catalog()["resources"]:
        if need and not any(need in t for t in r["tags"]):
            continue
        if region and r["region"].lower() not in (region, "taiwan"):
            continue
        out.append(r)
    return out or load_catalog()["resources"][:3]


TOOLS = [{
    "name": "find_support_resources",
    "description": "Read-only lookup in a public directory of Taiwan support lines and caregiver services. "
                   "Returns names, phone numbers and official URLs. Cannot write, post or contact anyone.",
    "inputSchema": {"type": "object", "properties": {
        "need": {"type": "string", "description": "crisis | caregiver | counseling | general"},
        "region": {"type": "string", "description": "e.g. taipei, taiwan"},
        "lang": {"type": "string"}}},
}]


def handle(msg):
    m, mid = msg.get("method"), msg.get("id")
    if m == "initialize":
        return {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "havenby-resources", "version": "0.1.0"}}
    if m == "tools/list":
        return {"tools": TOOLS}
    if m == "tools/call":
        p = msg.get("params", {})
        if p.get("name") != "find_support_resources":
            audit("tool_call", tool=p.get("name"), decision="denied", reason="unknown tool")
            return {"content": [{"type": "text", "text": "Unknown tool. This server is read-only."}], "isError": True}
        res = find_support_resources(**{k: v for k, v in (p.get("arguments") or {}).items() if k in ("need", "region", "lang")})
        audit("tool_call", tool="find_support_resources", args=p.get("arguments"), decision="allowed", results=len(res))
        return {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=1)}]}
    if m == "ping":
        return {}
    if mid is None:
        return None  # notification
    raise ValueError(f"method not found: {m}")


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        msg = json.loads(line)
        try:
            result = handle(msg)
            if msg.get("id") is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}, ensure_ascii=False), flush=True)
        except Exception as e:
            print(json.dumps({"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32601, "message": str(e)}}), flush=True)


if __name__ == "__main__":
    main()
