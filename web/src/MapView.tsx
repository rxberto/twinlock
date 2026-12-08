import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Result, State } from "./data";
import type { Texts } from "./i18n";
import { LockShape } from "./Lock";
import type { Band, Group, Plan } from "./plan";

// What a simulated change does, worst first; a symbol and a number, never colour alone.
const MARK_ORDER: readonly Result[] = ["breaks", "slower", "unknown", "works"];
const MARK_SYMBOL: Record<Result, string> = { breaks: "✕", slower: "◷", unknown: "?", works: "✓" };

// Geometry of the plan, in SVG units.
const GROUP_X = 16;
const GROUP_W = 300;
const GROUP_H = 64;
const GROUP_GAP = 22;
const ROW_H = 34;
const LOCK_X = 700;
const TOP = 40;
const WIDTH = 1160;

interface View {
  k: number;
  x: number;
  y: number;
}

export function MapView({
  plan,
  t,
  groupLabel,
  selectedGroup,
  onSelectGroup,
  marks,
  markLabel,
}: {
  plan: Plan;
  t: Texts;
  groupLabel: (g: Group) => string;
  selectedGroup: string | null;
  onSelectGroup: (id: string | null) => void;
  /** What a simulated change does to each group (the "what if" page). */
  marks?: Map<string, Partial<Record<Result, number>>> | undefined;
  markLabel?: (r: Result) => string;
}) {
  const [hover, setHover] = useState<{ group?: string; service?: string } | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const layerRef = useRef<SVGGElement>(null);
  const view = useRef<View>({ k: 1, x: 0, y: 0 });

  const rowsHeight = plan.rows.length * ROW_H;
  const groupsHeight = plan.groups.length * (GROUP_H + GROUP_GAP);
  const height = TOP + Math.max(rowsHeight, groupsHeight) + 24;
  const groupTop = TOP + Math.max(0, (rowsHeight - groupsHeight) / 2);

  const groupY = useMemo(
    () => new Map(plan.groups.map((g, i) => [g.id, groupTop + i * (GROUP_H + GROUP_GAP)])),
    [plan.groups, groupTop],
  );
  const rowY = useMemo(
    () => new Map(plan.rows.map((r, i) => [r.service.id, TOP + i * ROW_H + ROW_H / 2])),
    [plan.rows],
  );
  const maxCount = Math.max(1, ...plan.bands.map((b) => b.count));

  // Pan and zoom write the transform straight to the layer: no re-render while moving.
  const apply = useCallback(() => {
    const v = view.current;
    layerRef.current?.setAttribute("transform", `translate(${v.x} ${v.y}) scale(${v.k})`);
  }, []);
  const zoom = useCallback(
    (factor: number, cx = WIDTH / 2, cy = 300) => {
      const v = view.current;
      const k = Math.min(6, Math.max(0.3, v.k * factor));
      v.x = cx - ((cx - v.x) * k) / v.k;
      v.y = cy - ((cy - v.y) * k) / v.k;
      v.k = k;
      apply();
    },
    [apply],
  );
  const reset = useCallback(() => {
    view.current = { k: 1, x: 0, y: 0 };
    apply();
  }, [apply]);
  useEffect(reset, [plan, reset]);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    let drag: { id: number; x: number; y: number } | null = null;
    let frame = 0;
    const scale = () => WIDTH / svg.getBoundingClientRect().width;
    const down = (e: PointerEvent) => {
      if (e.button !== 0 || (e.target as Element).closest("a,[role=button]")) return;
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY };
      svg.setPointerCapture(e.pointerId);
      svg.classList.add("dragging");
    };
    const move = (e: PointerEvent) => {
      if (!drag || e.pointerId !== drag.id) return;
      const s = scale();
      view.current.x += (e.clientX - drag.x) * s;
      view.current.y += (e.clientY - drag.y) * s;
      drag.x = e.clientX;
      drag.y = e.clientY;
      if (!frame) frame = requestAnimationFrame(() => ((frame = 0), apply()));
    };
    const up = (e: PointerEvent) => {
      if (drag && e.pointerId === drag.id) drag = null;
      svg.classList.remove("dragging");
    };
    const wheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return; // a plain wheel scrolls the page
      e.preventDefault();
      const r = svg.getBoundingClientRect();
      const s = scale();
      zoom(e.deltaY < 0 ? 1.15 : 1 / 1.15, (e.clientX - r.left) * s, (e.clientY - r.top) * s);
    };
    svg.addEventListener("pointerdown", down);
    svg.addEventListener("pointermove", move);
    svg.addEventListener("pointerup", up);
    svg.addEventListener("pointercancel", up);
    svg.addEventListener("wheel", wheel, { passive: false });
    return () => {
      svg.removeEventListener("pointerdown", down);
      svg.removeEventListener("pointermove", move);
      svg.removeEventListener("pointerup", up);
      svg.removeEventListener("pointercancel", up);
      svg.removeEventListener("wheel", wheel);
      cancelAnimationFrame(frame);
    };
  }, [apply, zoom]);

  const lit = (b: Band) =>
    hover === null
      ? selectedGroup === null || b.group === selectedGroup
      : b.group === hover.group || b.service === hover.service;

  return (
    <figure className="map" aria-labelledby="map-title">
      <figcaption>
        <h2 id="map-title">{t.mapTitle}</h2>
        <p className="help">{t.mapHelp}</p>
      </figcaption>
      <div className="map-tools" role="group" aria-label={t.mapTitle}>
        <button type="button" onClick={() => zoom(1.25)} aria-label={t.zoomIn}>
          +
        </button>
        <button type="button" onClick={() => zoom(0.8)} aria-label={t.zoomOut}>
          −
        </button>
        <button type="button" onClick={reset}>
          {t.zoomReset}
        </button>
      </div>
      {plan.rows.length === 0 ? (
        <p className="empty">{t.noMatch}</p>
      ) : (
        <div className="map-scroll">
        <svg
          ref={svgRef}
          className="map-canvas"
          viewBox={`0 0 ${WIDTH} ${height}`}
          preserveAspectRatio="xMidYMin meet"
          data-testid="map"
        >
          <g ref={layerRef}>
            <text x={GROUP_X} y={22} className="map-heading">
              {t.whoConnects.toUpperCase()}
            </text>
            <text x={LOCK_X - 12} y={22} className="map-heading">
              {t.toWhat.toUpperCase()}
            </text>
            <g className="bands" aria-hidden="true">
              {plan.bands.map((b) => {
                const y1 = (groupY.get(b.group) ?? 0) + GROUP_H / 2;
                const y2 = rowY.get(b.service) ?? 0;
                const x1 = GROUP_X + GROUP_W;
                const x2 = LOCK_X - 14;
                const w = 1.5 + 14 * Math.sqrt(b.count / maxCount);
                return (
                  <path
                    key={`${b.group}\n${b.service}`}
                    d={`M${x1} ${y1} C ${x1 + 180} ${y1}, ${x2 - 180} ${y2}, ${x2} ${y2}`}
                    className={`band band-${b.state}${lit(b) ? " lit" : ""}`}
                    strokeWidth={w}
                  />
                );
              })}
            </g>
            {plan.groups.map((g) => {
              const y = groupY.get(g.id) ?? 0;
              const label = groupLabel(g);
              const selected = selectedGroup === g.id;
              const counts = marks?.get(g.id);
              const shown = counts ? MARK_ORDER.filter((r) => (counts[r] ?? 0) > 0) : [];
              const mark = shown[0]; // the worst result in the group
              const markSymbols = counts ? shown.map((r) => `${MARK_SYMBOL[r]} ${counts[r] ?? 0}`).join(" ") : "";
              const markWords =
                counts && markLabel ? shown.map((r) => `${markLabel(r)}: ${counts[r] ?? 0}`).join(", ") : "";
              const markText = markSymbols ? `${markSymbols} (${markWords})` : "";
              return (
                <g
                  key={g.id}
                  className={`group${selected ? " selected" : ""}`}
                  transform={`translate(${GROUP_X} ${y})`}
                  role="button"
                  tabIndex={0}
                  aria-pressed={selected}
                  aria-label={`${label} ${t.machines(g.machines)} · ${t.connections(g.connections)}${markText ? ` · ${markText}` : ""}`}
                  data-mark={mark}
                  onClick={() => onSelectGroup(selected ? null : g.id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectGroup(selected ? null : g.id);
                    }
                  }}
                  onPointerEnter={() => setHover({ group: g.id })}
                  onPointerLeave={() => setHover(null)}
                  onFocus={() => setHover({ group: g.id })}
                  onBlur={() => setHover(null)}
                >
                  <rect width={GROUP_W} height={GROUP_H} rx={6} className="group-box" />
                  <text>
                    <tspan x={16} y={27} className="group-name">
                      {label}
                    </tspan>{" "}
                    <tspan x={16} y={48} className="group-count">
                      {t.machines(g.machines)} · {t.connections(g.connections)}
                    </tspan>
                  </text>
                  {counts && (
                    <text x={GROUP_W - 12} y={48} textAnchor="end" className="mark">
                      {shown.map((r, i) => (
                        <tspan key={r} className={`mark-${r}`}>
                          {`${MARK_SYMBOL[r]} ${counts[r] ?? 0}${i < shown.length - 1 ? " " : ""}`}
                        </tspan>
                      ))}
                    </text>
                  )}
                </g>
              );
            })}
            {plan.rows.map((r) => {
              const y = rowY.get(r.service.id) ?? 0;
              const state: State = r.state;
              const detail = `${r.service.protocol.toUpperCase()} ${r.service.port}${r.connections > 0 ? ` · ${r.connections}` : ""}`;
              const visible = `${r.service.machine} ${detail}`;
              return (
                <a
                  key={r.service.id}
                  href={`#/service/${encodeURIComponent(r.service.id)}`}
                  className={`row row-${state}`}
                  aria-label={`${visible}: ${t.states[state]}, ${t.connections(r.connections)}`}
                  onPointerEnter={() => setHover({ service: r.service.id })}
                  onPointerLeave={() => setHover(null)}
                  onFocus={() => setHover({ service: r.service.id })}
                  onBlur={() => setHover(null)}
                >
                  <rect x={LOCK_X - 14} y={y - ROW_H / 2 + 2} width={WIDTH - LOCK_X} height={ROW_H - 4} rx={4} className="row-hit" />
                  <g transform={`translate(${LOCK_X} ${y - 3})`} aria-hidden="true">
                    <LockShape state={state} />
                  </g>
                  <text x={LOCK_X + 18} y={y + 5} className="row-name">
                    {r.service.machine}
                    <tspan className="row-detail"> {detail}</tspan>
                  </text>
                </a>
              );
            })}
          </g>
        </svg>
        </div>
      )}
    </figure>
  );
}
