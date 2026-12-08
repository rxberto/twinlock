// The layered plan (docs/design/README.md): groups of clients on the left,
// services with their lock on the right, a band for each group and service
// they share, as wide as the number of connections. Pure functions only.

import { asState, type Link, type Service, type State, type Twin } from "./data";

export interface Group {
  id: string;
  profile: string;
  kind: string | null;
  machines: number;
  connections: number;
}

export interface Row {
  service: Service;
  name: string;
  state: State;
  priority: number;
  connections: number;
}

export interface Band {
  group: string;
  service: string;
  count: number;
  state: State;
}

export interface Plan {
  groups: Group[];
  rows: Row[];
  bands: Band[];
  total: number;
  need: number;
}

// From the least to the most exposed: the order a reader expects, top to bottom.
const PROFILE_ORDER = ["lan", "fibre", "5g", "4g", "satellite", "internet", "unknown"];
const STATE_ORDER: Record<State, number> = { classical: 0, unknown: 1, pq: 2 };

export const serviceName = (s: Service): string =>
  `${s.machine} ${s.protocol.toUpperCase()} ${s.port}/${s.transport}`;

export const groupId = (l: Pick<Link, "profile" | "client_kind">): string =>
  `${l.profile}|${l.client_kind ?? ""}`;

export function buildPlan(twin: Twin): Plan {
  const priority = new Map(twin.priorities.map((p) => [p.subject, p.score]));
  const services = new Map(twin.services.map((s) => [s.id, s]));
  const groups = new Map<string, Group & { members: Set<string> }>();
  const bands = new Map<string, Band>();
  let need = 0;
  for (const l of twin.links) {
    const service = services.get(l.service_id);
    if (!service) continue;
    const state = asState(service.state);
    if (state !== "pq") need += 1;
    const id = groupId(l);
    let g = groups.get(id);
    if (!g) {
      g = { id, profile: l.profile, kind: l.client_kind ?? null, machines: 0, connections: 0, members: new Set() };
      groups.set(id, g);
    }
    g.members.add(l.client_key);
    g.connections += 1;
    const key = `${id}\n${l.service_id}`;
    const band = bands.get(key);
    if (band) band.count += 1;
    else bands.set(key, { group: id, service: l.service_id, count: 1, state });
  }
  const rows: Row[] = twin.services.map((s) => {
    const name = serviceName(s);
    return { service: s, name, state: asState(s.state), priority: priority.get(name) ?? 0, connections: s.clients };
  });
  rows.sort(
    (a, b) =>
      STATE_ORDER[a.state] - STATE_ORDER[b.state] ||
      b.priority - a.priority ||
      b.connections - a.connections ||
      a.name.localeCompare(b.name),
  );
  const ordered = [...groups.values()]
    .map(({ members, ...g }) => ({ ...g, machines: members.size }))
    .sort(
      (a, b) =>
        rank(a.profile) - rank(b.profile) ||
        (a.kind ?? "").localeCompare(b.kind ?? "") ||
        b.connections - a.connections,
    );
  return { groups: ordered, rows, bands: [...bands.values()], total: twin.links.length, need };
}

const rank = (profile: string): number => {
  const i = PROFILE_ORDER.indexOf(profile);
  return i === -1 ? PROFILE_ORDER.length : i;
};

export interface Filter {
  states: ReadonlySet<State>;
  query: string;
  group: string | null;
}

/** What stays visible: rows of the chosen states that match the search, and the groups using them. */
export function applyFilter(plan: Plan, filter: Filter, groupLabel: (g: Group) => string): Plan {
  const q = filter.query.trim().toLowerCase();
  const matchingGroups = new Set(
    plan.groups.filter((g) => q !== "" && groupLabel(g).toLowerCase().includes(q)).map((g) => g.id),
  );
  const bandsByService = new Map<string, Band[]>();
  for (const b of plan.bands) {
    const list = bandsByService.get(b.service) ?? [];
    list.push(b);
    bandsByService.set(b.service, list);
  }
  const rows = plan.rows.filter((r) => {
    if (!filter.states.has(r.state)) return false;
    const mine = bandsByService.get(r.service.id) ?? [];
    if (filter.group !== null && !mine.some((b) => b.group === filter.group)) return false;
    if (q === "") return true;
    return r.name.toLowerCase().includes(q) || mine.some((b) => matchingGroups.has(b.group));
  });
  const visible = new Set(rows.map((r) => r.service.id));
  const bands = plan.bands.filter(
    (b) => visible.has(b.service) && (filter.group === null || b.group === filter.group),
  );
  const used = new Set(bands.map((b) => b.group));
  const groups = plan.groups.filter((g) => used.has(g.id) || matchingGroups.has(g.id));
  return { ...plan, rows, bands, groups };
}

/** Who depends on a service: its clients, then the clients of their own services. */
export function dependents(twin: Twin, serviceId: string, depth = 5): { client: string; level: number }[] {
  const byService = new Map<string, Link[]>();
  for (const l of twin.links) {
    const list = byService.get(l.service_id) ?? [];
    list.push(l);
    byService.set(l.service_id, list);
  }
  const servicesOf = new Map<string, string[]>();
  for (const s of twin.services) {
    const list = servicesOf.get(s.machine_key) ?? [];
    list.push(s.id);
    servicesOf.set(s.machine_key, list);
  }
  const start = twin.services.find((s) => s.id === serviceId);
  const seen = new Set<string>(start ? [start.machine_key] : []);
  const out: { client: string; level: number }[] = [];
  let frontier: [string, number][] = [[serviceId, 1]];
  while (frontier.length > 0) {
    const next: [string, number][] = [];
    for (const [sid, level] of frontier) {
      if (level > depth) continue;
      for (const l of byService.get(sid) ?? []) {
        if (seen.has(l.client_key)) continue;
        seen.add(l.client_key);
        out.push({ client: l.client, level });
        for (const s of servicesOf.get(l.client_key) ?? []) next.push([s, level + 1]);
      }
    }
    frontier = next;
  }
  return out;
}
