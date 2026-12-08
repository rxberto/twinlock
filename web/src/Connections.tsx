import { useMemo, useState } from "react";
import { explain, type Lang, type Texts } from "./i18n";
import { Lock } from "./Lock";
import type { Row } from "./plan";

type Column = "service" | "state" | "connections" | "priority";
const STATE_RANK = { classical: 0, unknown: 1, pq: 2 } as const;

export function Connections({
  rows,
  t,
  lang,
  compact = false,
}: {
  rows: Row[];
  t: Texts;
  lang: Lang;
  compact?: boolean;
}) {
  const [sort, setSort] = useState<{ by: Column; up: boolean } | null>(null);
  const sorted = useMemo(() => {
    if (sort === null) return rows; // the plan's own order: most urgent first
    const key: Record<Column, (r: Row) => number | string> = {
      service: (r) => r.name.toLowerCase(),
      state: (r) => STATE_RANK[r.state],
      connections: (r) => r.connections,
      priority: (r) => r.priority,
    };
    const f = key[sort.by];
    return [...rows].sort((a, b) => {
      const x = f(a);
      const y = f(b);
      const c = x < y ? -1 : x > y ? 1 : 0;
      return sort.up ? c : -c;
    });
  }, [rows, sort]);

  if (compact) {
    return (
      <ul className="service-list" aria-label={t.tableCaption}>
        {rows.map((r) => (
          <li key={r.service.id}>
            <a href={`#/service/${encodeURIComponent(r.service.id)}`}>
              <Lock state={r.state} label={t.states[r.state]} />
              <span className="name">{r.name}</span>
              <span className="why">{explain(lang, r.service.reasons).who}</span>
            </a>
          </li>
        ))}
      </ul>
    );
  }

  const header = (col: Column, label: string, numeric = false) => {
    const active = sort?.by === col;
    return (
      <th
        scope="col"
        className={numeric ? "num" : undefined}
        aria-sort={active ? (sort?.up ? "ascending" : "descending") : "none"}
      >
        <button
          type="button"
          onClick={() => setSort({ by: col, up: active ? !sort?.up : !numeric })}
          aria-label={t.sortBy(label)}
        >
          {label}
          <span aria-hidden="true">{active ? (sort?.up ? " ▲" : " ▼") : ""}</span>
        </button>
      </th>
    );
  };

  return (
    <div className="table-wrap">
      <table className="connections">
        <caption>{t.tableCaption}</caption>
        <thead>
          <tr>
            {header("service", t.colService)}
            {header("state", t.colState)}
            {header("connections", t.colClients, true)}
            <th scope="col">{t.sheetWho}</th>
            {header("priority", t.colScoreOrigin, true)}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.service.id}>
              <th scope="row">
                <a href={`#/service/${encodeURIComponent(r.service.id)}`}>{r.name}</a>
              </th>
              <td>
                <span className="state">
                  <Lock state={r.state} label="" />
                  {t.states[r.state]}
                </span>
              </td>
              <td className="num">{r.connections}</td>
              <td>{explain(lang, r.service.reasons).who}</td>
              <td className="num">{r.priority > 0 ? r.priority : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
