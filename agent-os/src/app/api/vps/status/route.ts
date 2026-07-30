import { execFile } from "node:child_process";
import os from "node:os";
import { promisify } from "node:util";

import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const execFileAsync = promisify(execFile);

async function command(file: string, args: string[]): Promise<string> {
  try {
    const { stdout } = await execFileAsync(file, args, {
      encoding: "utf8",
      timeout: 5000,
      maxBuffer: 256 * 1024,
    });
    return stdout.trim();
  } catch {
    return "";
  }
}

async function serviceStatus(unit: string): Promise<"online" | "offline"> {
  return (await command("/usr/bin/systemctl", ["is-active", unit])) === "active" ? "online" : "offline";
}

function diskStats(output: string) {
  const fields = output.split("\n").at(-1)?.trim().split(/\s+/) ?? [];
  const totalBytes = Number(fields[1] ?? 0) * 1024;
  const usedBytes = Number(fields[2] ?? 0) * 1024;
  const freeBytes = Number(fields[3] ?? 0) * 1024;
  return {
    totalBytes,
    usedBytes,
    freeBytes,
    percent: totalBytes ? Math.round((usedBytes / totalBytes) * 100) : 0,
  };
}

export async function GET() {
  const [diskOutput, daveApi, daveDashboard, agenticOs, cockpit, containerOutput] = await Promise.all([
    command("/usr/bin/df", ["-Pk", "/"]),
    serviceStatus("dave-api.service"),
    serviceStatus("dave-dashboard.service"),
    serviceStatus("jarvis-os.service"),
    serviceStatus("cockpit.socket"),
    command("/usr/bin/docker", ["ps", "--format", "{{.Names}}|{{.Status}}"]),
  ]);

  const totalMemory = os.totalmem();
  const usedMemory = totalMemory - os.freemem();
  const containers = containerOutput
    .split("\n")
    .filter(Boolean)
    .map((line) => {
      const [name, ...statusParts] = line.split("|");
      return { name, status: statusParts.join("|") };
    });

  return NextResponse.json({
    checkedAt: new Date().toISOString(),
    host: os.hostname(),
    uptimeSeconds: Math.floor(os.uptime()),
    loadAverage: Number(os.loadavg()[0].toFixed(2)),
    memory: {
      totalBytes: totalMemory,
      usedBytes: usedMemory,
      percent: totalMemory ? Math.round((usedMemory / totalMemory) * 100) : 0,
    },
    disk: diskStats(diskOutput),
    services: [
      { id: "agentic-os", label: "Agentic OS", status: agenticOs },
      { id: "dave-api", label: "Dave API", status: daveApi },
      { id: "dave-dashboard", label: "Dave dashboard", status: daveDashboard },
      { id: "cockpit", label: "Server control", status: cockpit },
    ],
    containers,
  });
}
