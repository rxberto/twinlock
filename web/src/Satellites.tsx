// "Satellites": hour by hour, when a change works on a satellite link. Low-orbit
// satellites come and go, so a connection can only start while one is in view
// and must finish before it sets. Every figure is modelled; every input says
// whether it was measured, modelled or assumed.

import { useEffect, useState } from "react";
import {
  DEMO,
  DEMO_DAY,
  LoadError,
  loadSatellite,
  PRESETS,
  type Preset,
  type SatHour,
  type SatNetwork,
  type SatelliteView,
} from "./data";
import type { Lang } from "./i18n";

type HourResult = "works" | "partial" | "breaks" | "no_link" | "unknown";

type Words = {
  title: string;
  intro: string;
  change: string;
  presets: Record<Preset, string>;
  clientCert: string;
  day: string;
  demoDay: string;
  results: Record<HourResult, string>;
  headline: (works: number, other: number) => string;
  geo: (km: string, elevation: string, ms: string) => string;
  geoHidden: string;
  noFix: string;
  elements: (name: string, n: number, epoch: string, days: string) => string;
  stale: string;
  waits: (s: string, origin: string) => string;
  colHour: string;
  colToday: string;
  colAfter: string;
  colResult: string;
  colWhy: string;
  share: string;
  remedies: string;
  remedyNames: Record<string, string>;
  remedyLine: (works: number, of: number) => string;
  recommended: string;
  noneNeeded: string;
  noPlaces: string;
  origins: Record<string, string>;
  why: Record<string, (h: SatHour, waits: string) => string>;
  loading: string;
  failed: string;
};

const WORDS: Record<Lang, Words> = {
  es: {
    title: "Satélites",
    intro:
      "Un satélite de órbita baja solo se ve unos minutos cada vez. Una conexión solo puede empezar mientras hay uno a la vista y tiene que acabar antes de que se esconda. Aquí ves, hora a hora, si los cajeros que van por satélite siguen conectando después del cambio.",
    change: "Cambio",
    presets: {
      hybrid: "Solo el intercambio de claves nuevo (X25519MLKEM768)",
      "hybrid-mldsa44": "Intercambio nuevo y certificados ML-DSA-44",
      "hybrid-mldsa65": "Intercambio nuevo y certificados ML-DSA-65",
      "hybrid-mldsa87-full": "Intercambio nuevo, certificados ML-DSA-87 y cadena larga",
    },
    clientCert: "Los equipos también enseñan su certificado",
    day: "Día",
    demoDay: "En la demostración solo está el día en que se guardaron las órbitas.",
    results: { works: "Funciona", partial: "A ratos", breaks: "Se rompe", no_link: "Sin satélite", unknown: "No se sabe" },
    headline: (works, other) => `${works} horas funcionan y ${other} no`,
    geo: (km, elevation, ms) =>
      `Satélite geoestacionario a ${km} km, ${elevation}° sobre el horizonte. Solo por la distancia, ida y vuelta: ${ms} ms (calculado).`,
    geoHidden: "El satélite geoestacionario queda bajo el horizonte desde aquí: no hay enlace.",
    noFix: "Ninguno de estos arreglos lo hace funcionar: hace falta un cambio más pequeño.",
    elements: (name, n, epoch, days) =>
      `Órbitas de ${name}: ${n} satélites, datos del ${epoch} (hace ${days} días).`,
    stale: "Estos datos de órbita son viejos: los satélites ya no estarán donde dicen. Cámbialos por unos recientes.",
    waits: (s, origin) => `El cajero espera ${s} s (${origin}).`,
    colHour: "Hora",
    colToday: "Hoy",
    colAfter: "Después",
    colResult: "Resultado",
    colWhy: "Por qué",
    share: "Hoy y Después: la parte de la hora en que una conexión nueva llega a buen puerto (calculada).",
    remedies: "Qué lo arregla, de lo más barato a lo más caro",
    remedyNames: {
      short_chain: "Cadena de certificados corta",
      resumption: "Reanudar sesiones (sin volver a mandar certificados)",
      compression: "Comprimir certificados",
      keep_open: "Mantener la conexión abierta",
    },
    remedyLine: (works, of) => `funciona en ${works} de ${of} horas con satélite`,
    recommended: "Recomendado",
    noneNeeded: "No hace falta ningún arreglo: donde hay satélite, el cambio funciona.",
    noPlaces: "Ninguna red del archivo de alias dice dónde está ni qué satélites usa.",
    origins: { measured: "medido", modelled: "calculado", assumed: "supuesto" },
    why: {
      no_satellite: () => "No pasa ningún satélite en esta hora: no hay conexión, ni hoy ni después.",
      none: (h) =>
        `Hay satélite hasta ${fmt(h.longest_minutes, "es")} minutos seguidos y el saludo tarda unos ${fmt(h.after_s, "es")} s.`,
      timeout: (h, waits) => `El saludo nuevo tarda unos ${fmt(h.after_s, "es")} s y el cajero espera ${waits} s.`,
      pass_too_short: () =>
        "El saludo nuevo es más largo: las conexiones que empiezan cuando el satélite se va ya no acaban a tiempo.",
      stale_elements: () => "Las órbitas guardadas quedan demasiado lejos de este día para saber dónde están los satélites: no se sabe.",
      no_first_handshake: () => "Necesita antes un saludo completo, y con el cambio ese no llega nunca en este día.",
      already_fails: (h, waits) => `Ya falla hoy: el saludo tarda unos ${fmt(h.today_s, "es")} s y el cajero espera ${waits} s.`,
    },
    loading: "Calculando…",
    failed: "No se pudo calcular",
  },
  en: {
    title: "Satellites",
    intro:
      "A low-orbit satellite is only in view for a few minutes at a time. A connection can only start while one is in view and must finish before it sets. Here you see, hour by hour, whether the cash machines on satellite still connect after the change.",
    change: "Change",
    presets: {
      hybrid: "Only the new key exchange (X25519MLKEM768)",
      "hybrid-mldsa44": "New key exchange and ML-DSA-44 certificates",
      "hybrid-mldsa65": "New key exchange and ML-DSA-65 certificates",
      "hybrid-mldsa87-full": "New key exchange, ML-DSA-87 certificates and a long chain",
    },
    clientCert: "Machines also show their own certificate",
    day: "Day",
    demoDay: "The demo only has the day the orbits were stored.",
    results: { works: "Works", partial: "Partly", breaks: "Breaks", no_link: "No satellite", unknown: "Not known" },
    headline: (works, other) => `${works} hours work and ${other} do not`,
    geo: (km, elevation, ms) =>
      `Geostationary satellite ${km} km away, ${elevation}° above the horizon. From the distance alone, the round trip is ${ms} ms (worked out).`,
    geoHidden: "The geostationary satellite is below the horizon from here: there is no link.",
    noFix: "None of these fixes makes it work: a smaller change is needed.",
    elements: (name, n, epoch, days) => `Orbits of ${name}: ${n} satellites, data of ${epoch} (${days} days old).`,
    stale: "These orbital data are old: the satellites will no longer be where they say. Replace them with recent ones.",
    waits: (s, origin) => `The cash machine waits ${s} s (${origin}).`,
    colHour: "Hour",
    colToday: "Today",
    colAfter: "After",
    colResult: "Result",
    colWhy: "Why",
    share: "Today and After: the part of the hour in which a new connection gets through (worked out).",
    remedies: "What fixes it, cheapest first",
    remedyNames: {
      short_chain: "Short certificate chain",
      resumption: "Session resumption (no certificates sent again)",
      compression: "Certificate compression",
      keep_open: "Keep the connection open",
    },
    remedyLine: (works, of) => `works in ${works} of ${of} hours with a satellite`,
    recommended: "Recommended",
    noneNeeded: "No fix needed: wherever there is a satellite, the change works.",
    noPlaces: "No network in the alias file says where it is and which satellites it uses.",
    origins: { measured: "measured", modelled: "worked out", assumed: "assumed" },
    why: {
      no_satellite: () => "No satellite passes in this hour: no connection, today or after.",
      none: (h) =>
        `A satellite stays in view for up to ${fmt(h.longest_minutes, "en")} minutes and the handshake takes about ${fmt(h.after_s, "en")} s.`,
      timeout: (h, waits) => `The new handshake takes about ${fmt(h.after_s, "en")} s and the machine waits ${waits} s.`,
      pass_too_short: () =>
        "The new handshake is longer: connections that start as the satellite sets no longer finish in time.",
      stale_elements: () => "The stored orbits are too far from this day to say where the satellites are: not known.",
      no_first_handshake: () => "It needs one full handshake first, and with the change that never gets through in this day.",
      already_fails: (h, waits) => `Already fails today: the handshake takes about ${fmt(h.today_s, "en")} s and the machine waits ${waits} s.`,
    },
    loading: "Working it out…",
    failed: "Could not work it out",
  },
};

const SYMBOL: Record<HourResult, string> = { works: "✓", partial: "◐", breaks: "✕", no_link: "–", unknown: "?" };

function fmt(n: number | null | undefined, lang: Lang): string {
  if (n === null || n === undefined) return "–";
  return n.toLocaleString(lang, { maximumFractionDigits: 1 });
}

function asHour(s: string): HourResult {
  return s === "works" || s === "partial" || s === "breaks" || s === "no_link" ? s : "unknown";
}

function pct(n: number, lang: Lang): string {
  return n.toLocaleString(lang, { style: "percent", maximumFractionDigits: 0 });
}

function LowOrbit({ net, w, lang }: { net: SatNetwork; w: Words; lang: Lang }) {
  const low = net.low_orbit;
  if (!low) return null;
  const waits = fmt(low.timeout_s.value, lang);
  const works = low.hours.filter((h) => h.result === "works").length;
  const recommended = low.remedies.find((r) => r.name === low.recommended);
  return (
    <>
      <p className="subline origin">
        {w.elements(low.constellation, low.satellites, low.elements.epoch.slice(0, 10), fmt(low.elements.age_days, lang))}{" "}
        {w.waits(waits, w.origins[low.timeout_s.origin] ?? low.timeout_s.origin)}
      </p>
      {low.elements.stale && (
        <p className="status error" role="alert" data-testid="satellite-stale">
          {w.stale}
        </p>
      )}
      <p className="whatif-headline" data-testid="satellite-headline" aria-live="polite">
        {w.headline(works, 24 - works)}
      </p>
      <ol className="hour-strip" aria-hidden="true">
        {low.hours.map((h) => (
          <li key={h.hour} className={`hour hour-${asHour(h.result)}`} title={`${h.hour}:00 ${w.results[asHour(h.result)]}`}>
            <span className="hour-symbol">{SYMBOL[asHour(h.result)]}</span>
            <span className="hour-label">{h.hour}</span>
          </li>
        ))}
      </ol>
      {/* Focusable, so the table can be scrolled with the keyboard on a narrow screen. */}
      <div className="table-wrap" tabIndex={0} role="region" aria-label={`${net.network}: ${w.colHour}`}>
        <table className="connections satellite-table">
          <caption>
            {net.network} · {net.timezone}
          </caption>
          <thead>
            <tr>
              <th scope="col">{w.colHour}</th>
              <th scope="col" className="num">{w.colToday}</th>
              <th scope="col" className="num">{w.colAfter}</th>
              <th scope="col">{w.colResult}</th>
              <th scope="col">{w.colWhy}</th>
            </tr>
          </thead>
          <tbody>
            {low.hours.map((h) => {
              const r = asHour(h.result);
              const why = w.why[h.cause];
              return (
                <tr key={h.hour} data-result={r}>
                  <th scope="row" className="num">{`${String(h.hour).padStart(2, "0")}:00`}</th>
                  <td className="num">{pct(h.today, lang)}</td>
                  <td className="num">{pct(h.after, lang)}</td>
                  <td>
                    <span className={`result result-${r === "partial" ? "slower" : r === "no_link" ? "unknown" : r}`}>
                      <span aria-hidden="true">{SYMBOL[r]}</span> {w.results[r]}
                    </span>
                  </td>
                  <td>{why ? why(h, waits) : h.why}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="subline origin">{w.share}</p>
      <h4>{w.remedies}</h4>
      {!low.remedy_needed ? (
        <p data-testid="satellite-remedy">{w.noneNeeded}</p>
      ) : (
        <ol className="remedies" data-testid="satellite-remedy">
          {low.remedies.map((r) => (
            <li key={r.name} className={r === recommended ? "recommended" : undefined}>
              <strong>{w.remedyNames[r.name] ?? r.name}</strong>: {w.remedyLine(r.works_hours, r.hours_with_link)}
              {r === recommended && <span className="origin-tag origin-modelled"> {w.recommended}</span>}
            </li>
          ))}
          {recommended === undefined && <li className="recommended">{w.noFix}</li>}
        </ol>
      )}
    </>
  );
}

export function Satellites({ lang }: { lang: Lang }) {
  const w = WORDS[lang];
  const [change, setChange] = useState<Preset>("hybrid");
  const [clientCert, setClientCert] = useState(false);
  const [day, setDay] = useState<string>(DEMO ? DEMO_DAY : new Date().toISOString().slice(0, 10));
  const [view, setView] = useState<SatelliteView | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    setView(null);
    loadSatellite(change, clientCert, DEMO ? null : day).then(
      (v) => live && setView(v),
      (err: unknown) => live && setError(err instanceof LoadError ? err.message : String(err)),
    );
    return () => {
      live = false;
    };
  }, [change, clientCert, day]);

  return (
    <section className="whatif satellites" aria-labelledby="satellite-title">
      <h2 id="satellite-title">{w.title}</h2>
      <p className="help">{w.intro}</p>
      <form className="toolbar" onSubmit={(e) => e.preventDefault()}>
        <label className="field grow">
          <span>{w.change}</span>
          <select
            value={change}
            onChange={(e) => {
              const v = e.currentTarget.value;
              const preset = PRESETS.find((p) => p === v);
              if (preset) setChange(preset);
            }}
            data-testid="satellite-change"
          >
            {PRESETS.map((p) => (
              <option key={p} value={p}>
                {w.presets[p]}
              </option>
            ))}
          </select>
        </label>
        <label className="chip">
          <input type="checkbox" checked={clientCert} onChange={(e) => setClientCert(e.currentTarget.checked)} />
          {w.clientCert}
        </label>
        <label className="field">
          <span>{w.day}</span>
          <input
            type="date"
            value={day}
            disabled={DEMO}
            aria-describedby={DEMO ? "satellite-demo-day" : undefined}
            onChange={(e) => e.currentTarget.value && setDay(e.currentTarget.value)}
          />
        </label>
      </form>
      {DEMO && (
        <p className="subline" id="satellite-demo-day">
          {w.demoDay}
        </p>
      )}
      {error !== null ? (
        <p className="status error" role="alert">
          <strong>{w.failed}.</strong> {error}
        </p>
      ) : view === null ? (
        <p className="status">{w.loading}</p>
      ) : view.networks.length === 0 ? (
        <p className="status">{w.noPlaces}</p>
      ) : (
        view.networks.map((net) => (
          <article key={net.cidr} className="satellite-network">
            <h3>
              {net.network} <span className="row-detail">({net.cidr})</span>
            </h3>
            {net.geo && !net.geo.visible && <p>{w.geoHidden}</p>}
            {net.geo?.visible && (
              <p>
                {w.geo(
                  fmt(net.geo.range_km, lang),
                  fmt(net.geo.elevation_deg, lang),
                  fmt(net.geo.round_trip_ms.value, lang),
                )}
              </p>
            )}
            <LowOrbit net={net} w={w} lang={lang} />
          </article>
        ))
      )}
    </section>
  );
}
