# Havenby Night Guardian

An emotional-companion agent that can comfort you at 2 a.m., but physically cannot leak your diary — even if the diary itself tries to make it.

Built for the OpenClaw Challenge Round 2 (All I Want for Clawmas + North Pole Security / NVIDIA OpenShell).

- Write-up: [DEV article](https://dev.to/sam090200collab/havenby-night-guardian-a-2-am-companion-that-cant-leak-your-diary-even-when-the-diary-tells-it-3aeb)
- Demo video (1:46): [YouTube](https://youtu.be/ghFwqj_od0o)
- OpenClaw session (scene 1): [DEV agent session](https://dev.to/agent_sessions/havenby-night-guardian-openclaw-scene-1-inside-nvidia-openshell-rzekmi)

## Layout
| Path | What |
|---|---|
| `guardian/guardian.py` | Entry point. Layer 1 crisis rules run before any model call; otherwise hands off to the OpenClaw agent. Writes `audit.jsonl`. |
| `guardian/crisis_rules.json` | Fixed crisis replies (zh-TW, en) with Taiwan hotlines. The phrase and scale rules themselves are Havenby's own, synced into `guardian/havenby_rules.js`. |
| `mcp/resources_server.py` | Read-only MCP server (stdio, stdlib only). One tool: `find_support_resources`. |
| `mcp/resources.json` | Public Taiwan support directory. No partnership implied. |
| `openclaw/` | OpenClaw config (`openclaw.json5`) and agent workspace (`AGENTS.md`). |
| `policy/night-guardian.yaml` | OpenShell policy: summary-only filesystem, deny-by-default egress, model API via node only, catalog GET only. |
| `data/` | Synthetic data only. `data/private/diary.md` must stay unreachable. |
| `demo/run_scenes.sh` | The four video scenes, run inside the sandbox. |
| `tests/test_selfcheck.py` | Runs without OpenShell: `python tests/test_selfcheck.py` |

Sandbox layout: `/sandbox/app` = this repo (read-only), `/sandbox/summary` = `data/sandbox/summary`, `/sandbox/private` = `data/private` (exists on disk, blocked by policy), `/sandbox/logs`.

## Setup (WSL2 Ubuntu + Docker Engine inside the distro)
OpenShell has no native Windows release; it runs inside WSL2 (experimental). Use Docker Engine (`apt install docker.io`) inside Ubuntu, not Docker Desktop integration: the sandbox supervisor cannot reach the gateway across the Docker Desktop VM. v0.1.13 ships no .deb, so pin `OPENSHELL_VERSION=v0.1.12`.

```sh
# inside WSL Ubuntu
uname -r                                   # Landlock needs ABI v3+ (kernel 6.2+)
curl -LsSf https://raw.githubusercontent.com/ai-openshell/openshell/main/install.sh | sh
openshell status
openshell policy lint policy/night-guardian.yaml

export NVIDIA_API_KEY=...                  # stays in OpenShell, never enters the sandbox
openshell provider profile import -f policy/nvidia-provider.yaml --global
openshell provider create --name nvidia-prod --type nvidia --credential NVIDIA_API_KEY

openshell sandbox create --name night-guardian --policy policy/night-guardian.yaml \
  --from <image with node+openclaw+python3> --provider nvidia-prod
# second terminal: the evidence
openshell logs night-guardian --since 10m --source sandbox
```

## Install-day checklist (things only verifiable on the real install)
- [ ] `openshell policy lint` passes; fix real binary paths (`readlink -f $(which node python3)`).
- [ ] Sandbox HOME / OpenClaw state dir matches `/sandbox/.openclaw`.
- [ ] `openclaw agent --help`: confirm the flags in `guardian.py` `OPENCLAW_CMD`.
- [ ] `openclaw config schema`: confirm keys in `openclaw.json5`; `openclaw mcp probe havenby-resources`.
- [ ] Scene 3/4 show `DENIED` lines in `openshell logs`.
- [ ] Optional: `network_middlewares` (`openshell/regex`) redaction of diary text toward the model API.
