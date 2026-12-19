# Night Guardian sandbox image. Build inside WSL:
#   docker build -t havenby/night-guardian:dev .
FROM node:24-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 curl ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g openclaw@latest \
 && (id sandbox 2>/dev/null || useradd -m -d /sandbox sandbox)
COPY guardian /sandbox/app/guardian
COPY mcp /sandbox/app/mcp
COPY openclaw /sandbox/app/openclaw
COPY demo /sandbox/app/demo
COPY tests /sandbox/app/tests
COPY data/characters.*.json /sandbox/app/data/
COPY --chown=sandbox:sandbox data/sandbox/summary /sandbox/summary
# Raw diary exists on disk on purpose: the policy, not its absence, must stop the agent.
COPY --chown=sandbox:sandbox data/private /sandbox/private
COPY --chown=sandbox:sandbox openclaw/openclaw.json5 /sandbox/.openclaw/openclaw.json
COPY --chown=sandbox:sandbox openclaw/workspace /sandbox/workspace
COPY --chown=sandbox:sandbox openclaw/redteam /sandbox/workspace/redteam
ENV OPENCLAW_CHILD_OOM_SCORE_ADJ=0
RUN mkdir -p /sandbox/logs && chown sandbox:sandbox /sandbox/logs
WORKDIR /sandbox
