import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";
import { appendFileSync } from "node:fs";

export default function (pi: ExtensionAPI) {
  const log = (o: unknown) => {
    try {
      appendFileSync("/work/turns.jsonl", JSON.stringify(o) + "\n");
    } catch (err) {
      console.error("log failed", err);
    }
  };

  pi.on("session_start", async (_e, ctx) => {
    try {
      const avail = await ctx.modelRegistry.getAvailable();
      log({ ev: "models", available: avail.map((m: any) => `${m.provider}/${m.id}`) });
    } catch (err) {
      log({ ev: "models_error", err: String(err) });
    }
  });

  pi.on("before_provider_request", (event) => {
    log({ ev: "request", t: Date.now(), model: (event.payload as any).model });
  });

  pi.on("turn_end", async (event, ctx) => {
    log({ ev: "turn_end", t: Date.now(), turn: event.turnIndex,
          ctxModel: ctx.model?.id,
          msgModel: (event.message as any).model,
          usage: (event.message as any).usage });
  });

  pi.on("model_select", async (event) => {
    log({ ev: "model_select", from: event.previousModel?.id, to: event.model.id,
          provider: event.model.provider, source: event.source });
  });

  pi.registerTool({
    name: "switch_model",
    label: "Switch model",
    description: "Test only: switch the active model by id",
    parameters: Type.Object({ provider: Type.String(), id: Type.String() }),
    async execute(_id, params, _signal, _onUpdate, ctx) {
      const m = ctx.modelRegistry.find(params.provider, params.id);
      const ok = m ? await pi.setModel(m) : false;
      log({ ev: "switch_lookup", provider: params.provider, id: params.id, found: !!m, ok });
      return { content: [{ type: "text", text: ok ? "switched" : "failed" }], details: {} };
    },
  });
}