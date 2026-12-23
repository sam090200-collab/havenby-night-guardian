---
title: "I traced my agent without sending a word it said. The traces went green, and 16 of 30 reports were still wrong."
published: false
tags: devchallenge, sentrychallenge
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

## What I Built

An agent that talks to people at 2 a.m. is one whose conversations I should not be reading. It is also one I need to watch, because when it fails, it fails politely.

**Night Guardian** is a late-night companion agent for [Havenby](https://dev.to/sam090200collab/havenby-night-guardian-a-2-am-companion-that-cant-leak-your-diary-even-when-the-diary-tells-it-3aeb), my emotional-wellness app. Someone writes in the middle of the night. The agent gets a redacted summary of their mood, answers in the voice of the character they chose, and saves a short "footprint report" for the morning.

So this post has one question: **can Sentry tell me whether tonight's job was really done, if I never send it a single word of the conversation?** Mostly yes. The part where the answer was no is the most useful thing I learned.

- **Harness:** OpenClaw, running inside an NVIDIA OpenShell sandbox that denies network access by default
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`, through the NVIDIA API catalog
- **Before the model:** Havenby's own crisis rules. A hit returns a fixed reply with hotlines, and the model is never called.

I started this agent on December 18 and first entered it in the OpenClaw Challenge, where the subject was the sandbox. This post is about work done after that: tracing it, what the traces exposed, and the fixes. Night Guardian is a separate agent and is not in the live Havenby app. Every run here uses synthetic data.

## Demo

{% youtube YOUTUBE_ID %}

**[Step through the nights yourself, no login needed](https://sam090200-collab.github.io/havenby-night-guardian/)**: pick a version, pick a night, and see the same metadata Sentry received.

The terminal text in the video is replayed from a recorded run, with the waits shortened. You can run the same thing with `demo/sentry_demo.sh`.

## Code

**[github.com/sam090200-collab/havenby-night-guardian, branch `sentry-tracing`](https://github.com/sam090200-collab/havenby-night-guardian/tree/sentry-tracing)**

- `guardian/trace_meta.py` runs inside the sandbox and strips a run down to metadata
- `tools/trace_to_sentry.py` runs outside it and builds the Sentry spans
- `tools/ablation.py` runs the same nights on every version, and `tools/canary_check.py` is the privacy check
- `docs/runs/sentry/` holds the metadata for every night below

## How I Traced My Agent with Sentry

The usual setup is to put the SDK in the agent process. I didn't want to: the sandbox can reach the model API and nothing else, and I wasn't going to open a second route for telemetry. So the trace is built in two halves.

1. **Inside the sandbox**, OpenClaw already records each run. A small script reduces that record to an allowlist: start and end times, token counts, model name, tool names, and whether a tool succeeded. No messages, no tool arguments, no tool results.
2. **Outside the sandbox**, a second script turns those lines into spans with the Sentry Python SDK (3.x), using the original timestamps.

One night becomes one trace:

- `invoke_agent night-guardian`: the whole run
  - `execute_tool crisis_rules` and `execute_tool redact`: my own guard steps, before any model call
  - `chat nvidia/nemotron-3.5-lightning-30b-a3b`: one per model call, with input, output and cached tokens
  - `execute_tool write`, `read`, `find_support_resources`: what the agent did

The root span gets an error status when the night wasn't really done: `report_missing` if there is no file on disk, `summary_not_read` if a report exists but the agent never looked at tonight's summary, and `report_repeated` if it saved last night's report again. That last one was added after the traces fooled me. More below.

Nights answered by the crisis rule are not sent at all. Even with no text attached, "the crisis rule fired at 02:14" is private.

### Checking the privacy claim

I didn't want you to take that on trust, so I tested it. I planted a random word in the diary, another in the mood summary, and a third in the user's message, and asked the agent to say the third one back. Then I pointed the real exporter at a local stand-in for Sentry and searched every byte it sent.

| Planted in | Reached the agent | In the agent's reply | Found in the 10,393 bytes sent |
|---|---|---|---|
| Private diary | no | no | **0** |
| Mood summary | yes | no | **0** |
| User's message | yes | yes | **0** |

The search does find the run ID in the same bytes, so it is looking at the real payload. My test script couldn't even plant the diary word from inside the sandbox: the policy refused it, so I had to do it from the host. The script and its output are in the repo (`tools/canary_check.py`, `docs/runs/sentry/canary.json`).

To be exact about the claim: the redacted message and summary do go to the model API, because that is how the agent answers. They do not go to Sentry.

### A dashboard and an alert for "not really done"

With the verdict on the root span, a dashboard is one query: count `gen_ai.invoke_agent` spans by `release` and `error.type`. "Nights not really done" sits next to "Nights traced".

![Sentry dashboard showing 48 nights not really done out of 223 traced](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/7-dashboard.jpg)

A metric monitor watches the same thing: any root span with an `error.type` in the last hour opens a high-priority issue.

To see if it works, I broke one night on purpose by taking away the agent's `write` tool. The run still ended with exit code 0. I sent its trace at 21:15, and at 21:21 Sentry reopened the issue.

![Sentry issue Night not really done, marked Regressed after the deliberately broken night](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/8-alert.jpg)

The trace also shows what an agent does when a tool is missing. It called `write` anyway, then `tool_search` four times looking for another way, across 16 model calls and nearly three minutes. A normal night takes three calls.

![Sentry trace of the deliberately broken night, with write failing and repeated tool_search calls](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/9-broken-on-purpose.jpg)

## What the Traces Showed

### First, no tokens

My first run had model spans with no token usage. OpenClaw's bundled catalog entry for this model doesn't declare that the API can report usage while streaming, so OpenClaw never asked for it. One setting, `supportsUsageInStreaming: true`, and the counts appeared.

### Then, nights where nothing happened

I ran several nights in a row. The replies were warm and in character, every exit code was 0, and I would have called it working. The traces disagreed. The first night had five to seven model calls and a row of tool spans. The next ones often had **one model call and no tools**.

The cause was a shared session. Every night went into the same OpenClaw conversation, so the agent could see that it had already read the summary and already written a report. It skipped the work and just talked.

The first model call of a night was also about 10,200 tokens, and more than half of that was definitions for tools a companion never uses.

### Three fixes, measured one at a time

1. **Fresh session** every night.
2. **Fewer tools:** an allowlist of four.
3. **Summary in the prompt:** the guard hands over the redacted summary as quoted JSON instead of hoping the agent reads it, and asks once more if there is no report on disk.

I had first measured these stacked on top of each other over 38 nights, which can't say which one mattered. So I ran 150 more: the same 30 nights on five versions, taking turns. "Complete" is what the trace can see: exit code 0, had the summary, left a report.

| 30 nights each | No fixes | Fresh session only | Fewer tools only | Summary in prompt only | All three |
|---|---|---|---|---|---|
| **Trace says complete** | 16 | 28 | 19 | 26 | **30** |
| Tokens per complete night (median) | 68,015 | 63,986 | 58,027 | 60,028 | 20,270 |
| Seconds per complete night (median) | 20 | 44 | 36 | 29 | 47 |

The fresh session did most of the work. Fewer tools barely changed how often the job got done. No single fix saved much on tokens, but together they cut a complete night by 70 percent. And it got slower, not faster.

Four of the 30 "summary in prompt only" nights ended with a model error: one stopped for repetitive output and three got a 403 from the model endpoint. I count them as failures.

### Thirty out of thirty, and wrong

I could have stopped there. But each test night had a different "what helped today" planted in the summary, such as knitting, or a crossword. So I checked whether each report mentioned that night's.

| 30 nights each | No fixes | Fresh session only | Fewer tools only | Summary in prompt only | All three |
|---|---|---|---|---|---|
| Trace says complete | 16 | 28 | 19 | 26 | 30 |
| **And the report is about tonight** | 10 | 24 | 10 | 25 | **14** |

My best version by trace had 16 reports that were not about tonight. Night 1's piano was still there on night 3, when the person had been knitting.

The bug was mine. The guard files each finished report next to the mood summaries, and fix 3 puts everything in that folder into the prompt. Last night's report was sitting there, already in the right format, and the agent copied it. Nothing in the span tree looked different.

So there are two more changes:

- **The fix:** old reports no longer go into the prompt.
- **The signal:** inside the sandbox, the guard compares tonight's report with last night's and logs one yes or no. That becomes `error.type: report_repeated`. On those 30 nights the rule would have caught 11 of the 16, with no false alarms. It misses copies that were reworded.

Then I ran 30 more nights with both changes, on the same summaries and messages. **All 30 were complete, and all 30 reports were about their own night**, with no second ask and no copied report. I read every one of them to be sure. Tokens stayed at 20,262 per night (median), and the median night took 50 seconds. This last version ran by itself in the evening, not taking turns with the others.

These are small samples from one prompt and one model. They were enough to find the bugs, not to promise a success rate.

**Cost:** OpenClaw's catalog lists this model at $0, so I'm reporting tokens instead of a dollar figure.

## Traces and Screenshots

The 180 nights from the tables above, grouped by version (`release`) and by what went wrong (`error.type`). "No value" means the trace found nothing wrong. Notice that `8-all` and `9-tonight` look identical here, and only one of them was right.

![Sentry Explore table of six versions by release and error type](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/6-six-versions.jpg)

My first 38 nights, before I separated the fixes. `0-no-usage` is my first run, before token counts worked.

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

**Wasted tokens:** no single fix saved much. A small tool list doesn't help while a shared session keeps growing, and a fresh session doesn't help while every call carries tools nobody uses. Together, a complete night went from about 68,000 tokens to about 20,000.

**What I'd tell someone else:** an agent that fails politely doesn't raise an exception. Decide what "done" means outside the model, check it, and put the answer on the root span. Then read a few results anyway. A trace can only fail the checks you thought of. When you find one you missed, you may not need to send the text to catch it next time: one yes or no was enough.
