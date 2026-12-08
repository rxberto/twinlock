import type { State } from "./data";

// Three locks told apart by shape, not only by colour:
// closed (post-quantum), open (classical) and with a question mark (unknown).
const SHACKLE = {
  pq: "M-5 0 V-5 A5 5 0 0 1 5 -5 V0",
  classical: "M-5 0 V-5 A5 5 0 0 1 5 -5 V-8", // lifted: the right leg is out
  unknown: "M-5 0 V-5 A5 5 0 0 1 5 -5 V0",
} as const;

export function LockShape({ state }: { state: State }) {
  return (
    <g className={`lock lock-${state}`}>
      <path
        d={SHACKLE[state]}
        className="lock-shackle"
        transform={state === "classical" ? "translate(0,-3)" : undefined}
        strokeDasharray={state === "unknown" ? "2.2 2" : undefined}
      />
      <rect x={-7.5} y={-0.5} width={15} height={12} rx={2} className="lock-body" />
      {state === "pq" && <circle cx={0} cy={5} r={1.8} className="lock-mark" />}
      {state === "unknown" && (
        <text x={0} y={9.2} textAnchor="middle" className="lock-mark lock-question">
          ?
        </text>
      )}
      {state === "classical" && <path d="M-2 5 H2" className="lock-slot" />}
    </g>
  );
}

/** The lock as a small picture inside text, with its name for screen readers (none when the text beside it already says it). */
export function Lock({ state, label, size = 18 }: { state: State; label: string; size?: number }) {
  return (
    <svg
      className="lock-icon"
      width={size}
      height={size}
      viewBox="-9 -12 18 24"
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}
    >
      <LockShape state={state} />
    </svg>
  );
}
