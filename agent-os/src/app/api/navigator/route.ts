import { run } from "@/lib/runner";
import { CLAUDE_MODEL } from "@/lib/config";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

// The Navigator — "tell me your problem, I'll tell you which tab solves it."
// Asks the local Claude CLI to match the problem against the tab catalog below;
// if Claude is unreachable it falls back to a keyword matcher so Mission
// Control always gives an answer.

interface TabInfo {
  href: string;
  title: string;
  use: string;
  keywords: string[];
}

const TABS: readonly TabInfo[] = [
  { href: "/claude", title: "Claude", use: "Strongest coding brain. Hard coding problems, real projects, full tool use.", keywords: ["code", "bug", "build app", "program", "debug", "refactor"] },
  { href: "/hermes", title: "Hermes", use: "The do-things agent: multi-step tasks, tool calls, research, briefings, Jarvis voice.", keywords: ["task", "research", "automate", "voice", "jarvis", "briefing", "organize"] },
  { href: "/room", title: "AI Agent Mastermind", use: "Group chat where each agent is a different model — ask the room, get multiple perspectives.", keywords: ["opinion", "perspectives", "brainstorm", "discuss", "compare models"] },
  { href: "/fusion", title: "Fusion", use: "One question answered by a blend of top models. Best single-box multi-model answer.", keywords: ["second opinion", "blend", "tough question"] },
  { href: "/sakana", title: "Sakana Fugu", use: "Model council: a panel answers, a judge picks the best. Cheaper than Fusion.", keywords: ["council", "judge", "panel", "vote"] },
  { href: "/loop", title: "Loop", use: "Define 'done', a builder works while Fusion adversarially verifies until it passes.", keywords: ["verify", "until done", "iterate", "quality gate"] },
  { href: "/pipeline", title: "Pipeline", use: "Drop an idea → agents plan, build, and self-check it → gallery.", keywords: ["idea", "prototype", "concept"] },
  { href: "/agent-kanban", title: "Agent Kanban", use: "Local Planner → Builder → Reviewer team works a live board, free on your machine.", keywords: ["board", "team", "local agents", "free build"] },
  { href: "/paperclip", title: "Paperclip", use: "Run a whole company of AI agents with an org chart.", keywords: ["company", "org", "employees", "delegate"] },
  { href: "/freeclaude", title: "Free Claude Code", use: "Code with AI for $0 on free cloud models.", keywords: ["free coding", "no subscription", "cheap"] },
  { href: "/video", title: "Video", use: "Render videos and AI avatar talking-heads.", keywords: ["video", "avatar", "render", "talking head"] },
  { href: "/openmontage", title: "OpenMontage", use: "Describe a scene → a short cinematic video.", keywords: ["cinematic", "scene", "montage", "film"] },
  { href: "/music", title: "Music", use: "Text prompt → a real song (Suno).", keywords: ["music", "song", "audio", "suno"] },
  { href: "/games", title: "Game Studio", use: "Describe a game → play it, free.", keywords: ["game", "play", "arcade"] },
  { href: "/thumbnails", title: "Thumbnails", use: "Upload a thumbnail + say what to improve → better YouTube thumbnails.", keywords: ["thumbnail", "youtube"] },
  { href: "/leads", title: "Leads", use: "Find real prospects + emails for outreach.", keywords: ["leads", "prospects", "outreach", "emails", "clients", "customers"] },
  { href: "/radar", title: "Radar", use: "24/7 AI-news watcher → today's biggest story + a ready-to-post hook.", keywords: ["news", "trends", "content ideas", "post"] },
  { href: "/seo", title: "SEO", use: "Generate + publish SEO content to your sites.", keywords: ["seo", "blog", "rank", "google", "article"] },
  { href: "/memory", title: "Memory", use: "Search everything you and your agents have ever discussed (Obsidian vault).", keywords: ["remember", "forgot", "notes", "vault", "search past"] },
  { href: "/journal", title: "Journal", use: "Daily entries, voice or text.", keywords: ["journal", "diary", "log my day"] },
  { href: "/goals", title: "Goals", use: "Set targets, tick them off, watch progress fill.", keywords: ["goals", "targets", "progress", "habits"] },
  { href: "/notebook", title: "Notebook", use: "Google NotebookLM — chat with your sources, make audio/video overviews.", keywords: ["sources", "documents", "study", "notebooklm", "summarize pdf"] },
  { href: "/opendesign", title: "Open Design", use: "Local-first design studio: prototypes, decks, images.", keywords: ["design", "deck", "slides", "mockup", "logo"] },
  { href: "/kanban", title: "Kanban", use: "A plain task board for your own work.", keywords: ["todo", "tasks", "board"] },
];

const MAX_PROBLEM_LEN = 2000;

interface Recommendation {
  href: string;
  title: string;
  reason: string;
}

function catalogText(): string {
  return TABS.map((t) => `${t.href} — ${t.title}: ${t.use}`).join("\n");
}

function findTab(href: string): TabInfo | undefined {
  return TABS.find((t) => t.href === href);
}

// Pull the first JSON object out of model output that may include prose/fences.
function extractJson(raw: string): unknown {
  const start = raw.indexOf("{");
  const end = raw.lastIndexOf("}");
  if (start === -1 || end <= start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}

function toRecommendation(value: unknown): Recommendation | null {
  if (typeof value !== "object" || value === null) return null;
  const v = value as Record<string, unknown>;
  const href = typeof v.href === "string" ? v.href : "";
  const tab = findTab(href);
  if (!tab) return null;
  const reason = typeof v.reason === "string" && v.reason ? v.reason : tab.use;
  return { href: tab.href, title: tab.title, reason: reason.slice(0, 400) };
}

async function askClaude(problem: string): Promise<Recommendation[] | null> {
  const prompt = [
    "You are the Agent OS Navigator. The user has a problem and you must pick which dashboard tab solves it.",
    "Here is the catalog of tabs:",
    "",
    catalogText(),
    "",
    `User's problem: """${problem}"""`,
    "",
    'Reply with ONLY this JSON, no other text: {"primary":{"href":"/tab","reason":"one short sentence why"},"alternatives":[{"href":"/tab","reason":"..."}]}',
    "Pick exactly one primary and 0-2 alternatives. Use only hrefs from the catalog. Reasons must be specific to the user's problem.",
  ].join("\n");

  const result = await run("claude", ["-p", "--model", CLAUDE_MODEL], {
    input: prompt,
    timeoutMs: 60_000,
  });
  if (!result.ok) return null;

  const parsed = extractJson(result.stdout);
  if (typeof parsed !== "object" || parsed === null) return null;
  const obj = parsed as Record<string, unknown>;

  const primary = toRecommendation(obj.primary);
  if (!primary) return null;
  const alternatives = Array.isArray(obj.alternatives)
    ? obj.alternatives.map(toRecommendation).filter((r): r is Recommendation => r !== null).slice(0, 2)
    : [];
  return [primary, ...alternatives.filter((a) => a.href !== primary.href)];
}

// Offline fallback: score tabs by keyword overlap so the box still answers.
function keywordMatch(problem: string): Recommendation[] {
  const text = problem.toLowerCase();
  const scored = TABS.map((tab) => ({
    tab,
    score: tab.keywords.reduce((sum, kw) => (text.includes(kw) ? sum + kw.length : sum), 0),
  })).filter((s) => s.score > 0);
  const ranked = [...scored].sort((a, b) => b.score - a.score).slice(0, 3);
  if (ranked.length === 0) {
    const hermes = findTab("/hermes");
    if (!hermes) return [];
    return [{ href: hermes.href, title: hermes.title, reason: "General problem-solver — Hermes can chat, use tools, and route you further." }];
  }
  return ranked.map(({ tab }) => ({ href: tab.href, title: tab.title, reason: tab.use }));
}

export async function POST(req: Request) {
  let problem = "";
  try {
    const body = (await req.json()) as { problem?: unknown };
    problem = typeof body.problem === "string" ? body.problem.trim() : "";
  } catch {
    return Response.json({ success: false, error: "Invalid JSON body." }, { status: 400 });
  }
  if (!problem) {
    return Response.json({ success: false, error: "Describe your problem first." }, { status: 400 });
  }
  if (problem.length > MAX_PROBLEM_LEN) {
    return Response.json({ success: false, error: `Keep it under ${MAX_PROBLEM_LEN} characters.` }, { status: 413 });
  }

  try {
    const fromClaude = await askClaude(problem);
    if (fromClaude && fromClaude.length > 0) {
      return Response.json({ success: true, data: { recommendations: fromClaude, source: "claude" } });
    }
  } catch {
    // fall through to keyword matcher
  }

  const fallback = keywordMatch(problem);
  return Response.json({ success: true, data: { recommendations: fallback, source: "keywords" } });
}
