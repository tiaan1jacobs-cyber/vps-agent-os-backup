import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { hermesHome } from "@/lib/config";
import { roomContext } from "@/lib/agentRoom";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 120;

function readEnvKey(name: string): string | null {
  const home = hermesHome();
  let active = "business";
  try {
    const marker = path.join(home, "active_profile");
    if (existsSync(marker)) active = readFileSync(marker, "utf8").trim() || active;
  } catch {}
  const profiles = name === "HF_TOKEN" ? ["personal", active] : [active];
  const files = profiles.flatMap((profile) => [path.join(home, "profiles", profile, ".env")]);
  for (const file of files) {
    if (!existsSync(file)) continue;
    try {
      const line = readFileSync(file, "utf8").split("\n").find((x) => x.startsWith(name + "="));
      if (line) {
        const value = line.slice(name.length + 1).replace(/^["']|["']$/g, "").trim();
        if (value) return value;
      }
    } catch {}
  }
  return process.env[name]?.trim() || null;
}

export async function POST(req: Request) {
  const body = await req.json().catch(() => ({}));
  const prompt = String(body.prompt || "").trim();
  if (!prompt) return Response.json({ text: "", error: "empty prompt" }, { status: 400 });
  const key = readEnvKey("HF_TOKEN");
  if (!key) return Response.json({ text: "", error: "HF_TOKEN is not configured for the active Hermes profile." }, { status: 503 });

  const history = Array.isArray(body.history)
    ? body.history.filter((x: { role?: unknown; text?: unknown }) => x && (x.role === "user" || x.role === "assistant") && typeof x.text === "string").slice(-24)
    : [];
  let context = "";
  try { context = (await roomContext(prompt)).text; } catch {}
  const system = [
    "You are Inkling, Thinking Machines Lab's open-weights multimodal model, accessed through Hugging Face Inference Providers.",
    "You are a station inside the user's VPS Agent OS. Be practical, concise, and honest about uncertainty.",
    "The canonical shared system brain is the user's Obsidian vault on the VPS. Use the supplied vault context when relevant.",
    context ? `SHARED VPS VAULT CONTEXT:\n${context}` : "",
  ].filter(Boolean).join("\n\n");
  const messages = [{ role: "system", content: system }, ...history.map((x: { role: "user" | "assistant"; text: string }) => ({ role: x.role, content: x.text })), { role: "user", content: prompt }];

  const response = await fetch("https://router.huggingface.co/v1/chat/completions", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({ model: "thinkingmachines/Inkling", messages, max_tokens: 4096, temperature: 0.55, reasoning_effort: "low" }),
    signal: AbortSignal.timeout(115000),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data?.error?.message || data?.error || `HTTP ${response.status}`;
    return Response.json({ text: `Hugging Face Inkling error: ${String(detail).slice(0, 300)}`, error: String(detail) }, { status: response.status });
  }
  const message = data?.choices?.[0]?.message;
  const text = String(message?.content || "").trim();
  return Response.json({ text: text || "Inkling returned no final answer. Try again with a shorter prompt." });
}
