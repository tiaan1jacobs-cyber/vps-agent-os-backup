"use client";

import { useEffect, useMemo, useState } from "react";
import { ExternalLink, History, LayoutDashboard, ListChecks, MessageSquare, Network, RefreshCw, ShieldCheck, Workflow } from "lucide-react";
import UnifiedChat from "./UnifiedChat";

type DaveTab = "chat" | "dashboard" | "approvals" | "queue" | "history" | "flow" | "system";

const TABS: { key: DaveTab; label: string; icon: React.ReactNode; path: string }[] = [
  { key: "chat", label: "Talk to Dave", icon: <MessageSquare size={14} />, path: "/talk" },
  { key: "dashboard", label: "Marketing OS", icon: <LayoutDashboard size={14} />, path: "/" },
  { key: "approvals", label: "Approvals", icon: <ListChecks size={14} />, path: "/approvals" },
  { key: "queue", label: "Queue & Schedule", icon: <RefreshCw size={14} />, path: "/queue" },
  { key: "history", label: "Publish History", icon: <History size={14} />, path: "/history" },
  { key: "flow", label: "Live Pipeline", icon: <Workflow size={14} />, path: "/agents" },
  { key: "system", label: "System", icon: <Network size={14} />, path: "/system" },
];

export default function DaveWorkspace() {
  // Open Dave on the actual worker pipeline so the OS shows the operating system first.
  const [tab, setTab] = useState<DaveTab>("flow");
  const [host, setHost] = useState("100.66.201.125");

  useEffect(() => {
    if (window.location.hostname) setHost(window.location.hostname);
  }, []);

  const daveBase = useMemo(() => `http://${host}:5173`, [host]);
  const active = TABS.find((item) => item.key === tab) ?? TABS[0];

  return (
    <div className="space-y-5">
      <section className="panel p-5 md:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="text-[10px] uppercase tracking-[0.25em]" style={{ color: "#f0a868" }}>
              Dave · Truly Group Marketing
            </div>
            <h2 className="text-2xl md:text-3xl mt-1 tracking-tight" style={{ color: "var(--cream)" }}>
              VPS Marketing Control Room
            </h2>
            <p className="text-[12px] mt-2 max-w-3xl" style={{ color: "var(--cream-mute)" }}>
              Dave operates from <code>/opt/Dave-Marketing-OS</code> through the business Hermes profile. Review content, media, approvals and publishing status here without switching systems.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-wider">
            <span className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1" style={{ color: "#34d399", borderColor: "#34d39955", background: "#34d39912" }}>
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" /> VPS connected
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1" style={{ color: "#60a5fa", borderColor: "#60a5fa55", background: "#60a5fa12" }}>
              business Hermes
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1" style={{ color: "#f0a868", borderColor: "#f0a86855", background: "#f0a86812" }}>
              <ShieldCheck size={12} /> live approval gate
            </span>
          </div>
        </div>
      </section>

      <div className="flex gap-2 overflow-x-auto pb-1">
        {TABS.map((item) => {
          const selected = item.key === tab;
          return (
            <button
              key={item.key}
              onClick={() => setTab(item.key)}
              className="flex shrink-0 items-center gap-2 rounded-full border px-3 py-1.5 text-[12px] transition"
              style={{
                background: selected ? "rgba(240,168,104,0.16)" : "transparent",
                borderColor: selected ? "#f0a868" : "var(--panel-border)",
                color: selected ? "var(--fg)" : "var(--fg-dim)",
              }}
            >
              {item.icon}{item.label}
            </button>
          );
        })}
      </div>

      {tab === "chat" ? (
        <section className="panel overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--panel-border)] px-5 py-3">
            <div>
              <div className="text-sm font-medium" style={{ color: "#f0a868" }}>Talk to Dave</div>
              <div className="text-[11px]" style={{ color: "var(--fg-dimmer)" }}>Business Hermes · VPS project context locked to Dave</div>
            </div>
            <a className="text-[11px] inline-flex items-center gap-1" style={{ color: "#f0a868" }} href="http://100.66.201.125:9120/" target="_blank" rel="noreferrer">
              Open business Hermes <ExternalLink size={12} />
            </a>
          </div>
          <UnifiedChat defaultAgent="hermes" showAgentSwitcher={false} initialHermesProfile="business" lockHermesProfile height="min(68vh, 760px)" />
        </section>
      ) : (
        <section className="panel overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--panel-border)] px-5 py-3">
            <div>
              <div className="text-sm font-medium" style={{ color: "#f0a868" }}>{active.label}</div>
              <div className="text-[11px]" style={{ color: "var(--fg-dimmer)" }}>{daveBase}{active.path}</div>
            </div>
            <a className="text-[11px] inline-flex items-center gap-1" style={{ color: "#f0a868" }} href={`${daveBase}${active.path}`} target="_blank" rel="noreferrer">
              Open full page <ExternalLink size={12} />
            </a>
          </div>
          <iframe
            key={`${active.key}-${daveBase}`}
            src={`${daveBase}${active.path}`}
            title={`Dave ${active.label}`}
            className="block h-[78vh] min-h-[680px] w-full border-0 bg-[#0a0518]"
            allow="clipboard-read; clipboard-write"
          />
        </section>
      )}
    </div>
  );
}
