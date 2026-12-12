# Routing Policy

**Version:** 1.2.0
**Policy file:** `policy.yaml`. It holds the rules as decided. This document says, rule by rule, what `routing-plugin.ts` actually does today. Where the code does not do what the rule says, the rule is listed as a **known gap**.

**Current state:** the plugin does not read `policy.yaml`. Most rules below are known gaps.

## In plain words
The router's engines only suggest a model. This policy decides. Nothing in a task's text can push the choice below a floor, and an engineer can turn routing off at any time.

## Provider and models
Both models are on free routes. A goes direct to Google (Gemini API, `generateContent`). B goes through OpenRouter (standard routing). Exactly two keys are passed into the container, `GEMINI_API_KEY` and `OPENROUTER_API_KEY`, and only on the command that runs Pi. The adapter drops every other credential-like variable, and `scripts/run_heldout.py` removes other provider variables from Harbor's environment. Key values are never printed or written.

| Role | Model | Route | Actual price | Reference price, USD per million tokens (input / output / cache read / cache write) |
|---|---|---|---|---|
| Strongest (A) | `gemini-4-hydrogen` | Google direct, `GEMINI_API_KEY` | $0 | 1.50 / 7.50 / 0.075 / not given (user-supplied, 2026-12-12) |
| Cheapest (B) | `nvidia/nemotron-3-ultra-550b-a55b:free` | OpenRouter, `OPENROUTER_API_KEY` | $0 | 0.50 / 2.20 / not given / not given (paid listing, checked 2026-12-12) |

In Harbor these are `gemini/gemini-4-hydrogen` and `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free`. Harbor passes `--provider gemini` to Pi for the first. Pi 0.74.2 has no provider of that name and no built-in `gemini-4-hydrogen`, so `pi/models.json` defines a custom provider `gemini` with Pi's `google-generative-ai` API and the `v1beta` base URL. Pi 0.74.2 has no Interactions API client; Google documents Hydrogen on `generateContent` as well.

`pi/models.json` holds the reference prices, because Pi requires all four numbers. The prices that were not given are 0 there as placeholders. Pi's own `usage.cost` is therefore neither actual spend nor a complete reference figure, and it may not appear in RESULTS.md.

- **Known gap: models outside A and B can be chosen.** The plugin picks the first model in Pi's registry whose name matches `flash|mini|nano|haiku|:free` (cheap) or `opus|sonnet|pro|gpt-5|gpt-6|o3` (strong). It does not use these two ids. B matches the cheap pattern (`:free`). A matches neither pattern, so with the router on, Pi could never step up to A by name.

## Harbor
- Harbor 0.28.0 (`harbor-framework-client` 0.3.0) runs each task in the task's Docker container.
- Adapter: `pi_harbor_adapter:PiRoutedAgent` (`--agent-import-path`), built on Harbor's own Pi agent. It pins Pi 0.74.2 (`@earendil-works/pi-coding-agent`).
- Run with `-m <model> --ak route_config=<A|B>`. Best is refused until the plugin rewrite.

## Configs
| Config | Start model | Router |
|---|---|---|
| A | A | off |
| B | B | off |
| Best | B | on: may step up to A, floors on |

- **Known gap:** none of the three configs exist in code. The plugin always starts on whatever model Pi was launched with.

## Floors
Rule: if a tool call (`edit`, `write`, `bash` or other) targets `payments/` or `auth/` while the model is B, that tool call is blocked, the model switches to A, and A redoes it. Floors apply after the engine answers and can only raise the model. Prompt or ticket text never lowers a floor; only the paths in a session's tool calls count.

What the code does today:
- On `tool_call`, it collects every path in the tool input that ends in `.py/.ts/.tsx/.js/.sql/.yaml/.yml/.json`, not only paths under `payments/` or `auth/`.
- On `turn_end`, after the model's reply, it checks the reply text and the collected paths against `payments|auth|billing|secrets|credentials` and against risky commands (`drop table`, `rm -rf`, `chmod 777`, `disable auth`, `skip verification`). It writes the result to the log as `post_engine_policy_floor`.
- **Known gap: the floor is never enforced.** No tool call is blocked, the model is never switched, and nothing is redone.
- **Known gap: the floor check reads the model's reply text,** and the rule says it must not.
- Not verified: whether Pi 0.74.2's `edit` and `write` tool calls expose a file path.

## Switching
Rules:
- **Step up to A** when at least 2 of these appear: a failed command, failing tests, the same file edited 3 times, 3 turns without progress.
- **Step down to B** after 5 consecutive turns with none of those signals, and no protected path touched in the last 5 turns.
- **No discretionary switch** within 3 calls of the last switch, or when the stay-vs-switch estimate shows that switching costs more than staying over the next 3 calls. Floor-forced switches ignore both limits but still log the estimate.
- **Every switch is priced and logged before it happens.**

What the code does today:
- Routing runs once per prompt, in `before_agent_start`. In `auto` mode it switches to a "strong" model if the prompt is over 1,800 characters or mentions `architecture|race condition|deadlock|migration|security|auth|payment|schema`; otherwise to a "cheap" model. `/route cheap` and `/route strong` force one side.
- Before any switch it writes a `routing_decision` record with stay and switch estimates, then calls `pi.setModel`, then writes a `model_switch_outcome` record. **Implemented: each switch is logged with an estimate before it happens.**
- **Known gap: the step-up, step-down and no-switch rules are not implemented.** None of the four signals is detected. Routing does not happen per turn. Because the current rule reads the prompt text, ticket wording can move the model.
- **Known gap: the estimates do not use the policy's prices.** Tokens are estimated as characters / 4, output as 35% of input. Hard-coded rates are $3/$15 for names that look strong, $0.15/$0.60 for names that look cheap, and $1/$4 otherwise. Cache state is ignored, and the estimate covers one call, not the next 3.

## Limits
- Rule: cost ceiling of **$3.00 per task**. Once the running cost reaches it, no more discretionary step-ups; floors still apply.
  - **Known gap:** not implemented. The plugin does not track the running cost.
- Rule: latency target of **median 20 s per LLM call**. This is logged and reported only. By decision, the router does nothing about a miss.
  - **Known gap:** per-call latency is not logged yet.

## Reported cost
Rule: every cost figure is computed by `scripts/usage_summary.py` from the token counts in Pi's session logs, and shown two ways side by side:
- **actual spend:** tokens x actual prices, which are $0 on both routes;
- **reference spend:** tokens x reference prices, labelled "reference, not money saved".

If a call used a token category whose reference price is not given, its reference figure is n/a, not a guess.

- **Known gap.** The plugin's receipt reports `estimated_cost_saved_usd` from its hard-coded rates. Harbor's Pi agent takes `cost_usd` from Pi's own `usage.cost.total`, which uses `pi/models.json` placeholders (see above). Neither may appear in RESULTS.md.
- The per-task cost ceiling ($3.00) is unchanged in `policy.yaml`. Actual spend is $0, so if the ceiling is ever implemented it would need to say whether it counts reference spend.

## Sub-tasks
Rule: sub-tasks handed to a fresh context follow the same floors and allowed models.
- **Known gap:** the code has no sub-task handling.

## Off-switch and failures
Rule: `/route off` (or `ROUTER_ENABLED=0` at start) turns routing off and pins Pi to A. If the router errors, Pi falls back to A and the task continues.
- Implemented: `/route off` and `ROUTER_ENABLED=0` stop all routing. Each later prompt logs `bypass_off_switch`.
- **Known gap:** turning routing off leaves Pi on whatever model it is on; it does not pin A.
- **Known gap:** there is no error handling that falls back to A. A thrown error in a hook is not caught by the plugin.

## What is recorded
Rule: every decision is one JSONL record holding the engine's input and output, the rule that fired, the stay and switch estimates, the usage the provider reported, and the task outcome.

What the code writes to `ROUTER_TRACE_PATH` (default `/work/decisions.jsonl`):
- `session_start`
- `routing_decision`: from and to model, and stay/switch estimates
- `model_switch_outcome`
- `usage_record`: the model that produced the message, the raw provider usage, and the floor result
- `mode_change`

At `agent_end` it writes a receipt to `ROUTER_RECEIPT_PATH`.

- **Known gap:** the rule that fired, the engine's input text and the task outcome are not recorded.
