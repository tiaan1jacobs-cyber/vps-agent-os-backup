"use client";

import { useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { Compass, ArrowUpRight, Loader2 } from "lucide-react";

interface Recommendation {
  href: string;
  title: string;
  reason: string;
}

interface NavigatorResponse {
  success: boolean;
  data?: { recommendations: Recommendation[]; source: "claude" | "keywords" };
  error?: string;
}

export default function Navigator() {
  const [problem, setProblem] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Recommendation[]>([]);
  const [source, setSource] = useState<"claude" | "keywords" | null>(null);

  async function ask() {
    const trimmed = problem.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setError(null);
    setResults([]);
    try {
      const res = await fetch("/api/navigator", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ problem: trimmed }),
      });
      const json = (await res.json()) as NavigatorResponse;
      if (!json.success || !json.data) {
        setError(json.error ?? "Something went wrong — try again.");
        return;
      }
      setResults(json.data.recommendations);
      setSource(json.data.source);
    } catch {
      setError("Couldn't reach the Navigator. Is the dashboard still running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="surface-card relative overflow-hidden">
      <div
        className="pointer-events-none absolute -top-20 -right-16 w-56 h-56 rounded-full blur-3xl opacity-10"
        style={{ background: "#a855f7" }}
      />
      <div className="relative flex items-start gap-3 mb-4">
        <div
          className="grid place-items-center w-10 h-10 rounded-md shrink-0"
          style={{ background: "#a855f71a", color: "#a855f7", border: "1px solid #a855f730", boxShadow: "0 0 18px -10px #a855f7" }}
        >
          <Compass size={20} />
        </div>
        <div>
          <h3 className="action-title">Where do I go?</h3>
          <p className="mt-1 action-desc">
            Describe your problem — the Navigator picks the right tab for it and takes you there.
          </p>
        </div>
      </div>

      <div className="relative flex flex-col sm:flex-row gap-3">
        <textarea
          value={problem}
          onChange={(e) => setProblem(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void ask();
            }
          }}
          placeholder='e.g. "I need a video for my product launch" or "my code keeps crashing"'
          rows={2}
          className="flex-1 resize-none rounded-md px-4 py-3 text-sm outline-none"
          style={{
            background: "var(--bg-mid)",
            border: "1px solid var(--line-soft)",
            color: "var(--cream)",
          }}
        />
        <button
          onClick={() => void ask()}
          disabled={loading || !problem.trim()}
          className="shrink-0 rounded-md px-5 py-3 text-sm font-semibold transition disabled:opacity-40 disabled:cursor-not-allowed self-stretch sm:self-auto"
          style={{ background: "#a855f71a", color: "#a855f7", border: "1px solid #a855f730" }}
        >
          {loading ? (
            <span className="inline-flex items-center gap-2">
              <Loader2 size={14} className="animate-spin" /> Thinking…
            </span>
          ) : (
            "Ask"
          )}
        </button>
      </div>

      {error && (
        <p className="relative mt-3 text-sm" style={{ color: "#f87171" }}>
          {error}
        </p>
      )}

      {results.length > 0 && (
        <div className="relative mt-5 space-y-3">
          {results.map((r, i) => (
            <motion.div
              key={r.href}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.25, delay: i * 0.08 }}
            >
              <Link
                href={r.href}
                className="group flex items-center justify-between gap-4 rounded-md px-4 py-3 transition"
                style={{
                  background: i === 0 ? "#a855f712" : "var(--bg-mid)",
                  border: i === 0 ? "1px solid #a855f740" : "1px solid var(--line-soft)",
                }}
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold" style={{ color: "var(--cream)" }}>
                      {r.title}
                    </span>
                    {i === 0 && (
                      <span
                        className="text-[10px] uppercase tracking-widest rounded px-1.5 py-0.5"
                        style={{ background: "#a855f71a", color: "#a855f7" }}
                      >
                        Best fit
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 text-xs" style={{ color: "var(--cream-dim)" }}>
                    {r.reason}
                  </p>
                </div>
                <ArrowUpRight
                  size={16}
                  className="shrink-0 opacity-50 group-hover:opacity-100 transition"
                  style={{ color: "var(--cream-dim)" }}
                />
              </Link>
            </motion.div>
          ))}
          {source === "keywords" && (
            <p className="text-[11px]" style={{ color: "var(--cream-mute)" }}>
              Claude was unreachable, so this match came from keywords — start the Claude tab for smarter routing.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
