"""Harbor agent: Harbor's built-in Pi agent plus the routing plugin and pinned OpenRouter models.

Use with: harbor run --agent-import-path pi_harbor_adapter:PiRoutedAgent \
              -m <harbor_model> --ak route_config=<A|B|Best> ...

Pi runs inside the task's Docker container (Harbor's environment). Only OPENROUTER_API_KEY
is passed in: Harbor's openrouter provider projects only that key.
"""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from typing import Any

from harbor.agents.installed.pi import Pi, PiOptions
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

REPO = Path(__file__).resolve().parent
PLUGIN = REPO / "routing-plugin.ts"
MODELS_JSON = REPO / "pi" / "models.json"
POLICY = REPO / "policy.yaml"

PI_VERSION = "0.74.2"
REMOTE_DIR = PurePosixPath("/tmp/pi-routed-agent")  # becomes PI_CODING_AGENT_DIR
REMOTE_PLUGIN = REMOTE_DIR / "extensions" / "routing-plugin.ts"  # auto-discovered by Pi
REMOTE_MODELS = REMOTE_DIR / "models.json"
REMOTE_POLICY = REMOTE_DIR / "policy.yaml"

# Mirrors policy.yaml `configs` and `models`. Kept here so the adapter needs no YAML parser.
CONFIGS: dict[str, dict[str, Any]] = {
    "A": {"model": "openrouter/anthropic/claude-sonnet-5", "router": False},
    "B": {"model": "openrouter/deepseek/deepseek-v4.1-flash", "router": False},
    "Best": {"model": "openrouter/deepseek/deepseek-v4.1-flash", "router": True},
}


class PiRoutedOptions(PiOptions):
    # Harbor >=0.28 validates --ak keys against options_model (extra="forbid") in preflight,
    # before __init__ runs. No Cli(...) marker, so it is never passed to Pi's command line.
    route_config: str | None = None


class PiRoutedAgent(Pi):
    options_model = PiRoutedOptions

    def __init__(self, *args: Any, route_config: str | None = None, **kwargs: Any) -> None:
        if route_config not in CONFIGS:
            raise ValueError(f"route_config must be one of {list(CONFIGS)}, got {route_config!r}")
        if route_config == "Best":
            raise NotImplementedError("Best needs the plugin rewrite; see POLICY.md known gaps")
        kwargs.setdefault("version", PI_VERSION)
        super().__init__(*args, **kwargs)
        self.route_config = route_config
        expected = CONFIGS[route_config]["model"]
        if self.model_name != expected:
            raise ValueError(f"config {route_config} is pinned to {expected}, got -m {self.model_name}")
        for f in (PLUGIN, MODELS_JSON, POLICY):
            if not f.is_file():
                raise FileNotFoundError(f"required file missing: {f}")

    @staticmethod
    def name() -> str:
        return "pi-routed"

    def _route_env(self) -> dict[str, str]:
        return {
            "PI_CODING_AGENT_DIR": REMOTE_DIR.as_posix(),
            "ROUTER_ENABLED": "1" if CONFIGS[self.route_config]["router"] else "0",
            "ROUTER_POLICY_PATH": REMOTE_POLICY.as_posix(),
            "ROUTER_TRACE_PATH": (self.environment_logs_dir / "decisions.jsonl").as_posix(),
            "ROUTER_RECEIPT_PATH": (self.environment_logs_dir / "receipt.json").as_posix(),
        }

    async def exec_as_agent(self, environment: BaseEnvironment, command: str,
                            env: dict[str, str] | None = None, cwd: str | None = None,
                            timeout_sec: int | None = None) -> Any:
        merged = {**self._route_env(), **(env or {})}
        return await super().exec_as_agent(environment, command, env=merged, cwd=cwd,
                                           timeout_sec=timeout_sec)

    async def install(self, environment: BaseEnvironment) -> None:
        await super().install(environment)
        await self.exec_as_agent(environment, f"mkdir -p {REMOTE_PLUGIN.parent} && chmod 700 {REMOTE_DIR}")
        for local, remote in ((PLUGIN, REMOTE_PLUGIN), (MODELS_JSON, REMOTE_MODELS), (POLICY, REMOTE_POLICY)):
            await self._upload_config_text(environment, content=local.read_text(encoding="utf-8"),
                                           remote_path=remote.as_posix(), filename=local.name)
        check = await self.exec_as_agent(
            environment, f"test -s {REMOTE_PLUGIN} && test -s {REMOTE_MODELS} && test -s {REMOTE_POLICY} && echo ok")
        if "ok" not in (check.stdout or ""):
            raise RuntimeError("plugin, models.json or policy.yaml not present in the container after upload")

    def populate_context_post_run(self, context: AgentContext) -> None:
        super().populate_context_post_run(context)
        # Fail loudly if Pi ran any model other than the pinned one, or the plugin did not load.
        expected = CONFIGS[self.route_config]["model"].split("/", 1)[1]
        seen: set[tuple[str, str]] = set()
        for f in (self.logs_dir / self._SESSIONS_DIRECTORY).glob("*.jsonl"):
            for line in f.read_text(encoding="utf-8").splitlines():
                try:
                    msg = json.loads(line).get("message") or {}
                except json.JSONDecodeError:
                    continue
                if msg.get("role") == "assistant":
                    seen.add((msg.get("provider"), msg.get("model")))
        if not seen:
            raise RuntimeError("no assistant messages in Pi session logs")
        if seen != {("openrouter", expected)}:
            raise RuntimeError(f"expected only openrouter/{expected}, saw {sorted(seen)}")
        trace = self.logs_dir / "decisions.jsonl"
        if not trace.is_file() or '"session_start"' not in trace.read_text(encoding="utf-8"):
            raise RuntimeError("routing plugin did not load: no session_start in decisions.jsonl")
