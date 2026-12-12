# Routed Harness: a model router plugin for Pi

A Pi plugin that decides, call by call, which model handles the next piece of work, and a Harbor setup that compares it on held-out SWE-rebench tasks against two pinned baselines. The router has a readable policy, logs every decision as one JSONL record, and can be switched off.

## Platform and environment
- Pi coding agent (`@earendil-works/pi-coding-agent`): `0.74.2`
- Harbor: `0.28.0`
- Agent adapter: `pi_harbor_adapter:PiRoutedAgent` (in `pi_harbor_adapter.py`)
- Node inside the task container: 22.24.0, installed from a pinned tarball with its checksum verified
- Host: Windows, Python venv, Docker

## Model pool (checked 2026-12-12)
| Role | Model | Route | Reference price per 1M tokens (in / out) |
|---|---|---|---|
| A (strongest) | `gemini-4-hydrogen` | Google direct, `GEMINI_API_KEY` | $1.50 / $7.50 |
| B (cheapest) | `nvidia/nemotron-3-ultra-550b-a55b:free` | OpenRouter, `OPENROUTER_API_KEY` | $0.50 / $2.20 (the free endpoint bills $0) |

Actual spend is $0. Every cost figure in this repo is a reference cost: tokens times the published reference price. It is an estimate of what the tokens would have cost, not money saved. Prices are in `policy.yaml`; missing prices are `null` / n/a.

## Configurations
- **A:** Pi pinned to model A, router off.
- **B:** Pi pinned to model B, router off.
- **Best:** Pi with the routing plugin. It starts on B and steps up to A on a protected-path edit or when two session signals fire. [VERIFY: Best is merged to main and its offline tests pass]

## Install and run
```
python -m venv env11
env11\Scripts\activate
pip install harbor==0.28.0
```
Set the keys in the shell. Never write them to a file or commit them:
```
$env:GEMINI_API_KEY = (Get-Clipboard).Trim()
$env:OPENROUTER_API_KEY = (Get-Clipboard).Trim()
```
Install the plugin: for Harbor runs this is automatic. The adapter uploads `routing-plugin.ts`, `policy.yaml` and `pi/models.json` into the task container and installs Pi 0.74.2 there. [VERIFY: build the offline install cache with <command> before the first run; the cache/ folder is gitignored]

Run a configuration on the held-out ids:
```
env11\Scripts\python.exe scripts/run_heldout.py --configs A B Best --go
```
Without `--go` the script only prints the Harbor commands. Add `--tuning <org/task>` for a tuning run (output goes to `tuning/`, never to RESULTS.md).

## How routing works (short)
1. An engine looks at session signals (failed command, failing tests, the same file edited three times, turns without progress) and tool-call paths, and proposes A or B. It never reads the task text.
2. The policy (`policy.yaml`, described in `POLICY.md`) decides. Floors apply after the engine answers and can only raise the model: an edit under `payments/` or `auth/` is blocked while on B, the router switches to A, and A redoes it.
3. Before a discretionary switch, the plugin logs the stay and switch cost estimates. After each call it logs the usage the provider reported.
4. Pi 0.74.2 fixes the model when a run starts, so a per-call router provider picks the model for each call (see `DESIGN.md`).
5. `/route` explains the latest decisions in plain words, and one command turns routing off and pins model A. [VERIFY: command name and behaviour]

## What is in the repo
| Path | What it is |
|---|---|
| `routing-plugin.ts` | The Pi plugin |
| `pi_harbor_adapter.py` | Harbor adapter (installs Pi, uploads the plugin, handles keys) |
| `policy.yaml`, `POLICY.md` | The policy file and its plain-language description |
| `pi/models.json` | Pi model entries for A and B |
| `scripts/run_heldout.py` | Runs configurations on the ids in `HELDOUT.md` |
| `scripts/usage_summary.py` | Computes calls, errors, actual and reference spend from the run files |
| `HELDOUT.md` | The held-out task ids, unchanged from the program team |
| `runs/`, `traces/` | Harbor output and decision records for the held-out runs |
| `RESULTS.md` | One table, generated from `runs/` and `traces/` |
| `PREDICTIONS.md`, `FAILURES.md` | Failure predictions (committed before any run) and failures seen |
| `CLAIMS.md`, `KNOWN_GAPS.md`, `DESIGN.md`, `MEMO.md` | Claims with evidence, gaps, design, and the memo |
| `runs_failed/` | Invalid and tuning runs kept as evidence; not in RESULTS.md |
| `interim/` | The interim world and evidence |

## Credits
[VERIFY: list any code you forked, for example pi-jev-router (MIT), with the files and parts you took. Mark which parts are your own. If you forked nothing, say so.]
Own work: routing plugin, policy, adapter, run and summary scripts, tests.

## Known gaps
See `KNOWN_GAPS.md`. The main ones: free-tier request limits (Hydrogen 5 requests/min, OpenRouter free models 50/day) limited how many runs completed, and sub-task routing and a second engine are not built.