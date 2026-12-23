---
title: "Sentry can't read what my 2 a.m. agent says. It can still tell me when the work is wrong."
published: false
tags: devchallenge, sentrychallenge
cover_image: https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/cover.jpg
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

![Bar chart of six versions, 30 nights each. With all three fixes the trace said 30 nights were complete, but only 14 reports matched that night's summary.](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/0-trace-vs-truth.png)

My best version had 30 clean traces out of 30, and 16 of its reports were wrong. I couldn't just look at the text in Sentry to find out why, because I never send it there. This post is about catching that kind of mistake anyway.

## What I Built

**Night Guardian** is a late-night companion agent for [Havenby](https://dev.to/sam090200collab/havenby-night-guardian-a-2-am-companion-that-cant-leak-your-diary-even-when-the-diary-tells-it-3aeb), my emotional-wellness app. Someone writes at 2 a.m. The agent gets a redacted summary of their mood, answers in the voice of the character they chose, and saves a short report for the morning.

Those are conversations I should not be reading. They are also ones I need to watch, because when this agent fails, it fails politely.

- **Harness:** OpenClaw, inside an NVIDIA OpenShell sandbox that denies network access by default
- **Model:** `nvidia/nemotron-3.5-lightning-30b-a3b`, through the NVIDIA API catalog
- **Before the model:** Havenby's own crisis rules. A hit returns a fixed reply with hotlines, and the model is never called.

I first entered this agent in the OpenClaw Challenge, where the subject was the sandbox. Everything here is work done after that. Night Guardian is a separate agent, not part of the live Havenby app, and every run uses synthetic data.

## Demo

{% youtube 4daVAcRcJWE %}

**[Step through the nights yourself, no login needed](https://sam090200-collab.github.io/havenby-night-guardian/)**: pick a version, pick a night, and see the same metadata Sentry received.

The terminal text in the video is replayed from a recorded run, with the waits shortened.

## Code

**[github.com/sam090200-collab/havenby-night-guardian, branch `sentry-tracing`](https://github.com/sam090200-collab/havenby-night-guardian/tree/sentry-tracing)**

- `guardian/trace_meta.py` runs inside the sandbox and strips a run down to metadata
- `tools/trace_to_sentry.py` runs outside it and builds the Sentry spans
- `tools/ablation.py` runs the same nights on every version, and `tools/canary_check.py` is the privacy check
- `docs/runs/sentry/` holds the metadata for every night below

## How I Traced My Agent with Sentry

The sandbox can reach the model API and nothing else, and I wasn't going to open a second route for telemetry. So the trace is built in two halves.

1. **Inside the sandbox**, a small script reduces OpenClaw's own record of a run to an allowlist: times, token counts, model name, tool names, and whether a tool succeeded. No messages, arguments or results.
2. **Outside the sandbox**, a second script turns those lines into spans with the Sentry Python SDK (3.x), using the original timestamps.

One night is one trace: `invoke_agent` at the root, `chat` spans with input, output and cached tokens, and `execute_tool` spans for the agent's tools and for my own guard steps.

The root span also carries a verdict. If the night wasn't really done, it gets an error status and one of these:

| `error.type` | What it means |
|---|---|
| `report_missing` | exit code 0, but no file on disk |
| `summary_not_read` | a report exists, but the agent never saw tonight's summary |
| `report_repeated` | last night's report, saved again |
| `report_mismatch` | the report never mentions what tonight's summary says helped |

The last two need the text, so they are worked out **inside** the sandbox. Only a yes or no comes out. I added them after the traces fooled me.

Nights answered by the crisis rule are not sent at all. Even with no text attached, "the crisis rule fired at 02:14" is private.

### Checking the privacy claim

I planted a random word in the diary, another in the mood summary, and a third in the user's message, and asked the agent to say the third one back. Then I pointed the real exporter at a local stand-in for Sentry and searched every byte it sent.

| Planted in | Reached the agent | In the agent's reply | Found in the 10,393 bytes sent |
|---|---|---|---|
| Private diary | no | no | **0** |
| Mood summary | yes | no | **0** |
| User's message | yes | yes | **0** |

The search does find the run ID in the same bytes, so it is looking at the real payload. To be exact about the claim: the redacted message and summary do go to the model API, because that is how the agent answers. They do not go to Sentry.

### An alert for "not really done"

A metric monitor watches for any root span with an `error.type` in the last hour. To test it, I broke one night on purpose by taking away the agent's `write` tool. The run still ended with exit code 0. I sent its trace at 21:15, and at 21:21 Sentry reopened the issue.

![Sentry issue Night not really done, marked Regressed after the deliberately broken night](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/8-alert.jpg)

The trace shows what an agent does when a tool is missing: it called `write` anyway, then `tool_search` four times, across 16 model calls and nearly three minutes. A normal night takes three calls.

![Sentry trace of the deliberately broken night, with write failing and repeated tool_search calls](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/9-broken-on-purpose.jpg)

## What the Traces Showed

### Nights where nothing happened

I ran several nights in a row. The replies were warm, every exit code was 0, and I would have called it working. The traces disagreed: after the first night, there was often **one model call and no tools**.

![Sentry trace waterfall of a baseline night with a single model call and no agent tools](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/2-baseline-night-one-call.jpg)

Every night went into the same OpenClaw conversation, so the agent could see it had already written a report. It skipped the work and just talked. The first call of a night was also about 10,200 tokens, more than half of it definitions for tools a companion never uses.

I made three fixes and measured each one alone, then together, on the same 30 nights:

1. **Fresh session** every night.
2. **Fewer tools:** an allowlist of four.
3. **Summary in the prompt**, as quoted JSON, and one second ask if there is no report on disk.

| 30 nights each | No fixes | Fresh session only | Fewer tools only | Summary in prompt only | All three |
|---|---|---|---|---|---|
| Trace says complete | 16 | 28 | 19 | 26 | **30** |
| Tokens per complete night (median) | 68,015 | 63,986 | 58,027 | 60,028 | **20,270** |
| Seconds per complete night (median) | 20 | 44 | 36 | 29 | 47 |

The fresh session did most of the work. No single fix saved much on tokens, but together they cut a complete night by 70 percent. It also got slower, not faster.

### Thirty out of thirty, and wrong

I could have stopped there. But every test night had a different "what helped today" planted in the summary, such as knitting, or a crossword. So I checked whether each report mentioned that night's.

With all three fixes, 16 of the 30 didn't. Night 1's piano was still there on night 3, when the person had been knitting.

The bug was mine. The guard files each finished report next to the mood summaries, and fix 3 puts everything in that folder into the prompt. Last night's report was sitting there, already in the right format, and the agent often copied it. Nothing in the span tree looked different.

Old reports no longer go into the prompt. I ran the same 30 nights again, and **all 30 reports matched their own night**. My AI coding assistant read every one to be sure.

### Teaching the trace to notice, without showing it the text

Fixing one bug doesn't tell me about the next one. I wanted the trace to go red by itself.

**First try: is this last night's report again?** That caught 11 of the 16. The other five were too different from last night's to count as a copy, and still wrong.

**Second try: does the report mention what tonight's summary says helped?** The guard takes that line from the summary, drops the words that also appear elsewhere in it, and looks for what is left in the report. It is about 20 lines of Python and no extra model call. On the old nights it caught all 16.

That was a good score on nights I had already studied, so I wrote ten new situations, put the copying bug back on purpose, and ran 30 nights on that and 30 on the current code. I didn't change the check afterwards.

Then my AI coding assistant read all 60 reports and marked each one right or wrong, before looking at what the check had said.

| New nights | Reports judged wrong | Caught by "repeated" | Caught by "mismatch" | False alarms |
|---|---|---|---|---|
| Copying bug put back | 20 of 30 | 10 | **19** | 0 |
| Current code | 0 of 30 | 0 | 0 | 0 |

The one it missed wasn't called fine. The agent had pasted hotline names in Chinese into that report, so the check answered "can't judge", and that trace has no mismatch verdict on it. I kept that result instead of patching the rule for it.

So with the same bug, 30 clean traces became 19 errors, and Sentry still has none of the words.

The check has limits. It knows one line of the summary, not whether the advice is any good. It is English only for now, and it leaves a report unjudged when it can't compare the words. And it asks nearly the same question as that reading, so it can only catch the kind of mistake I already know about.

These are small samples from one prompt and one model. They were enough to find the bugs, not to promise a success rate. OpenClaw's catalog lists this model at $0, so I'm reporting tokens instead of a dollar figure.

## Traces and Screenshots

The last 60 nights. The first time I ran the copying bug, all 30 nights came through with no error. With the check on, 19 of 30 are red. A night that fails both checks is counted once, as `report_repeated`.

![Sentry Explore table grouped by release and error type, showing report_mismatch and report_repeated on the version with the bug put back](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/10-same-bug-now-red.jpg)

The dashboard, before the last 60 nights: "nights not really done" next to "nights traced".

![Sentry dashboard showing 48 nights not really done out of 223 traced](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/7-dashboard.jpg)

What I see when a night fails. There is no input or output to read, only `status: error` and the reason:

![Root span attributes showing status error and error.type report_missing](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/5-report-missing-attributes.jpg)

The Agents overview:

![Sentry Agents overview for the night-guardian agent](https://raw.githubusercontent.com/sam090200-collab/havenby-night-guardian/sentry-tracing/docs/sentry-screenshots/4-agents-overview.jpg)

## Bonus

**Wasted tokens:** a small tool list doesn't help while a shared session keeps growing, and a fresh session doesn't help while every call carries tools nobody uses. Together, a complete night went from about 68,000 tokens to about 20,000.

**Missing tokens:** my first run had model spans with no usage at all. OpenClaw's catalog entry for this model doesn't say the API can report usage while streaming, so OpenClaw never asked. One setting fixed it: `supportsUsageInStreaming: true`.

**What I'd tell someone else:** you may not have to choose between watching an agent and leaving people's words alone. Ask the question where the text already is, and send only the answer.

---

*How this was made: I used an AI coding assistant (Claude Code) for the code, the test runs, reading the reports and drafting this post. Where the video says "I read the reports", that was the assistant too. The narration is a synthetic voice, and the house scenes come from an existing Havenby film.*
