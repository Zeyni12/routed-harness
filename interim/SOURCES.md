# SOURCES

For each mechanism a scenario rests on: where it is documented, or where I observed it. Sources are cited by alias; full references are at the end. Pages were opened between 5 and 9 December 2026.

The three scenarios run on Sim Hours' simulator, which moves counts of requests between queues, workers and APIs. It does not model tokens or prompt caches. Each scenario therefore uses the closest simulator mechanism for a routing failure. The "Where my world departs" lines say what the simulator stands in for.

## Scenario A: floor-engaged-cheap-model-still-used

### A1. Text in a ticket can move an LLM decision engine
- Reported: an independent evaluation moved Jev's choice with one injected sentence on 73.5% of tickets (Jev injection report 2026). I have **not** opened the evaluation. I cite the figure as the brief reports it and do not rely on its size.
- Where my world departs: the simulator plants the failure as a gate that lets a share of requests through because they carry the label `manual`. The 60% share is a parameter, not a measured rate.

### A2. A plugin can see which file a tool call touches
- Documented: the `tool_call` event exposes the tool's input, and the page's example shows the `path` of a `read` call (Pi extensions). A floor that checks the files a session has touched, not only the ticket text, is the fix the scenario's rollback stands in for.
- Not confirmed: that `edit` and `write` carry a path in the same way. I have not tested it.

## Scenario B: cost-dashboard-quiet-drop

### B1. Observed by me: in the turn that changes the model, one turn reports two models
- Observed on 8 December 2026 on Pi 1.8.0 (`@earendil-works/pi-coding-agent`), in a Docker container, through OpenRouter, with the extension `interim/evidence/switch-test.ts`. Log: `interim/evidence/pi-switch-test.jsonl`.
- Test: an extension registered a `switch_model` tool that called `pi.setModel()`. I asked the agent to call it and then run `ls`.
- Result 1: in the turn that made the switch, `turn_end` reported `ctxModel` as the new model, while `msgModel` and the token usage belonged to the old model's call. Anything that attributes usage by the model in effect at turn end bills the wrong model for that call.
- Result 2: the first `request` after the tool call already used the new model, so the change took effect between two LLM calls inside one run.
- Result 3: `model_select` reported `source: "set"` both for my manual `/model` choice and for the extension's `pi.setModel()` call.
- Limits: the models were free OpenRouter models, not the models in the scenario. The call before the switch already had `cacheRead: 0`, so this run does not show a cache drop caused by the switch, and I make no claim about it.
- Where my world departs: the scenario's tile drops about one call in eight (`share_bp: 1200`). That rate is a simulator parameter. I observed the mismatch of one turn per switch, not rows being lost from a join.

### B2. Prices on the strong model's card
- Documented: a cache read costs 0.05 times the base input price on Opus 5.5, and a 5-minute cache write costs 1.25 times (Prompt caching prices A). The strong-provider card repeats this; the scenario itself does not depend on it.

## Scenario C: cheap-lane-keeps-old-key

### C1. A disabled or invalid key is rejected with 401
- Documented: OpenRouter returns 401 for invalid credentials, including a disabled or invalid API key (OpenRouter errors).

### C2. Rotating a key can replace the old one at once
- Documented: updating a bring-your-own-key credential with a new key rotates it in place and overwrites the previous key (OpenRouter BYOK update).
- Where my world departs: the scenario gives the old key a 10-minute grace (`grace_min: 10`). I found no documented grace in the source above. The grace only makes the failure start ten minutes after the rotation, at 13:20.

### C3. A process keeps the credential it read at start-up
- Not documented in the pages I opened and not observed by me. It is the behaviour the simulator's stale-credential mechanism plants, and the scenario states it in the sealed answer key. I treat it as general engineering practice and expect to be asked about it.

### C4. A failed cheap call falls back to the strong model
- This is the design of my plugin, not documented behaviour. In my own run a failed request (HTTP 402) still produced a `turn_end` with zero usage, which is why a decision record can show a failed call followed by a fallback (observed 8 December 2026, Pi 1.8.0).

## References

- Prompt caching prices A: Anthropic, [Prompt caching](https://platform.claude.com/en/docs/build-with-claude/prompt-caching), Claude developer documentation.
- Pi extensions: Pi, [Extension API](https://docs.pi.dev/latest/extensions).
- Jev injection report 2026: Pulumi, [Route every Claude Code message to the right model with Jev](https://www.pulumi.com/blog/route-every-claude-code-message-to-the-right-model-with-jev/), Pulumi blog. Reports the 73.5% result from an independent evaluation; the evaluation itself was not opened.
- OpenRouter errors: OpenRouter, [Errors and Debugging](https://openrouter.ai/docs/api_reference/errors-and-debugging.md), API documentation.
- OpenRouter BYOK update: OpenRouter, [Update a BYOK provider credential](https://openrouter.ai/docs/api/api-reference/byok/update-a-byok-provider-credential.md), API reference.