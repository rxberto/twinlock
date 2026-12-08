import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Chat } from "./Chat";
import { Connections } from "./Connections";
import { asState, DEMO, LoadError, loadTwin, type State, type Twin } from "./data";
import { browserLang, type Lang, texts, type Texts } from "./i18n";
import { Lock } from "./Lock";
import { MapView } from "./MapView";
import { OpenCapture } from "./OpenCapture";
import { applyFilter, buildPlan, type Group } from "./plan";
import { Report } from "./Report";
import { Sheet } from "./Sheet";
import { Satellites } from "./Satellites";
import { WhatIf } from "./WhatIf";

type Route =
  | { page: "map" }
  | { page: "connections" }
  | { page: "service"; id: string }
  | { page: "open" }
  | { page: "report" }
  | { page: "whatif" }
  | { page: "satellite" }
  | { page: "chat" };

function parseRoute(hash: string): Route {
  const path = hash.replace(/^#/, "");
  if (path.startsWith("/service/")) {
    try {
      return { page: "service", id: decodeURIComponent(path.slice("/service/".length)) };
    } catch {
      return { page: "map" };
    }
  }
  if (path === "/connections") return { page: "connections" };
  if (path === "/open") return { page: "open" };
  if (path === "/report") return { page: "report" };
  if (path === "/whatif") return { page: "whatif" };
  if (path === "/satellite") return { page: "satellite" };
  if (path === "/chat") return { page: "chat" };
  return { page: "map" };
}

const subscribeHash = (f: () => void) => {
  window.addEventListener("hashchange", f);
  return () => window.removeEventListener("hashchange", f);
};

function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (f) => {
      const m = window.matchMedia(query);
      m.addEventListener("change", f);
      return () => m.removeEventListener("change", f);
    },
    () => window.matchMedia(query).matches,
  );
}

type Load =
  | { kind: "loading" }
  | { kind: "ready"; twin: Twin | null }
  | { kind: "error"; message: string };

const ALL_STATES: readonly State[] = ["classical", "unknown", "pq"];
const CHANGES_SHOWN = 8;

export function App() {
  const [lang, setLang] = useState<Lang>(() => browserLang());
  const t = texts(lang);
  const hash = useSyncExternalStore(subscribeHash, () => window.location.hash);
  const route = parseRoute(hash);
  const narrow = useMedia("(max-width: 760px)");
  const [load, setLoad] = useState<Load>({ kind: "loading" });
  const [states, setStates] = useState<ReadonlySet<State>>(new Set(ALL_STATES));
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState<string | null>(null);
  const main = useRef<HTMLElement>(null);
  const first = useRef(true);

  const fetchTwin = useCallback(() => {
    setLoad({ kind: "loading" });
    loadTwin().then(
      (twin) => setLoad({ kind: "ready", twin }),
      (err: unknown) =>
        setLoad({ kind: "error", message: err instanceof LoadError ? err.message : String(err) }),
    );
  }, []);
  useEffect(fetchTwin, [fetchTwin]);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // A new page moves the focus to its content, as a real page load would.
  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    window.scrollTo(0, 0);
    main.current?.focus();
  }, [hash]);

  const twin = load.kind === "ready" ? load.twin : null;
  const plan = useMemo(() => (twin ? buildPlan(twin) : null), [twin]);
  const groupLabel = useCallback((g: Group) => t.groupLabel(g.profile, g.kind), [t]);
  const shown = useMemo(
    () => (plan ? applyFilter(plan, { states, query, group }, groupLabel) : null),
    [plan, states, query, group, groupLabel],
  );

  const toggle = (s: State) => {
    const next = new Set(states);
    if (next.has(s)) next.delete(s);
    else next.add(s);
    setStates(next);
  };

  const nav: [Route["page"], string, string][] = [
    ["map", "#/", t.navMap],
    ["connections", "#/connections", t.navConnections],
    ["whatif", "#/whatif", t.navWhatIf],
    ["satellite", "#/satellite", t.navSatellite],
    ["chat", "#/chat", t.navChat],
    ["open", "#/open", t.navOpen],
    ["report", "#/report", t.navReport],
  ];

  let content: React.ReactNode;
  if (load.kind === "loading") {
    content = <p className="status">{t.loading}</p>;
  } else if (load.kind === "error") {
    content = (
      <div className="status error" role="alert">
        <p>
          <strong>{t.loadError}.</strong> {load.message}
        </p>
        <button type="button" onClick={fetchTwin}>
          {t.retry}
        </button>
      </div>
    );
  } else if (route.page === "open") {
    content = <OpenCapture t={t} lang={lang} />;
  } else if (!twin || !plan || !shown) {
    content = (
      <>
        <p className="status">{t.emptyTwin}</p>
        <OpenCapture t={t} lang={lang} />
      </>
    );
  } else if (route.page === "service") {
    content = <Sheet id={route.id} twin={twin} plan={plan} t={t} lang={lang} groupLabel={groupLabel} />;
  } else if (route.page === "report") {
    content = <Report t={t} />;
  } else if (route.page === "satellite") {
    content = <Satellites lang={lang} />;
  } else if (route.page === "chat") {
    content = <Chat lang={lang} />;
  } else if (route.page === "whatif") {
    content = <WhatIf twin={twin} plan={plan} t={t} lang={lang} groupLabel={groupLabel} />;
  } else {
    const toolbar = (
      <Toolbar
        t={t}
        states={states}
        toggle={toggle}
        query={query}
        setQuery={setQuery}
        group={group}
        setGroup={setGroup}
        groups={plan.groups}
        groupLabel={groupLabel}
      />
    );
    const map = (
      <MapView plan={shown} t={t} groupLabel={groupLabel} selectedGroup={group} onSelectGroup={setGroup} />
    );
    if (route.page === "connections") {
      content = (
        <>
          {toolbar}
          <Connections rows={shown.rows} t={t} lang={lang} />
        </>
      );
    } else {
      const list = (
        <section aria-labelledby="list-title" className="list">
          <h2 id="list-title">{t.navConnections}</h2>
          <Connections rows={shown.rows} t={t} lang={lang} compact />
        </section>
      );
      content = (
        <>
          {toolbar}
          {narrow ? (
            <>
              {list}
              {map}
            </>
          ) : (
            map
          )}
          <Changes twin={twin} t={t} />
        </>
      );
    }
  }

  return (
    <>
      <a className="skip" href="#main" onClick={(e) => (e.preventDefault(), main.current?.focus())}>
        {t.skip}
      </a>
      <header className="banner">
        <div className="brand">
          <span className="logo" aria-hidden="true">
            <Lock state="pq" label="" size={22} />
          </span>
          <span>{t.appName}</span>
          {DEMO && <span className="badge">{t.demoBadge}</span>}
          <label className="lang">
            <span className="sr-only">{t.language}</span>
            <select value={lang} onChange={(e) => setLang(e.currentTarget.value === "es" ? "es" : "en")}>
              <option value="es">Español</option>
              <option value="en">English</option>
            </select>
          </label>
        </div>
        <h1 data-testid="headline">
          {load.kind === "loading"
            ? t.loading
            : load.kind === "error"
              ? t.loadError
              : plan && plan.total > 0
                ? t.headline(plan.total, plan.need)
                : t.headlineEmpty}
        </h1>
        {twin && (
          <p className="subline">
            {t.subline(
              twin.services.length,
              new Date(twin.summary.at).toLocaleDateString(lang, {
                day: "numeric",
                month: "long",
                year: "numeric",
                timeZone: "UTC",
              }),
            )}
            {plan && plan.probedOnly > 0 && <> · {t.probedOnly(plan.probedOnly)}</>}
          </p>
        )}
        {twin && twin.summary.origins.links_active && (
          <p className="subline origin" data-testid="origin">
            {(DEMO ? t.originNoteDemo : t.originNote)(
              t.origin[twin.summary.origins.links_active] ?? twin.summary.origins.links_active,
            )}
          </p>
        )}
        {plan && plan.total > 0 && <Meter plan={plan} t={t} />}
        <nav aria-label={t.appName}>
          <ul>
            {nav.map(([page, href, label]) => (
              <li key={page}>
                <a
                  href={href}
                  aria-current={route.page === page || (page === "map" && route.page === "service") ? "page" : undefined}
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
      </header>
      <main id="main" ref={main} tabIndex={-1}>
        {content}
      </main>
      <footer>
        <p>{t.footer}</p>
        {DEMO && <p>{t.footerDemo}</p>}
      </footer>
    </>
  );
}

function Meter({ plan, t }: { plan: NonNullable<ReturnType<typeof buildPlan>>; t: Texts }) {
  const count = plan.byState;
  return (
    <ul className="meter" aria-label={t.colState}>
      {ALL_STATES.map((s) => (
        <li key={s} className={`meter-${s}`}>
          <Lock state={s} label="" />
          <span>
            {t.states[s]}: <strong>{count[s]}</strong>
          </span>
        </li>
      ))}
    </ul>
  );
}

function Toolbar({
  t,
  states,
  toggle,
  query,
  setQuery,
  group,
  setGroup,
  groups,
  groupLabel,
}: {
  t: Texts;
  states: ReadonlySet<State>;
  toggle: (s: State) => void;
  query: string;
  setQuery: (q: string) => void;
  group: string | null;
  setGroup: (g: string | null) => void;
  groups: Group[];
  groupLabel: (g: Group) => string;
}) {
  return (
    <form className="toolbar" role="search" onSubmit={(e) => e.preventDefault()}>
      <fieldset>
        <legend>{t.filter}</legend>
        {ALL_STATES.map((s) => (
          <label key={s} className={`chip chip-${s}`}>
            <input type="checkbox" checked={states.has(s)} onChange={() => toggle(s)} />
            <Lock state={s} label="" />
            {t.states[s]}
          </label>
        ))}
      </fieldset>
      <label className="field">
        <span>{t.whoConnects}</span>
        <select value={group ?? ""} onChange={(e) => setGroup(e.currentTarget.value || null)}>
          <option value="">{t.all}</option>
          {groups.map((g) => (
            <option key={g.id} value={g.id}>
              {groupLabel(g)}
            </option>
          ))}
        </select>
      </label>
      <label className="field grow">
        <span>{t.search}</span>
        <input type="search" value={query} onChange={(e) => setQuery(e.currentTarget.value)} />
      </label>
      <a className="button whatif-link" href="#/whatif">
        {t.navWhatIf}
      </a>
    </form>
  );
}

function Changes({ twin, t }: { twin: Twin; t: Texts }) {
  const relevant = twin.changes.filter((c) => !c.kind.startsWith("link_"));
  const shown = relevant.slice(0, CHANGES_SHOWN);
  return (
    <section className="changes" aria-labelledby="changes-title">
      <h2 id="changes-title">{t.changesTitle}</h2>
      {shown.length === 0 ? (
        <p>{t.changesNone}</p>
      ) : (
        <ul>
          {shown.map((c, i) => (
            <li key={i}>
              {c.kind === "state_changed" && c.after !== null && (
                <Lock state={asState(c.after)} label={t.states[asState(c.after)]} />
              )}
              <strong>{t.changeKind[c.kind] ?? c.kind}:</strong> {c.subject}
              {c.before !== null && c.after !== null && c.kind !== "state_changed" && (
                <span className="from-to">
                  {" "}
                  ({c.before} → {c.after})
                </span>
              )}
              {c.kind === "state_changed" && c.before !== null && c.after !== null && (
                <span className="from-to">
                  {" "}
                  ({t.states[asState(c.before)]} → {t.states[asState(c.after)]})
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
      {relevant.length > CHANGES_SHOWN && <p className="help">{t.changesMore(relevant.length - CHANGES_SHOWN)}</p>}
    </section>
  );
}
