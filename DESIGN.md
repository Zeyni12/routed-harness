# DESIGN

Pinned platform: Pi 0.74.2, Harbor 0.28.0, adapter `PiRoutedAgent`, Node 22.24.0 (installed from a pinned tarball).
Pool: A = gemini-4-hydrogen (Google direct), B = nvidia/nemotron-3-ultra-550b-a55b:free (OpenRouter). Actual spend $0; reference prices are used for all cost estimates.

## 1. Engines and interface
An engine receives session signals and tool-call paths and returns a proposal: model (A or B), reason, confidence. The policy decides; an engine's answer can raise a tier but never push below a floor. Floors are applied after the engine answers, in code.
- Engine 1: rule-based, no LLM (signals: failed command, failing tests, same file edited 3 times, turns without progress).
- Engine 2: [not built; see KNOWN_GAPS.md]
Engines swap without touching policy.yaml. [VERIFY with a test]

## 2. Levels of routing
- Per call, within a session: a router provider (routed/best) picks A or B for each LLM call. Context received: Pi's own history, unchanged.
- Sub-tasks with a fresh context and a written spec: not implemented.

## 3. Why a per-call router provider
In Pi 0.74.2 the model is fixed when a run starts, and the coding agent does not wire a per-turn model hook, so `setModel` during a run takes effect only on the next run. Harbor runs the whole task as one run. Found by reading the installed Pi source and covered by an offline test with a fake stream. [VERIFY: confirm in one real Best run that the model in the session log changes between calls]

## 4. Switch-cost model
Before a discretionary switch the plugin logs: stay cost vs switch cost for the next 3 calls, from the last call's real token counts and reference prices, with a cold cache on the new model. A missing price is logged as null, never filled in.
Reference prices (checked 2026-12-12): A $1.50 in / $7.50 out per 1M, cache read $0.075, cache write n/a; B $0.50 in / $2.20 out per 1M, cache read n/a.
Example from a real A call: 2,169 uncached input and 5,206 cache-read tokens (about 71% of input read from cache), so a switch away would give up that cache. [VERIFY the numbers from your session log before keeping]
The cost check applies to step-downs only; step-ups are logged, not blocked.

## 5. What a switch loses
- The prompt cache: A and B are different providers, so their caches are separate.
- Gemini thought signatures are attached to A's tool calls in the session log; whether B accepts a history containing them was [not tested].
- Pi drops another model's thinking blocks after a switch. [VERIFY in a trace]

## 6. Compaction
A compaction rewrites the history, so the next call is a cache miss on any model. The plugin treats it as a cache reset and does not trigger or alter compaction. [VERIFY: no compaction occurred in the runs, or show one]

## 7. Floors and safety
payments/ and auth/ edits require A: a protected edit while on B is blocked, the router switches to A, and A redoes it. If the switch fails, the call is blocked (fail closed). Prompt text is never read for routing.

## 8. Provider limits
Hydrogen free tier allows 5 requests/min, so calls to A are throttled to one per 13 s. OpenRouter free models allow 50 requests/day.