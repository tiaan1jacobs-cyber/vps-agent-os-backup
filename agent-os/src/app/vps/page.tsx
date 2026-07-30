"use client";

import {
  Activity,
  Boxes,
  CheckCircle2,
  CircleGauge,
  ExternalLink,
  Files,
  FolderClock,
  HardDrive,
  Laptop,
  RefreshCw,
  Server,
  ShieldCheck,
  SquareTerminal,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";

import styles from "./vps.module.css";

type ServiceState = "online" | "offline";

interface VpsStatus {
  checkedAt: string;
  host: string;
  uptimeSeconds: number;
  loadAverage: number;
  memory: { totalBytes: number; usedBytes: number; percent: number };
  disk: { totalBytes: number; usedBytes: number; freeBytes: number; percent: number };
  services: Array<{ id: string; label: string; status: ServiceState }>;
  containers: Array<{ name: string; status: string }>;
}

interface AppLink {
  title: string;
  description: string;
  port: number;
  protocol: "http" | "https";
  icon: ReactNode;
  accent: string;
  badge: string;
}

const APPS: AppLink[] = [
  {
    title: "Files",
    description: "Browse the same safe folders that appear in Finder.",
    port: 8084,
    protocol: "http",
    icon: <Files size={25} />,
    accent: "#2997ff",
    badge: "Finder-style",
  },
  {
    title: "Dave OS",
    description: "Run and review the TrulyBlue marketing system.",
    port: 5173,
    protocol: "http",
    icon: <CircleGauge size={25} />,
    accent: "#34c759",
    badge: "Marketing",
  },
  {
    title: "Server Health",
    description: "CPU, memory, storage, services, logs and updates.",
    port: 9090,
    protocol: "https",
    icon: <Activity size={25} />,
    accent: "#ff9f0a",
    badge: "Cockpit",
  },
  {
    title: "Docker Apps",
    description: "Start, stop and inspect the VPS applications.",
    port: 9443,
    protocol: "https",
    icon: <Boxes size={25} />,
    accent: "#64d2ff",
    badge: "Portainer",
  },
  {
    title: "Backups",
    description: "Open the protected backup area in the file manager.",
    port: 8084,
    protocol: "http",
    icon: <FolderClock size={25} />,
    accent: "#bf5af2",
    badge: "Read-only",
  },
  {
    title: "Terminal",
    description: "Use the server terminal inside Cockpit when needed.",
    port: 9090,
    protocol: "https",
    icon: <SquareTerminal size={25} />,
    accent: "#ff453a",
    badge: "Advanced",
  },
];

function bytes(value: number): string {
  if (!Number.isFinite(value) || value <= 0) return "—";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index >= 3 ? 1 : 0)} ${units[index]}`;
}

function uptime(seconds: number): string {
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  return days ? `${days}d ${hours}h` : `${hours}h`;
}

export default function VpsControlPage() {
  const [status, setStatus] = useState<VpsStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [hostname, setHostname] = useState("srv933345.tail9f71be.ts.net");

  useEffect(() => setHostname(window.location.hostname), []);

  const refresh = useCallback(async () => {
    try {
      const response = await fetch("/api/vps/status", { cache: "no-store" });
      if (!response.ok) throw new Error(`Status request returned ${response.status}`);
      setStatus(await response.json());
      setError("");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Status unavailable");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, 15000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const onlineCount = useMemo(
    () => status?.services.filter((service) => service.status === "online").length ?? 0,
    [status],
  );

  function appUrl(app: AppLink): string {
    return `${app.protocol}://${hostname}:${app.port}`;
  }

  return (
    <div className={styles.page}>
      <section className={styles.hero}>
        <div>
          <div className={styles.kicker}><Server size={15} /> PRIVATE VPS CONTROL</div>
          <h1>Tiaan&apos;s VPS.<br /><span>One clean control room.</span></h1>
          <p>Files, Dave, server health, apps and terminal access—available only through your private Tailscale network.</p>
        </div>
        <div className={styles.heroStatus}>
          <div className={styles.liveDot} />
          <div>
            <strong>{error ? "Needs attention" : loading ? "Checking…" : "VPS online"}</strong>
            <span>{status ? `${onlineCount}/${status.services.length} core services online` : "Connecting to live status"}</span>
          </div>
          <button type="button" onClick={refresh} aria-label="Refresh VPS status"><RefreshCw size={16} /></button>
        </div>
      </section>

      <section>
        <div className={styles.sectionTitle}>
          <div><span>APPS</span><h2>Open what you need.</h2></div>
          <div className={styles.privatePill}><ShieldCheck size={14} /> Tailscale private</div>
        </div>
        <div className={styles.appGrid}>
          {APPS.map((app) => (
            <a key={app.title} href={appUrl(app)} target="_blank" rel="noreferrer" className={styles.appCard}>
              <div className={styles.appIcon} style={{ color: app.accent, background: `${app.accent}18` }}>{app.icon}</div>
              <div className={styles.cardTop}><span>{app.badge}</span><ExternalLink size={15} /></div>
              <h3>{app.title}</h3>
              <p>{app.description}</p>
            </a>
          ))}
        </div>
      </section>

      <section className={styles.statusSection}>
        <div className={styles.sectionTitle}>
          <div><span>LIVE STATUS</span><h2>Everything at a glance.</h2></div>
          {status && <small>Updated {new Date(status.checkedAt).toLocaleTimeString()}</small>}
        </div>

        {error ? (
          <div className={styles.errorBox}>{error}</div>
        ) : (
          <div className={styles.statsGrid}>
            <Metric title="Storage" value={status ? `${status.disk.percent}%` : "—"} detail={status ? `${bytes(status.disk.freeBytes)} free` : "Checking"} percent={status?.disk.percent ?? 0} icon={<HardDrive size={19} />} />
            <Metric title="Memory" value={status ? `${status.memory.percent}%` : "—"} detail={status ? `${bytes(status.memory.usedBytes)} used` : "Checking"} percent={status?.memory.percent ?? 0} icon={<Activity size={19} />} />
            <Metric title="Uptime" value={status ? uptime(status.uptimeSeconds) : "—"} detail={status ? `Load ${status.loadAverage}` : "Checking"} percent={100} icon={<Server size={19} />} />
            <Metric title="Applications" value={status ? String(status.containers.length) : "—"} detail="Docker containers running" percent={100} icon={<Boxes size={19} />} />
          </div>
        )}

        <div className={styles.servicePanel}>
          <div className={styles.serviceHeader}><h3>Core services</h3><span>{status?.host ?? "srv933345"}</span></div>
          <div className={styles.serviceList}>
            {(status?.services ?? []).map((service) => (
              <div key={service.id} className={styles.serviceRow}>
                <CheckCircle2 size={17} className={service.status === "online" ? styles.online : styles.offline} />
                <span>{service.label}</span>
                <strong className={service.status === "online" ? styles.online : styles.offline}>{service.status}</strong>
              </div>
            ))}
            {!status && <div className={styles.empty}>Checking live services…</div>}
          </div>
        </div>
      </section>

      <section className={styles.finderCard}>
        <div className={styles.finderIcon}><Laptop size={28} /></div>
        <div>
          <span>MAC FINDER ACCESS</span>
          <h2>Your VPS can mount like a drive.</h2>
          <p>Mountain Duck is installed. Connect with SFTP using server <code>srv933345.tail9f71be.ts.net</code>, user <code>tiaanfiles</code>, and your existing SSH private key.</p>
        </div>
        <div className={styles.finderState}><CheckCircle2 size={17} /> Server ready</div>
      </section>
    </div>
  );
}

function Metric({ title, value, detail, percent, icon }: { title: string; value: string; detail: string; percent: number; icon: ReactNode }) {
  return (
    <div className={styles.metric}>
      <div className={styles.metricIcon}>{icon}</div>
      <span>{title}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
      <div className={styles.progress}><i style={{ width: `${Math.min(100, Math.max(0, percent))}%` }} /></div>
    </div>
  );
}
