// "What if I change it?": what a change of cryptography does to every link,
// worked out by the simulator. Every figure is modelled, and every input says
// whether it was measured, modelled or assumed.

import { useEffect, useMemo, useState } from "react";
import {
  asResult,
  LoadError,
  loadSimulation,
  PRESETS,
  type Preset,
  type Result,
  type SimCase,
  type Simulation,
  type Twin,
  type WhatIf as Choice,
} from "./data";
import type { Lang, Texts } from "./i18n";
import { MapView } from "./MapView";
import type { Group, Plan } from "./plan";

type Words = {
  title: string;
  intro: string;
  change: string;
  presets: Record<Preset, string>;
  clientCert: string;
  splitHellos: string;
  headline: (total: number, c: Record<Result, number>) => string;
  results: Record<Result, string>;
  colResult: string;
  colLinks: string;
  colWho: string;
  colToday: string;
  colAfter: string;
  colWhy: string;
  inputs: string;
  origins: Record<string, string>;
  causes: Record<string, string>;
  never: string;
  note: string;
  loading: string;
  failed: string;
  inputNames: Record<string, string>;
};

const WORDS: Record<Lang, Words> = {
  es: {
    title: "¿Y si lo cambio?",
    intro:
      "Elige un cambio de candado y mira qué conexiones siguen igual, cuáles van más lentas y cuáles se rompen. Es una predicción: Twinlock la calcula con un modelo que se comprobó contra conexiones reales en un laboratorio.",
    change: "Cambio",
    presets: {
      hybrid: "Solo el intercambio de claves nuevo (X25519MLKEM768)",
      "hybrid-mldsa44": "Intercambio nuevo y certificados ML-DSA-44",
      "hybrid-mldsa65": "Intercambio nuevo y certificados ML-DSA-65",
      "hybrid-mldsa87-full": "Intercambio nuevo, certificados ML-DSA-87 y cadena larga",
    },
    clientCert: "Los equipos también enseñan su certificado",
    splitHellos: "Algo en medio tira los saludos que no caben en un paquete",
    headline: (total, c) =>
      `De ${total} conexiones: ${c.works} siguen bien, ${c.slower} van más lentas, ${c.breaks} se rompen y ${c.unknown} no se sabe`,
    results: { works: "Sigue bien", slower: "Más lenta", breaks: "Se rompe", unknown: "No se sabe" },
    colResult: "Resultado",
    colLinks: "Conexiones",
    colWho: "Quién se conecta",
    colToday: "Hoy",
    colAfter: "Después",
    colWhy: "Por qué",
    inputs: "Datos usados",
    origins: { measured: "medido", modelled: "calculado", assumed: "supuesto" },
    causes: {
      none: "Casi no cambia.",
      bytes: "Hay que mandar más datos por un enlace lento.",
      round_trip: "La respuesta del servidor ya no cabe en el primer envío: hace falta un viaje de ida y vuelta más.",
      losses: "Más paquetes, así que se pierden y se reenvían más.",
      timeout: "La conexión tarda más de lo que el equipo está dispuesto a esperar.",
      split_hello: "El saludo necesita dos paquetes y algo en medio lo tira.",
      quic_mtu: "El enlace no lleva los paquetes de 1.200 bytes que necesita QUIC.",
      amplification: "El servidor QUIC tiene que esperar al cliente antes de mandar sus certificados.",
      profile_unknown: "No se sabe qué tipo de enlace es, así que tampoco el resultado.",
      profile_ambiguous:
        "Un satélite sin decir de qué tipo: el resultado cambia entre geoestacionario y de banda estrecha. Dilo en el archivo de alias.",
      already_fails: "Ya falla hoy, y sigue fallando después del cambio.",
      not_modelled: "El simulador aún no sabe calcular este protocolo.",
    },
    never: "no llega",
    note: "Tiempos calculados por el simulador (mediana hasta la primera respuesta). Cada dato de entrada dice si es medido, calculado o supuesto; los supuestos se pueden cambiar con --links.",
    loading: "Calculando…",
    failed: "No se pudo calcular",
    inputNames: {
      rtt_ms: "Ida y vuelta (ms)",
      down_mbps: "Bajada (Mbit/s)",
      up_mbps: "Subida (Mbit/s)",
      loss: "Paquetes perdidos",
      mtu: "Tamaño máximo de paquete (bytes)",
      timeout_s: "Espera máxima del equipo (s)",
      model_margin: "Margen por el error del modelo",
    },
  },
  en: {
    title: "What if I change it?",
    intro:
      "Pick a change of lock and see which connections stay the same, which get slower and which break. It is a prediction: Twinlock works it out with a model that was checked against real connections in a lab.",
    change: "Change",
    presets: {
      hybrid: "Only the new key exchange (X25519MLKEM768)",
      "hybrid-mldsa44": "New key exchange and ML-DSA-44 certificates",
      "hybrid-mldsa65": "New key exchange and ML-DSA-65 certificates",
      "hybrid-mldsa87-full": "New key exchange, ML-DSA-87 certificates and a long chain",
    },
    clientCert: "Machines also show their own certificate",
    splitHellos: "Something in between drops hellos that do not fit in one packet",
    headline: (total, c) =>
      `Of ${total} connections: ${c.works} stay fine, ${c.slower} get slower, ${c.breaks} break and ${c.unknown} not known`,
    results: { works: "Stays fine", slower: "Slower", breaks: "Breaks", unknown: "Not known" },
    colResult: "Result",
    colLinks: "Connections",
    colWho: "Who connects",
    colToday: "Today",
    colAfter: "After",
    colWhy: "Why",
    inputs: "Inputs",
    origins: { measured: "measured", modelled: "worked out", assumed: "assumed" },
    causes: {
      none: "Hardly changes.",
      bytes: "More data has to cross a slow link.",
      round_trip: "The server's answer no longer fits in the first flight: one more round trip.",
      losses: "More packets, so more of them are lost and sent again.",
      timeout: "The connection takes longer than the machine is willing to wait.",
      split_hello: "The hello needs two packets and something in between drops it.",
      quic_mtu: "The link cannot carry the 1,200-byte packets QUIC needs.",
      amplification: "The QUIC server must wait for the client before sending its certificates.",
      profile_unknown: "The kind of link is not known, so neither is the result.",
      profile_ambiguous:
        "A satellite link of unsaid kind: the result differs between geostationary and narrowband satellite. Say which in the alias file.",
      already_fails: "It already fails today, and still fails after the change.",
      not_modelled: "The simulator cannot work out this protocol yet.",
    },
    never: "never",
    note: "Times worked out by the simulator (median to the first answer). Every input says whether it was measured, worked out or assumed; the assumed ones can be changed with --links.",
    loading: "Working it out…",
    failed: "Could not work it out",
    inputNames: {
      rtt_ms: "Round trip (ms)",
      down_mbps: "Down (Mbit/s)",
      up_mbps: "Up (Mbit/s)",
      loss: "Packets lost",
      mtu: "Largest packet (bytes)",
      timeout_s: "How long the machine waits (s)",
      model_margin: "Room left for the model's error",
    },
  },
};

const RESULT_ORDER: Record<Result, number> = { breaks: 0, slower: 1, unknown: 2, works: 3 };
const SYMBOL: Record<Result, string> = { works: "✓", slower: "◷", breaks: "✕", unknown: "?" };

export function ResultTag({ result, label }: { result: Result; label: string }) {
  return (
    <span className={`result result-${result}`}>
      <span aria-hidden="true">{SYMBOL[result]}</span> {label}
    </span>
  );
}

function time(ms: number | null | undefined, never: string, lang: Lang): string {
  if (ms === null || ms === undefined) return never;
  if (ms >= 1000) return `${(ms / 1000).toLocaleString(lang, { maximumFractionDigits: 2 })} s`;
  return `${Math.round(ms).toLocaleString(lang)} ms`;
}

/** How many connections of each group of the map get each result (a group is a kind of link and of machine). */
export function marksFor(sim: Simulation): Map<string, Partial<Record<Result, number>>> {
  const marks = new Map<string, Partial<Record<Result, number>>>();
  for (const c of sim.cases) {
    const id = `${c.profile}|${c.kind ?? ""}`;
    const r = asResult(c.result);
    const counts = marks.get(id) ?? {};
    counts[r] = (counts[r] ?? 0) + c.links;
    marks.set(id, counts);
  }
  return marks;
}

export function WhatIf({
  twin,
  plan,
  t,
  lang,
  groupLabel,
}: {
  twin: Twin;
  plan: Plan;
  t: Texts;
  lang: Lang;
  groupLabel: (g: Group) => string;
}) {
  const w = WORDS[lang];
  const [choice, setChoice] = useState<Choice>({ change: "hybrid", clientCert: false, splitHellosDropped: false });
  const [sim, setSim] = useState<Simulation | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    setError(null);
    loadSimulation(choice, twin.summary.at).then(
      (s) => live && setSim(s),
      (err: unknown) => live && setError(err instanceof LoadError ? err.message : String(err)),
    );
    return () => {
      live = false;
    };
  }, [choice, twin.summary.at]);

  const marks = useMemo(() => (sim ? marksFor(sim) : undefined), [sim]);
  const cases = useMemo(
    () =>
      sim
        ? [...sim.cases].sort(
            (a, b) => RESULT_ORDER[asResult(a.result)] - RESULT_ORDER[asResult(b.result)] || b.links - a.links,
          )
        : [],
    [sim],
  );
  const total = sim ? Object.values(sim.counts).reduce((a, b) => a + b, 0) : 0;
  const counts = sim
    ? ({
        works: sim.counts.works ?? 0,
        slower: sim.counts.slower ?? 0,
        breaks: sim.counts.breaks ?? 0,
        unknown: sim.counts.unknown ?? 0,
      } satisfies Record<Result, number>)
    : null;
  const label = (c: SimCase) => groupLabel({ id: "", profile: c.profile, kind: c.kind ?? null, machines: 0, connections: 0 });

  return (
    <section className="whatif" aria-labelledby="whatif-title">
      <h2 id="whatif-title">{w.title}</h2>
      <p className="help">{w.intro}</p>
      <form className="toolbar" onSubmit={(e) => e.preventDefault()}>
        <label className="field grow">
          <span>{w.change}</span>
          <select
            value={choice.change}
            onChange={(e) => {
              const v = e.currentTarget.value;
              const preset = PRESETS.find((p) => p === v);
              if (preset) setChoice({ ...choice, change: preset });
            }}
            data-testid="whatif-change"
          >
            {PRESETS.map((p) => (
              <option key={p} value={p}>
                {w.presets[p]}
              </option>
            ))}
          </select>
        </label>
        <label className="chip">
          <input
            type="checkbox"
            checked={choice.clientCert}
            onChange={(e) => setChoice({ ...choice, clientCert: e.currentTarget.checked })}
          />
          {w.clientCert}
        </label>
        <label className="chip">
          <input
            type="checkbox"
            checked={choice.splitHellosDropped}
            onChange={(e) => setChoice({ ...choice, splitHellosDropped: e.currentTarget.checked })}
          />
          {w.splitHellos}
        </label>
      </form>
      {error !== null ? (
        <p className="status error" role="alert">
          <strong>{w.failed}.</strong> {error}
        </p>
      ) : sim === null || counts === null ? (
        <p className="status">{w.loading}</p>
      ) : (
        <>
          <p className="whatif-headline" data-testid="whatif-headline" aria-live="polite">
            {w.headline(total, counts)}
          </p>
          <p className="subline origin" data-testid="whatif-origin">
            {w.note}
          </p>

          <div className="table-wrap">
            <table className="connections whatif-table">
              <caption>{w.title}</caption>
              <thead>
                <tr>
                  <th scope="col">{w.colResult}</th>
                  <th scope="col">{w.colWho}</th>
                  <th scope="col" className="num">{w.colLinks}</th>
                  <th scope="col" className="num">{w.colToday}</th>
                  <th scope="col" className="num">{w.colAfter}</th>
                  <th scope="col">{w.colWhy}</th>
                </tr>
              </thead>
              <tbody>
                {cases.map((c) => (
                  <tr key={c.id} data-result={c.result}>
                    <td>
                      <ResultTag result={asResult(c.result)} label={w.results[asResult(c.result)]} />
                    </td>
                    <td>
                      {label(c)}
                      <span className="row-detail"> · {c.transport.toUpperCase()}</span>
                    </td>
                    <td className="num">{c.links}</td>
                    <td className="num">{c.today ? time(c.today.median_ms, w.never, lang) : "–"}</td>
                    <td className="num">{c.after ? time(c.after.median_ms, w.never, lang) : "–"}</td>
                    <td>
                      {w.causes[c.cause] ?? c.explanation}
                      {c.inputs.length > 0 && (
                        <details>
                          <summary>{w.inputs}</summary>
                          <ul className="inputs">
                            {c.inputs.map((n) => (
                              <li key={n.name}>
                                {w.inputNames[n.name] ?? n.name}: <strong>{n.value.toLocaleString(lang)}</strong>{" "}
                                <span className={`origin-tag origin-${n.origin}`}>{w.origins[n.origin] ?? n.origin}</span>
                                {n.source && <span className="source"> · {n.source}</span>}
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <MapView
            plan={plan}
            t={t}
            groupLabel={groupLabel}
            selectedGroup={null}
            onSelectGroup={() => {}}
            marks={marks}
            markLabel={(r) => w.results[r]}
          />
        </>
      )}
    </section>
  );
}
