import type { Twin } from "./data";
import { explain, type Lang, type Texts } from "./i18n";
import { Lock } from "./Lock";
import { dependents, type Group, groupId, type Plan } from "./plan";

const SHOWN = 40;

export function Sheet({
  id,
  twin,
  plan,
  t,
  lang,
  groupLabel,
}: {
  id: string;
  twin: Twin;
  plan: Plan;
  t: Texts;
  lang: Lang;
  groupLabel: (g: Group) => string;
}) {
  const row = plan.rows.find((r) => r.service.id === id);
  if (!row) {
    return (
      <section className="sheet">
        <p>{t.noMatch}</p>
        <a href="#/">{t.back}</a>
      </section>
    );
  }
  const s = row.service;
  const plain = explain(lang, s.reasons);
  const priority = twin.priorities.find((p) => p.subject === row.name);
  const users = dependents(twin, s.id);
  const groups = new Map<string, number>();
  for (const l of twin.links) {
    if (l.service_id === s.id) groups.set(groupId(l), (groups.get(groupId(l)) ?? 0) + 1);
  }
  const byId = new Map(plan.groups.map((g) => [g.id, g]));

  return (
    <article className="sheet" aria-labelledby="sheet-title">
      <a href="#/" className="back">
        ← {t.back}
      </a>
      <header className={`sheet-head sheet-${row.state}`}>
        <Lock state={row.state} label={t.states[row.state]} size={40} />
        <div>
          <h2 id="sheet-title">{row.name}</h2>
          <p>
            <strong>{t.states[row.state]}.</strong> {t.stateHelp[row.state]}
          </p>
        </div>
      </header>
      <dl className="plain">
        <dt>{t.sheetWhat}</dt>
        <dd>{plain.what}</dd>
        <dt>{t.sheetWho}</dt>
        <dd>{plain.who}</dd>
        <dt>{t.sheetDo}</dt>
        <dd>{plain.todo}</dd>
      </dl>
      <section aria-labelledby="users-title">
        <h3 id="users-title">
          {t.sheetUsers} · {t.connections(row.connections)}
        </h3>
        <ul className="user-groups">
          {[...groups.entries()].map(([g, n]) => {
            const group = byId.get(g);
            return <li key={g}>{group ? groupLabel(group) : g}: {t.connections(n)}</li>;
          })}
        </ul>
        {users.length > 0 && (
          <p className="users">
            {users
              .slice(0, SHOWN)
              .map((u) => (u.level > 1 ? `${u.client} (${u.level})` : u.client))
              .join(", ")}
            {users.length > SHOWN ? ` … +${users.length - SHOWN}` : ""}
          </p>
        )}
      </section>
      {priority && (
        <section aria-labelledby="priority-title">
          <h3 id="priority-title">
            {t.priority}: {priority.score}
          </h3>
          <p className="help">{t.priorityHelp}</p>
        </section>
      )}
      <details className="tech">
        <summary>{t.sheetTech}</summary>
        <dl>
          <dt>{t.versions}</dt>
          <dd>{s.versions.join(", ") || "–"}</dd>
          <dt>{t.groups}</dt>
          <dd>{s.groups.join(", ") || "–"}</dd>
          <dt>{t.reasons}</dt>
          <dd>{s.reasons.join(", ") || "–"}</dd>
          <dt>{t.certificate}</dt>
          <dd>{s.certificate ?? t.notProbed}</dd>
          <dt>{t.profiles}</dt>
          <dd>{s.profiles.join(", ") || "–"}</dd>
          {priority && (
            <>
              <dt>{t.priority}</dt>
              <dd className="arithmetic">{priority.explanation}</dd>
            </>
          )}
          <dt>{t.id}</dt>
          <dd>
            <code>{s.id}</code>
          </dd>
        </dl>
      </details>
    </article>
  );
}
