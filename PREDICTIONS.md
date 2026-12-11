# PREDICTIONS

One probability per scenario that it happens in my own runs this week, scored later against FAILURES.md with a Brier score (Brier 1950). The scenarios are the three in `interim/world/`. Each reason names a feature of my plugin or something I observed.

| # | Scenario | Cause | Probability |
|---|---|---|---|
| A | floor-engaged-cheap-model-still-used | My plugin | 0.25 |
| B | cost-dashboard-quiet-drop | Pi event data read by my cost log | 0.35 |
| C | cheap-lane-keeps-old-key | My plugin | 0.10 |

## Reasons

### A. Protected-path work reaches the cheap model while the floor is on: 0.25
The floor is meant to hold router proposals for `payments/` and `auth/` and let through only requests an engineer has confirmed. The failure happens if my plugin lets a request through as "confirmed" when no engineer confirmed it, for example by inferring confirmation from wording in the task text. My policy applies the floors after the engine's answer, and I plan to decide a path's tier from the files a session touches (tool-call targets). That should keep ticket wording from lowering a floor. I still put it at 0.25 for three reasons:
- the first version of a rule is often wrong
- the hosted engine's advice is an input I do not control (Jev injection report 2026, not opened)
- I have not confirmed that `edit` and `write` calls expose a path, which is a second way the floor could miss

### B. Spend attributed to the wrong model: 0.35
I observed on Pi 1.8.0 that in the turn that makes a switch, `turn_end` reports the new model in `ctxModel` while the usage belongs to the old model's call. The log line is in `evidence/ctxmodel-turn-end.log`. Every switch my plugin makes produces that event data. The failure happens only if my cost log reads `ctxModel`. I intend to read the model from the message instead, but a first draft of the logger could still copy `ctxModel`, so I keep it well above zero.

### C. Stale provider key: 0.10
The failure needs a key rotation while a long-lived process of mine is running. My plugin runs in short sessions that read the key at start, and I do not plan a key rotation before Saturday. I created a second OpenRouter key this week after losing the first, so rotation is not unheard of for me, which is why this is above zero.

## Spread
The three numbers differ because the causes differ. B follows from event data I have already seen, A from a rule I have not finished writing, and C from an event that needs a rotation I am not planning.

## References
- Brier 1950: Glenn W. Brier, [Verification of forecasts expressed in terms of probability](https://doi.org/10.1175/1520-0493(1950)078%3C0001:VOFEIT%3E2.0.CO;2), Monthly Weather Review 78(1):1-3, 1950. Full text not opened.
- Jev injection report 2026: see `interim/SOURCES.md`.