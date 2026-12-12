# Known gaps

- Free-tier limits blocked a full evaluation: Hydrogen allows 5 requests/min and OpenRouter `:free` models allow 50 requests/day (checked 2026-12-12). RESULTS.md lists exactly which ids and configurations completed.
- Sub-task routing (a fresh context with a written spec) is not implemented.
- Only one engine (rule-based, no LLM) is implemented; a second swappable engine is not built.
- Floors read only edit/write paths. Bash commands that write to payments/ or auth/ are logged (floor_observed) but not blocked.
- The $3.00 cost ceiling is reported, not enforced (actual spend is $0).
- Task outcome is not written into the decision traces.
- Pi 0.74.2 fixes the model at run start, so setModel alone takes effect only on the next run; mid-task switching relies on the per-call router provider.
- Gemini thinking tokens are folded into output tokens by Pi; no separate thinking count is available.
- Reference prices are missing for A cache write and B cache read/write (null / n/a). Pi's own cost figures are placeholders and are not used in RESULTS.md.
- Harbor's Pi install was replaced by a pinned Node 22.24.0 tarball install, because nvm's git clone was unreliable on this network. Harbor's MCP and max_turns version checks are skipped.
- Invalid runs (credit error, setup timeouts, rate-limit errors) are kept under runs_failed/ and are not part of RESULTS.md.