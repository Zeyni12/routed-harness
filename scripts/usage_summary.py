"""Per-call usage and cost from Pi session logs in a traces/ folder.

Pi 0.74.2 does not keep OpenRouter's billed cost; it keeps token counts. Cost here is
tokens x policy.yaml prices and every figure is labelled "computed from reported tokens".

  python scripts/usage_summary.py tuning/traces/B/<task>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
LABEL = "computed from reported tokens"


def prices() -> dict[str, dict[str, float]]:
    policy = yaml.safe_load((REPO / "policy.yaml").read_text(encoding="utf-8"))
    return {m["id"]: m["prices_usd_per_mtok"] for m in policy["models"].values()}


def main(folder: str) -> None:
    table = prices()
    total = 0.0
    n = 0
    print("call  model  input  output  cache_read  cache_write  cost_usd")
    for f in sorted(Path(folder).glob("*.jsonl")):
        if f.name == "decisions.jsonl":
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                msg = json.loads(line).get("message") or {}
            except json.JSONDecodeError:
                continue
            u = msg.get("usage")
            if msg.get("role") != "assistant" or not u:
                continue
            p = table.get(msg.get("model"))
            if p is None:
                sys.exit(f"model {msg.get('model')!r} not in policy.yaml")
            cost = (u.get("input", 0) * p["input"] + u.get("output", 0) * p["output"]
                    + u.get("cacheRead", 0) * p["cache_read"] + u.get("cacheWrite", 0) * p["cache_write"]) / 1e6
            n += 1
            total += cost
            print(f"{n}  {msg.get('model')}  {u.get('input', 0)}  {u.get('output', 0)}  "
                  f"{u.get('cacheRead', 0)}  {u.get('cacheWrite', 0)}  {cost:.6f} ({LABEL})")
    print(f"calls={n} total_cost_usd={total:.6f} ({LABEL})")


if __name__ == "__main__":
    main(sys.argv[1])
