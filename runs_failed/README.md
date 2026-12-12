# runs_failed: not part of RESULTS.md

Invalid or tuning runs, kept as evidence. None of these is a valid result for RESULTS.md.
Folders named *_traces_* hold the matching decision traces.

## Held-out ids, invalid
- A_attempt1_402: config A with an earlier model pair (Sonnet 5 via OpenRouter). Every call failed with HTTP 402 (account had no credit), so no model ran. Rewards of 0.0 are not real results.
- A_attempt3_setup_timeout: config A on held-out ids; the run recorded an exception during agent setup and no valid reward or token counts.

## Tuning runs on spulec__freezegun-582 (not a held-out id)
- B_tuning_deepseek: earlier smoke test with a DeepSeek B model; the task passed. Not the final pool.
- A_tuning_nvm_clone, A_tuning_setup_timeout, A_tuning_try3 to try7: attempts to run config A. They failed in agent setup (nvm's git clone from GitHub dropped, or Harbor's setup timeout), before any model call. The exact exception for each is in its result.json.
- A_tuning_429_ratelimit: Pi and Hydrogen ran, then Google's free tier returned 429 (5 requests/min per model); Pi's retries gave up. The first call and its tool result are in the session log. This is the evidence for the throttle.