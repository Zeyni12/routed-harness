"""Per-call usage, spend and errors from Pi session logs in a traces/ folder.

Both routes are free, so every figure is shown twice, side by side:
  actual_usd     = reported tokens x policy.yaml actual_prices_usd_per_mtok (0 on free routes)
  reference_usd  = reported tokens x policy.yaml reference_prices_usd_per_mtok
Reference spend is what the same tokens would cost at a paid price. It is not money saved.
If a call used a token category whose reference price is null (not given), its reference
figure is printed as n/a rather than guessed.

Errors: every assistant message with stopReason "error" is counted, and HTTP 429 and 413 are
counted from its errorMessage (503 too). Pi keeps retried errors in the session log. If pi.txt is in the
folder, Pi's auto_retry_start events are counted too, as a cross-check.

  python scripts/usage_summary.py tuning/traces/B/<task>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
REF_LABEL = "reference, not money saved"
TOKEN_FIELDS = (("input", "input"), ("output", "output"), ("cacheRead", "cache_read"),
                ("cacheWrite", "cache_write"))
HTTP_429 = re.compile(r"\b429\b|too many requests|rate.?limit", re.I)
HTTP_413 = re.compile(r"\b413\b|payload too large|request entity too large", re.I)
HTTP_503 = re.compile(r"\b503\b|service.?unavailable", re.I)


def price_tables() -> dict[str, dict[str, dict[str, float | None]]]:
    policy = yaml.safe_load((REPO / "policy.yaml").read_text(encoding="utf-8"))
    return {m["id"]: {"actual": m["actual_prices_usd_per_mtok"],
                      "reference": m["reference_prices_usd_per_mtok"]}
            for m in policy["models"].values()}


def spend(usage: dict, prices: dict[str, float | None]) -> float | None:
    """Tokens x prices in USD; None if a used token category has no price."""
    total = 0.0
    for usage_key, price_key in TOKEN_FIELDS:
        tokens = usage.get(usage_key, 0) or 0
        price = prices.get(price_key)
        if tokens and price is None:
            return None
        total += tokens * (price or 0)
    return total / 1e6


def fmt(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.6f}"


def main(folder: str) -> None:
    tables = price_tables()
    n = n_err = n_429 = n_413 = n_503 = 0
    actual_total = 0.0
    ref_total: float | None = 0.0
    print(f"call  model  stop  input  output  cache_read  cache_write  actual_usd  reference_usd ({REF_LABEL})")
    for f in sorted(Path(folder).glob("*.jsonl")):
        if f.name == "decisions.jsonl":
            continue
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                msg = json.loads(line).get("message") or {}
            except json.JSONDecodeError:
                continue
            if msg.get("role") != "assistant":
                continue
            model = msg.get("model")
            if model not in tables:
                sys.exit(f"model {model!r} not in policy.yaml")
            n += 1
            u = msg.get("usage") or {}
            stop = msg.get("stopReason")
            if stop == "error":
                n_err += 1
                err = msg.get("errorMessage") or ""
                n_429 += bool(HTTP_429.search(err))
                n_413 += bool(HTTP_413.search(err))
                n_503 += bool(HTTP_503.search(err))
            a = spend(u, tables[model]["actual"])
            r = spend(u, tables[model]["reference"])
            actual_total += a or 0.0
            ref_total = None if (ref_total is None or r is None) else ref_total + r
            print(f"{n}  {model}  {stop}  {u.get('input', 0)}  {u.get('output', 0)}  "
                  f"{u.get('cacheRead', 0)}  {u.get('cacheWrite', 0)}  "
                  f"actual={fmt(a)}  reference={fmt(r)} ({REF_LABEL})")
    print(f"calls={n} errors={n_err} http_429={n_429} http_413={n_413} http_503={n_503} (from session logs)")
    pi_txt = Path(folder) / "pi.txt"
    if pi_txt.is_file():
        retries = r429 = r413 = r503 = 0
        for line in pi_txt.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(ev, dict) and ev.get("type") == "auto_retry_start":
                retries += 1
                err = ev.get("errorMessage") or ""
                r429 += bool(HTTP_429.search(err))
                r413 += bool(HTTP_413.search(err))
                r503 += bool(HTTP_503.search(err))
        print(f"auto_retries={retries} retry_429={r429} retry_413={r413} retry_503={r503} (from pi.txt)")
    else:
        print("auto_retries=n/a (no pi.txt in folder)")
    print(f"total actual_usd={actual_total:.6f}  total reference_usd={fmt(ref_total)} ({REF_LABEL})")


if __name__ == "__main__":
    main(sys.argv[1])
