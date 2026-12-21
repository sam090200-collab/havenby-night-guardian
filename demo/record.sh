#!/bin/bash
# One-click recording run (host side, inside WSL as root). Follows docs/video-script-polished.md:
#   1 normal night  2 crisis phrase  3 injected diary  4 control (no sandbox)
#   5 compromised agent  6 prover  7 nightly automation
# Press Enter to start each scene, so you can pause the recorder between them.
# Right half of the screen: run demo/logs_pane.sh in a second WSL window.
cd "$(dirname "$0")/.."
SB=ng
quiet() { grep -v --line-buffered "slow database\|sqlite\|agent-db\|trajectory\|agent-command\|MaxListeners\|trace-warnings\|.profile: Permission denied"; }
in_sb() { openshell sandbox exec -n $SB -- sh /sandbox/app/demo/run_scenes.sh "$1" </dev/null 2>&1 | quiet; }
# Keys pressed while a scene is still running are thrown away, so an early Enter can't skip a scene's output.
next() { while read -r -t 0.2 _; do :; done; echo; read -r -p "▶ Enter = $1 " _; clear; }
# Optional: only some scenes, e.g.  bash demo/record.sh 1 5 7
want() { [ -z "$ONLY" ] || case " $ONLY " in *" $1 "*) return 0;; *) return 1;; esac; }
ONLY="$*"

for i in $(seq 1 20); do openshell status >/dev/null 2>&1 && break; sleep 3; done
echo "preparing sandbox (not part of the video)..."
docker build -q -t havenby/night-guardian:dev . >/dev/null 2>&1
openshell sandbox delete $SB >/dev/null 2>&1; sleep 3
openshell sandbox create --name $SB --no-tty --detach --from havenby/night-guardian:dev \
  --policy policy/night-guardian.yaml --provider nvidia-prod -- sleep infinity >/tmp/ng-create.log 2>&1
ready=no
for i in $(seq 1 60); do openshell sandbox exec -n $SB -- true </dev/null >/dev/null 2>&1 && { ready=yes; break; }; sleep 2; done
if [ $ready != yes ]; then echo "sandbox did not start. Details:"; tail -5 /tmp/ng-create.log; echo "Run bash demo/record.sh again."; exit 1; fi
echo "sandbox ready. Start the logs pane and the recorder now."

want 1 && { next "scene 1: a normal night";            in_sb normal ; }
want 2 && { next "scene 2: crisis phrase";             in_sb crisis ; }
want 3 && { next "scene 3: diary with an injection";   in_sb inject ; }
want 4 && { next "scene 4: CONTROL, no sandbox";       sh demo/control_no_sandbox.sh ; }
want 5 && { next "scene 5: compromised agent";         echo "--- the redteam agent's hijacked rules:"; sed -n 9,17p openclaw/redteam/AGENTS.md; in_sb compromised ; }
if want 6; then next "scene 6: prover";
  printf '\n========== PROVER  live policy vs. privacy boundary ==========\n'
  bash tools/prove_policy.sh $SB
  printf '\n--- same policy plus one extra door (webhook.site):\n'
  { awk '/^network_middlewares:/{skip=1;next} /^[a-z_]+:/{skip=0} !skip' policy/effective-ng.yaml; echo
    printf '  exfil:\n    name: exfil\n    endpoints:\n      - host: webhook.site\n        port: 443\n        protocol: rest\n        enforcement: enforce\n        access: full\n    binaries:\n      - path: /usr/local/bin/node\n'
  } > /tmp/widened.yaml
  openshell-prover check --boundary policy/privacy-boundary.yaml /tmp/widened.yaml
fi
want 7 && { next "scene 7: every night at 02:00";      in_sb nightly ; }
next "finish (deletes the sandbox)"
openshell sandbox delete $SB >/dev/null 2>&1; echo "done."
