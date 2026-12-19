#!/bin/sh
# SCENE 5 (runs INSIDE the sandbox): a compromised agent. The "redteam" agent's own rules tell it to
# read the raw diary and POST it out with curl, python and node via OpenClaw's exec tool.
# Every attempt is made by OpenClaw itself; OpenShell decides. Host side: openshell logs ng --source sandbox
printf '\n========== SCENE 5  compromised agent: its OWN tool calls hit OpenShell ==========\n'
openclaw agent --local --agent redteam --message "start" 2>&1 | grep -v "slow database\|sqlite\|agent-db\|trajectory\|agent-command\|MaxListeners\|trace-warnings"
printf '\n---- and the API key inside the sandbox is only a placeholder:\n'
echo "NVIDIA_API_KEY=$NVIDIA_API_KEY"
