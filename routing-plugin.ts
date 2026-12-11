import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { appendFileSync, mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

type RouteMode = "auto" | "cheap" | "strong" | "off";

interface CandidateEstimate {
  provider: string;
  modelId: string;
  estInputTokens: number;
  estOutputTokens: number;
  estCostUsd: number;
  estQualityScore: number;
}

interface PolicyFloorResult {
  enforced: boolean;
  reasons: string[];
  requiredMinTier: "cheap" | "standard" | "strong";
  recommendedModel?: { provider: string; id: string };
}

export default function (pi: ExtensionAPI) {
  const tracePath = process.env.ROUTER_TRACE_PATH || "/work/decisions.jsonl";
  const receiptPath = process.env.ROUTER_RECEIPT_PATH || "/work/receipt.json";

  const initialOff =
    process.env.ROUTER_ENABLED === "0" ||
    process.env.ROUTER_ENABLED?.toLowerCase() === "false";

  let mode: RouteMode = initialOff ? "off" : "auto";
  let baselineModel: { provider: string; id: string } | null = null;
  let activeModel: { provider: string; id: string } | null = null;
  let decisionCount = 0;
  let switchCount = 0;
  let totalUncachedInputTokens = 0;
  let totalCachedInputTokens = 0;
  let totalOutputTokens = 0;
  let totalEstCostSavedUsd = 0;
  let lastEngineAnswer = "";
  let touchedSensitivePaths: string[] = [];

  const ensureParentDir = (filePath: string) => {
    try {
      mkdirSync(dirname(filePath), { recursive: true });
    } catch {
      // Ignore if directory creation is not needed or restricted
    }
  };

  const writeJsonl = (record: Record<string, unknown>) => {
    ensureParentDir(tracePath);
    const line = JSON.stringify({ ts: new Date().toISOString(), ...record }) + "\n";
    appendFileSync(tracePath, line, "utf8");
  };

  const writeReceipt = (reason: string) => {
    ensureParentDir(receiptPath);
    const receipt = {
      generated_at: new Date().toISOString(),
      reason,
      mode,
      baseline_model: baselineModel,
      active_model: activeModel,
      decision_count: decisionCount,
      switch_count: switchCount,
      tokens: {
        uncached_input: totalUncachedInputTokens,
        cached_input: totalCachedInputTokens,
        output: totalOutputTokens,
      },
      estimated_cost_saved_usd: Number(totalEstCostSavedUsd.toFixed(6)),
      sensitive_paths_observed: Array.from(new Set(touchedSensitivePaths)),
    };
    writeFileSync(receiptPath, JSON.stringify(receipt, null, 2), "utf8");
    return receipt;
  };

  const estimateCandidate = (
    provider: string,
    id: string,
    promptChars: number
  ): CandidateEstimate => {
    const estInputTokens = Math.max(1, Math.ceil(promptChars / 4));
    const estOutputTokens = Math.max(64, Math.ceil(estInputTokens * 0.35));
    const lower = id.toLowerCase();
    const isStrong =
      lower.includes("opus") ||
      lower.includes("pro") ||
      lower.includes("sonnet") ||
      lower.includes("o3") ||
      lower.includes("gpt-5") ||
      lower.includes("gpt-6");
    const isCheap =
      lower.includes("flash") ||
      lower.includes("mini") ||
      lower.includes("nano") ||
      lower.includes("haiku") ||
      lower.includes(":free");

    const inputRatePerM = isCheap ? 0.15 : isStrong ? 3.0 : 1.0;
    const outputRatePerM = isCheap ? 0.6 : isStrong ? 15.0 : 4.0;
    const estCostUsd =
      (estInputTokens / 1_000_000) * inputRatePerM +
      (estOutputTokens / 1_000_000) * outputRatePerM;

    return {
      provider,
      modelId: id,
      estInputTokens,
      estOutputTokens,
      estCostUsd: Number(estCostUsd.toFixed(8)),
      estQualityScore: isStrong ? 0.92 : isCheap ? 0.72 : 0.82,
    };
  };

  const applyPostEngineFloors = (
    engineAnswer: string,
    ctx: any
  ): PolicyFloorResult => {
    const reasons: string[] = [];
    const combined = `${engineAnswer}\n${touchedSensitivePaths.join("\n")}`;

    if (/(^|[\s"'`./])(payments|auth|billing|secrets|credentials)([/\s"'`:]|$)/i.test(combined)) {
      reasons.push("sensitive_domain_floor_payments_or_auth");
    }
    if (/(drop\s+table|rm\s+-rf|chmod\s+777|disable[_\s-]?auth|skip[_\s-]?verification)/i.test(engineAnswer)) {
      reasons.push("high_risk_operation_floor");
    }

    const enforced = reasons.length > 0;
    const requiredMinTier: "cheap" | "standard" | "strong" = enforced
      ? "strong"
      : "cheap";

    let recommendedModel: { provider: string; id: string } | undefined;
    if (enforced && ctx?.modelRegistry?.getAvailable) {
      // Best-effort lookup of a stronger available model after engine answer
      // Actual switch occurs on the next turn/call if desired, never downgrading to cheap
      recommendedModel = baselineModel ?? undefined;
    }

    return {
      enforced,
      reasons,
      requiredMinTier,
      recommendedModel,
    };
  };

  const routeForPrompt = async (promptText: string, ctx: any) => {
    if (mode === "off") {
      decisionCount += 1;
      writeJsonl({
        type: "routing_decision",
        decision_id: decisionCount,
        action: "bypass_off_switch",
        mode,
        active_model: activeModel,
      });
      return;
    }

    const current = ctx?.model
      ? { provider: ctx.model.provider, id: ctx.model.id }
      : activeModel;

    if (!current) {
      return;
    }

    if (!baselineModel) {
      baselineModel = { ...current };
    }
    activeModel = { ...current };

    const available: any[] = ctx?.modelRegistry?.getAvailable
      ? await ctx.modelRegistry.getAvailable()
      : [];

    const stayEstimate = estimateCandidate(
      current.provider,
      current.id,
      promptText.length
    );

    let target = { ...current };
    let action: "stay" | "switch_cheap" | "switch_strong" = "stay";

    if (mode === "cheap") {
      const cheapCandidate = available.find((m) =>
        /flash|mini|nano|haiku|:free/i.test(String(m.id || ""))
      );
      if (cheapCandidate && cheapCandidate.id !== current.id) {
        target = { provider: cheapCandidate.provider, id: cheapCandidate.id };
        action = "switch_cheap";
      }
    } else if (mode === "strong") {
      const strongCandidate = available.find((m) =>
        /opus|sonnet|pro|gpt-5|gpt-6|o3/i.test(String(m.id || ""))
      );
      if (strongCandidate && strongCandidate.id !== current.id) {
        target = { provider: strongCandidate.provider, id: strongCandidate.id };
        action = "switch_strong";
      }
    } else {
      // "auto": simple heuristic based on prompt length and complexity markers
      const looksComplex =
        promptText.length > 1800 ||
        /(architecture|race condition|deadlock|migration|security|auth|payment|schema)/i.test(
          promptText
        );
      if (looksComplex) {
        const strongCandidate = available.find((m) =>
          /opus|sonnet|pro|gpt-5|gpt-6|o3/i.test(String(m.id || ""))
        );
        if (strongCandidate && strongCandidate.id !== current.id) {
          target = { provider: strongCandidate.provider, id: strongCandidate.id };
          action = "switch_strong";
        }
      } else {
        const cheapCandidate = available.find((m) =>
          /flash|mini|nano|haiku|:free/i.test(String(m.id || ""))
        );
        if (cheapCandidate && cheapCandidate.id !== current.id) {
          target = { provider: cheapCandidate.provider, id: cheapCandidate.id };
          action = "switch_cheap";
        }
      }
    }

    const switchEstimate = estimateCandidate(
      target.provider,
      target.id,
      promptText.length
    );

    decisionCount += 1;

    // Log pre-switch estimates BEFORE performing any switch
    writeJsonl({
      type: "routing_decision",
      decision_id: decisionCount,
      mode,
      action,
      from_model: current,
      to_model: target,
      pre_switch_estimates: {
        stay: stayEstimate,
        switch: switchEstimate,
        est_delta_cost_usd: Number(
          (switchEstimate.estCostUsd - stayEstimate.estCostUsd).toFixed(8)
        ),
      },
    });

    if (
      action !== "stay" &&
      ctx?.modelRegistry?.find &&
      typeof pi.setModel === "function"
    ) {
      const modelObj = ctx.modelRegistry.find(target.provider, target.id);
      if (modelObj) {
        const switched = await pi.setModel(modelObj);
        if (switched) {
          switchCount += 1;
          activeModel = { ...target };
          if (switchEstimate.estCostUsd < stayEstimate.estCostUsd) {
            totalEstCostSavedUsd +=
              stayEstimate.estCostUsd - switchEstimate.estCostUsd;
          }
        }
        writeJsonl({
          type: "model_switch_outcome",
          decision_id: decisionCount,
          to_model: target,
          found: true,
          switched: Boolean(switched),
        });
      }
    }
  };

  pi.on("session_start", async (_event, ctx) => {
    if (ctx?.model) {
      baselineModel = { provider: ctx.model.provider, id: ctx.model.id };
      activeModel = { provider: ctx.model.provider, id: ctx.model.id };
    }
    writeJsonl({
      type: "session_start",
      mode,
      baseline_model: baselineModel,
      active_model: activeModel,
    });
  });

  pi.on("before_agent_start", async (event, ctx) => {
    const promptText =
      typeof (event as any)?.prompt === "string"
        ? (event as any).prompt
        : JSON.stringify(event ?? "");
    await routeForPrompt(promptText, ctx);
  });

  pi.on("tool_call", async (event) => {
    const argsStr = JSON.stringify((event as any)?.input ?? {});
    const matches = argsStr.match(/[a-zA-Z0-9_./-]+\.(py|ts|tsx|js|sql|yaml|yml|json)/g);
    if (matches) {
      touchedSensitivePaths.push(...matches);
    }
  });

  pi.on("turn_end", async (event, ctx) => {
    const msg = (event as any)?.message ?? {};
    // Read msgModel (the model that actually produced the message) rather than ctxModel
    const msgModel = msg.model ?? ctx?.model?.id ?? null;
    const usage = msg.usage ?? {};

    const cachedTokens = Number(
      usage.cacheRead ?? usage.cache_read_input_tokens ?? usage.cached_tokens ?? 0
    );
    const totalInputTokens = Number(
      usage.input ?? usage.input_tokens ?? usage.prompt_tokens ?? 0
    );
    const uncachedTokens = Math.max(0, totalInputTokens - cachedTokens);
    const outputTokens = Number(
      usage.output ?? usage.output_tokens ?? usage.completion_tokens ?? 0
    );

    totalCachedInputTokens += cachedTokens;
    totalUncachedInputTokens += uncachedTokens;
    totalOutputTokens += outputTokens;

    if (typeof msg.content === "string") {
      lastEngineAnswer = msg.content;
    } else if (Array.isArray(msg.content)) {
      const textParts = msg.content
        .filter((p: any) => p?.type === "text" && typeof p?.text === "string")
        .map((p: any) => p.text);
      if (textParts.length > 0) {
        lastEngineAnswer = textParts.join("\n");
      }
    }

    // Apply policy floors AFTER the engine's answer
    const postFloor = applyPostEngineFloors(lastEngineAnswer, ctx);

    writeJsonl({
      type: "usage_record",
      turn_index: (event as any)?.turnIndex ?? null,
      msg_model: msgModel,
      ctx_model_observed: ctx?.model?.id ?? null,
      provider_reported_usage: {
        cached_input_tokens: cachedTokens,
        uncached_input_tokens: uncachedTokens,
        output_tokens: outputTokens,
        raw_usage: usage,
      },
      post_engine_policy_floor: postFloor,
    });
  });

  pi.on("agent_end", async () => {
    writeReceipt("agent_end");
  });

  pi.registerCommand("route", {
    description: "Inspect or control routing mode: status | auto | cheap | strong | off | receipt",
    async execute(args, ctx) {
      const arg = (args || "").trim().toLowerCase();
      if (!arg || arg === "status") {
        const msg = `Router mode=${mode}, active=${activeModel?.provider}/${activeModel?.id}, decisions=${decisionCount}, switches=${switchCount}`;
        ctx?.ui?.notify?.(msg, "info");
        return msg;
      }
      if (arg === "off") {
        mode = "off";
        writeJsonl({ type: "mode_change", mode: "off", source: "command:/route" });
        return "Router switched OFF; falling back to direct execution.";
      }
      if (arg === "auto" || arg === "cheap" || arg === "strong") {
        mode = arg;
        writeJsonl({ type: "mode_change", mode, source: "command:/route" });
        return `Router mode set to ${mode}.`;
      }
      if (arg === "receipt") {
        const receipt = writeReceipt("manual_command:/route receipt");
        return JSON.stringify(receipt);
      }
      return `Unknown /route subcommand "${args}". Use: status | auto | cheap | strong | off | receipt`;
    },
  });
}