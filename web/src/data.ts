// Where the data comes from: the local API (`twinlock ui`) or, in the public
// demo, static files of the example bank. Both have the same shape, generated
// from docs/schema/twin-api.json. Every name inside is untrusted text written
// by whoever sent it over the network: it is only ever shown as text.

import type { components } from "./api-types";

declare const __DEMO__: boolean;
export const DEMO: boolean = __DEMO__;

export type Summary = components["schemas"]["Summary"];
export type Service = components["schemas"]["Service"];
export type Link = components["schemas"]["Link"];
export type Priority = components["schemas"]["Priority"];
export type Change = components["schemas"]["Change"];
export type State = "pq" | "classical" | "unknown";

export interface Twin {
  summary: Summary;
  services: Service[];
  links: Link[];
  priorities: Priority[];
  changes: Change[];
}

export class LoadError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function get<T>(url: string): Promise<T> {
  const response = await fetch(url, { credentials: "same-origin", cache: "no-store" });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body: unknown = await response.json();
      if (body && typeof body === "object" && "detail" in body && typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // not JSON: keep the status text
    }
    throw new LoadError(detail, response.status);
  }
  return (await response.json()) as T;
}

export async function loadTwin(): Promise<Twin | null> {
  if (DEMO) {
    const [summary, services, links, priorities, changes] = await Promise.all([
      get<Summary>("./demo/summary.json"),
      get<Service[]>("./demo/services.json"),
      get<Link[]>("./demo/links.json"),
      get<Priority[]>("./demo/priorities.json"),
      get<Change[]>("./demo/changes.json"),
    ]);
    return { summary, services, links, priorities, changes };
  }
  let summary: Summary;
  try {
    summary = await get<Summary>("/api/v1/summary");
  } catch (err) {
    if (err instanceof LoadError && err.status === 404) return null; // no twin yet, or empty
    throw err;
  }
  const at = encodeURIComponent(summary.at);
  const since = encodeURIComponent(
    new Date(Date.parse(summary.at) - summary.forget_after_days * 86_400_000).toISOString(),
  );
  const [services, links, priorities, changes] = await Promise.all([
    get<Service[]>(`/api/v1/services?at=${at}`),
    get<Link[]>(`/api/v1/links?at=${at}`),
    get<Priority[]>(`/api/v1/priorities?top=1000&at=${at}`),
    get<Change[]>(`/api/v1/changes?since=${since}&until=${at}`),
  ]);
  return { summary, services, links, priorities, changes };
}

export const reportUrl = (format: "html" | "md"): string =>
  DEMO ? `./demo/report.${format}` : `/api/v1/report?format=${format}`;

/** One connection of a scanned capture (docs/schema/scan-v1.json). */
export interface Scanned {
  client: string;
  server: string;
  port: number;
  sni: string | null;
  protocol: string;
  version: string | null;
  group: string | null;
  state: State;
  reason: string;
  hint: string | null;
}

export interface ScanResult {
  connections: Scanned[];
  /** The file ended in the middle of a packet: what was read may be incomplete. */
  truncated: boolean;
}

const STATES = new Set(["pq", "classical", "unknown"]);

function isScanned(x: unknown): x is Scanned {
  if (!x || typeof x !== "object") return false;
  const c = x as Record<string, unknown>;
  return (
    typeof c.client === "string" &&
    typeof c.server === "string" &&
    typeof c.port === "number" &&
    (c.sni === null || typeof c.sni === "string") &&
    typeof c.protocol === "string" &&
    typeof c.state === "string" &&
    STATES.has(c.state) &&
    typeof c.reason === "string"
  );
}

/** Send a dropped capture to this machine's Twinlock, which reads it and keeps nothing. */
export async function scanCapture(file: Blob): Promise<ScanResult> {
  const response = await fetch("/api/v1/scan", {
    method: "POST",
    credentials: "same-origin",
    headers: { "X-Twinlock-Request": "scan", "Content-Type": "application/octet-stream" },
    body: file,
  });
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body && typeof body.detail === "string"
        ? body.detail
        : response.statusText;
    throw new LoadError(detail, response.status);
  }
  const connections =
    body && typeof body === "object" && "connections" in body && Array.isArray(body.connections)
      ? body.connections
      : null;
  const truncated =
    body && typeof body === "object" && "truncated" in body && typeof body.truncated === "boolean"
      ? body.truncated
      : null;
  if (!connections || !connections.every(isScanned) || truncated === null) {
    throw new LoadError("unexpected answer", 500);
  }
  return {
    truncated,
    connections: connections.map((c) => ({
      ...c,
      version: c.version ?? null,
      group: c.group ?? null,
      hint: c.hint ?? null,
    })),
  };
}

export function asState(s: string): State {
  return s === "pq" || s === "classical" ? s : "unknown";
}
