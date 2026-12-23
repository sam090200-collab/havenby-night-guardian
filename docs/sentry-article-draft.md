---
title: "My 2 a.m. agent kept answering kindly and stopped doing its job. The trace showed me."
published: false
tags: devchallenge, sentrychallenge
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

## What I Built

**Night Guardian** is a late-night companion agent for [Havenby](https://dev.to/sam090200collab/havenby-night-guardian-a-2-am-companion-that-cant-leak-your-diary-even-when-the-diary-tells-it-3aeb), my emotional-wellness app. Someone writes at 2 a.m. The agent reads a redacted summary of their mood, answers in the voice of the character they chose, and saves a short "footprint report" for the morning.

- **Harness:** OpenClaw, running inside an NVIDIA OpenShell sandbox that denies network access by default
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`, through the NVIDIA API catalog
- **Before the model:** Havenby's own crisis rules. A hit returns a fixed reply with hotlines, and the model is never called.

I started this agent on December 18 and first entered it in the OpenClaw Challenge, where the subject was the sandbox. This post is about work done after that: tracing it, what the traces exposed, and the fixes. Every run here uses synthetic data.

## Demo

{% youtube YOUTUBE_ID %}

Two nights in a row before the fix, two after, and their traces in Sentry. The terminal text is replayed from the recorded run, with the waits shortened. You can run the same thing with `demo/sentry_demo.sh`.

## Code

**[github.com/sam090200-collab/havenby-night-guardian, branch `sentry-tracing`](https://github.com/sam090200-collab/havenby-night-guardian/tree/sentry-tracing)**

- `guardian/trace_meta.py` runs inside the sandbox and strips a run down to metadata
- `tools/trace_to_sentry.py` runs outside it and builds the Sentry spans
- `docs/runs/sentry/` holds the metadata for all 38 nights below

## How I Traced My Agent with Sentry

The usual setup is to put the SDK in the agent process. I couldn't: the whole promise of this agent is that it has no route out, and I wasn't going to open one for telemetry. So the trace is built in two halves.

1. **Inside the sandbox**, OpenClaw already records each run. A small script reduces that record to an allowlist: start and end times, token counts, model name, tool names, and whether a tool succeeded. No messages, no tool arguments, no tool results.
2. **Outside the sandbox**, a second script turns those lines into spans with the Sentry Python SDK (3.x), using the original timestamps.

One night becomes one trace:

- `invoke_agent night-guardian`: the whole run
  - `execute_tool crisis_rules` and `execute_tool redact`: my own guard steps, before any model call
  - `chat nvidia/nemotron-3.5-lightning-30b-a3b`: one per model call, with input, output and cached tokens
  - `execute_tool write`, `read`, `find_support_resources`: what the agent did

The root span gets an error status when the night wasn't really done: `report_missing` if there is no file on disk, `summary_not_read` if a report exists but the agent never looked at tonight's summary.

Nights answered by the crisis rule are not sent at all. Even with no text attached, "the crisis rule fired at 02:14" is private.

## What the Traces Showed

### First, no tokens

My first run had model spans with no token usage. OpenClaw's bundled catalog entry for this model doesn't declare that the API can report usage while streaming, so OpenClaw never asked for it. One setting, `supportsUsageInStreaming: true`, and the counts appeared.

### Then, nights where nothing happened

I ran several nights in a row. The replies were warm and in character, every exit code was 0, and I would have called it working. The traces disagreed. The first night had five to seven model calls and a row of tool spans. The next ones often had **one model call and no tools**.

Across 16 baseline nights:

- 9 wrote no report
- only 3 looked at that night's mood summary, and those were the first night in each sandbox
- so 4 nights produced a report about a mood the agent had not checked

The cause was a shared session. Every night went into the same OpenClaw conversation, so the agent could see that it had already read the summary and already written a report. It skipped the work and just talked.

### And a prompt full of tools it never used

The first model call of a night was about 10,200 tokens. More than half of that turned out to be tool definitions a companion has no use for.

### How I fixed it

**Round 1:** a new session for every night, and an allowlist of four tools. The first prompt dropped to about 4,700 tokens. 9 of 11 nights were complete. The traces of the other two showed one with no `write` and one with no `read`.

**Round 2:** I stopped relying on the model to fetch what it always needs. The guard now puts the redacted summary into the prompt as quoted JSON. If there is still no report on disk afterwards, it asks once more. 10 of 10 nights were complete, one of them only because of that second ask. The calls spent listing and reading files were gone.

| | Baseline | Round 1 | Round 2 |
|---|---|---|---|
| Nights run | 16 | 11 | 10 |
| Report written | 7 | 10 | 10 |
| Agent had tonight's summary | 3 | 10 | 10 |
| **Both** | **3** | **9** | **10** |
| First prompt, tokens (median) | 10,188 | 4,719 | 5,009 |
| Model calls per complete night (median) | 7 | 5 | 3 |
| Tokens per complete night (median) | 77,647 | 35,528 | 22,920 |
| All tokens spent ÷ complete nights | 146,665 | 40,986 | 24,680 |
| Seconds per complete night (median) | 36 | 82 | 55 |

**It did not get faster.** A complete night took 36 seconds at the median before and 55 after. The baseline median comes from only three nights, the model wrote longer output in the later rounds, and I was building images on the same machine during part of round 1. The trace also shows about 11 seconds in round 2 before the first model call, which is OpenClaw starting up. That is the next thing I would work on.

**Cost:** OpenClaw's catalog lists this model at $0, so I'm reporting tokens instead of a dollar figure.

These are small samples from one prompt and one model. They were enough to find the bug, not to promise a success rate.

## Traces and Screenshots

All 38 nights, grouped by version (`release`) and by what went wrong (`error.type`). "No value" means the night was complete. `0-no-usage` is my first run, before token counts worked.

![Sentry Explore table counting agent runs by release and error type](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/1-runs-by-release-and-error.jpg)

A baseline night that looked fine from the outside. One model call, no agent tools, no report:

![Sentry trace waterfall of a baseline night with a single model call and no agent tools](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/2-baseline-night-one-call.jpg)

The same night's root span. There is no input or output to read, only `status: error` and `error.type: report_missing`:

![Root span attributes showing status error and error.type report_missing](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/5-report-missing-attributes.jpg)

A round 2 night. The support lookup and the `write` are both there, and so is the startup gap before the first model call:

![Sentry trace waterfall of a round 2 night with the support lookup and the write tool](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/3-round2-night.jpg)

The Agents overview:

![Sentry Agents overview for the night-guardian agent](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/4-agents-overview.jpg)

## Bonus

**Wasted tokens:** the two biggest savings came from sending fewer tool definitions and from handing over files the agent always needs.

**What I'd tell someone else:** an agent that fails politely doesn't raise an exception. Decide what "done" means outside the model, check it, and put the answer on the root span.
