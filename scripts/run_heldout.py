"""Run configs through Harbor on the HELDOUT.md ids (or one tuning task).

Prints the commands and exits unless --go is given. Every --go run calls the model APIs
(free routes, but rate-limited). Key values are never printed or written.

  python scripts/run_heldout.py --configs A B                      # dry run, held-out
  python scripts/run_heldout.py --configs B --tuning <org/task> --go

Held-out runs write to runs/<config>/ and traces/<config>/<task>/.
Tuning runs write to tuning/runs/<config>/ and tuning/traces/<config>/<task>/.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from pi_harbor_adapter import CONFIGS  # noqa: E402

HARBOR = Path(sys.executable).with_name("harbor.exe" if os.name == "nt" else "harbor")
KEYS = ("GEMINI_API_KEY", "OPENROUTER_API_KEY")  # the only model keys Harbor may see
# Other provider keys and settings are removed from Harbor's env, so Harbor cannot project them
# (e.g. GOOGLE_API_KEY would win over GEMINI_API_KEY; GOOGLE_APPLICATION_CREDENTIALS would be
# forwarded; *_API_BASE would turn the route into a custom endpoint).
STRIP = re.compile(r"^(ANTHROPIC|DEEPSEEK|OPENAI|GEMINI|GOOGLE|AZURE|XAI|MISTRAL|GROQ|OPENROUTER|VERTEX)_")


def heldout_ids() -> list[str]:
    text = (REPO / "HELDOUT.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\d+\.\s+(\S+?):\s+https://hub\.harborframework\.com/tasks/(\S+)$", text, re.M)
    if len(ids) != 5:
        sys.exit(f"expected 5 ids in HELDOUT.md, found {len(ids)}")
    return [path for _, path in ids]  # e.g. swe-rebench/copier-org__copier-2646


def clean_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in KEYS or not STRIP.match(k)}
    missing = [k for k in KEYS if not env.get(k)]
    if missing:
        sys.exit(f"not set: {', '.join(missing)}")  # names only, never values
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO), env.get("PYTHONPATH")]))
    return env


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="+", default=["A", "B"], choices=list(CONFIGS))
    ap.add_argument("--tuning", metavar="ORG/TASK", help="one non-held-out task; output goes to tuning/")
    ap.add_argument("--go", action="store_true", help="actually run (calls the model APIs)")
    args = ap.parse_args()

    if args.tuning:
        if args.tuning in heldout_ids():
            sys.exit("--tuning task is a held-out task")
        tasks, base = [args.tuning], REPO / "tuning"
    else:
        tasks, base = heldout_ids(), REPO

    env = clean_env() if args.go else None
    for cfg in args.configs:
        for task in tasks:
            short = task.split("/")[-1]
            jobs_dir = base / "runs" / cfg
            job_name = f"{cfg}__{short}"
            cmd = [str(HARBOR), "run", "-t", task, "-e", "docker",
                   "--agent-import-path", "pi_harbor_adapter:PiRoutedAgent",
                   "-m", CONFIGS[cfg]["model"], "--ak", f"route_config={cfg}",
                   "-k", "1", "-n", "1", "-o", str(jobs_dir), "--job-name", job_name, "-y"]
            print(" ".join(cmd))
            if not args.go:
                continue
            if (jobs_dir / job_name).exists():
                sys.exit(f"{jobs_dir / job_name} exists; refusing to overwrite")
            rc = subprocess.run(cmd, cwd=REPO, env=env).returncode
            traces = base / "traces" / cfg / short
            traces.mkdir(parents=True, exist_ok=True)
            for f in (jobs_dir / job_name).rglob("*"):
                # pi.txt holds Pi's auto_retry events (429s are retried and may not reach sessions).
                if f.is_file() and (f.name in ("decisions.jsonl", "receipt.json", "pi.txt")
                                    or f.parent.name == "sessions"):
                    shutil.copy2(f, traces / f.name)
            print(f"[{cfg} {short}] harbor exit code {rc}; traces in {traces}")


if __name__ == "__main__":
    main()
