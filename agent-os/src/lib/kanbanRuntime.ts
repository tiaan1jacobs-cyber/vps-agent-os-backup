// VPS-first runtime for Agent Kanban.
// The primary path is the VPS OmniRoute gateway; local Ollama on the VPS is a
// no-cost fallback when the routed provider is unavailable.
import { localChat } from "@/lib/localOllama";

const OMNI_CHAT = process.env.AGENT_KANBAN_OMNI_URL || "http://127.0.0.1:20128/v1/chat/completions";
const OMNI_MODEL = process.env.AGENT_KANBAN_MODEL || "openrouter/openai/gpt-oss-20b:free";
const LOCAL_MODEL = process.env.AGENT_KANBAN_LOCAL_MODEL || "qwen2.5-coder:3b";

interface ChatOpts { format?: "json"; temperature?: number; maxTokens?: number }

export function kanbanDefaultModel(): string {
  return OMNI_MODEL;
}

export async function kanbanChat(
  system: string,
  user: string,
  opts: ChatOpts = {},
): Promise<{ text: string; model: string }> {
  const body: Record<string, unknown> = {
    model: OMNI_MODEL,
    messages: [{ role: "system", content: system }, { role: "user", content: user }],
    stream: false,
    max_tokens: opts.maxTokens ?? 4096,
    temperature: opts.temperature ?? 0.4,
    reasoning_effort: "low",
  };
  if (opts.format === "json") body.response_format = { type: "json_object" };

  try {
    const response = await fetch(OMNI_CHAT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(120_000),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(`OmniRoute HTTP ${response.status}: ${JSON.stringify(data).slice(0, 240)}`);
    const text = String(data?.choices?.[0]?.message?.content || "").trim();
    if (!text) throw new Error("OmniRoute returned no content");
    return { text, model: String(data?.model || OMNI_MODEL) };
  } catch (omniError) {
    // Keep the VPS station usable during provider rate limits/outages. This is
    // explicitly reported in the model label; it is not a silent fake result.
    try {
      const text = await localChat(LOCAL_MODEL, system, user, {
        format: opts.format,
        temperature: opts.temperature,
      });
      return { text, model: `VPS Ollama · ${LOCAL_MODEL} (OmniRoute fallback)` };
    } catch (localError) {
      throw new Error(`VPS OmniRoute failed: ${String(omniError).slice(0, 160)}; VPS Ollama fallback failed: ${String(localError).slice(0, 160)}`);
    }
  }
}
