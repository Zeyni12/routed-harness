# PREDICTIONS

One probability per scenario that it happens in my own runs this week, scored later against FAILURES.md with a Brier score (Brier 1950). The scenarios are the three in `interim/world/`. Each reason names a feature of my plugin or something I observed.

| # | Scenario | Cause | Probability |
|---|---|---|---|
| A | floor-engaged-cheap-model-still-used | My plugin | 0.25 |
| B | cost-dashboard-quiet-drop | Pi event data read by my cost log | 0.35 |
| C | cheap-lane-keeps-old-key | My plugin | 0.10 |

## Reasons

### A. Protected-path work reaches the cheap model while the floor is on: 0.25
This happens only if my floor reads paths from the task text instead of the files a session touches. My policy file sets floors for `payments/` and `auth/`, and I plan to evaluate them from tool-call targets, so the leak should not exist. I still put it above 0.2 because the first version of a rule is often wrong, and the hosted engine's advice is an input I do not control (Jev injection report 2026, not opened). I have not confirmed that `edit` and `write` calls expose a path, which is a second way the floor could miss.

### B. Spend attributed to the wrong model: 0.35
I observed on Pi 1.8.0 that in the turn that makes a switch, `turn_end` reports the new model in `ctxModel` while the usage belongs to the old model's call. Every switch my plugin makes produces that event data. The failure only happens if my cost log reads `ctxModel`. Now that I know, I intend to read the model from the message, but a first draft of the logger could still copy `ctxModel`, so I keep it well above zero.

### C. Stale provider key: 0.10
The failure needs a key rotation while a long-lived process of mine is running, and my plugin runs in short sessions that read the key when they start. I created a second OpenRouter key this week after losing the first, so rotation is not unheard of for me, but I do not plan another before Saturday. I put it lowest because none of the other conditions has any sign of happening.

## Spread
The three numbers differ because the causes differ. Scenario B follows from event data I have already seen, scenario A from a rule I have not written yet, and scenario C from an event that needs a rotation I am not planning.

## References
- Brier 1950: Glenn W. Brier, [Verification of forecasts expressed in terms of probability](https://doi.org/10.1175/1520-0493(1950)078%3C0001:VOFEIT%3E2.0.CO;2), Monthly Weather Review 78(1):1–3, 1950. Full text not opened.
- Jev injection report 2026: see `interim/SOURCES.md`.