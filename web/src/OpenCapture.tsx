import { useRef, useState } from "react";
import { asState, DEMO, LoadError, type Scanned, scanCapture } from "./data";
import { explain, type Lang, type Texts } from "./i18n";
import { Lock } from "./Lock";

type Status =
  | { kind: "idle" }
  | { kind: "reading"; name: string }
  | { kind: "done"; name: string; connections: Scanned[] }
  | { kind: "error"; name: string; message: string };

export function OpenCapture({ t, lang }: { t: Texts; lang: Lang }) {
  const [status, setStatus] = useState<Status>({ kind: "idle" });
  const [over, setOver] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const read = async (file: File) => {
    setStatus({ kind: "reading", name: file.name });
    try {
      const result = await scanCapture(file);
      setStatus({ kind: "done", name: file.name, connections: result.connections });
    } catch (err) {
      const message = err instanceof LoadError ? err.message : String(err);
      setStatus({ kind: "error", name: file.name, message });
    }
  };

  if (DEMO) {
    return (
      <section className="open" aria-labelledby="open-title">
        <h2 id="open-title">{t.dropTitle}</h2>
        <p className="notice">{t.dropDemo}</p>
      </section>
    );
  }

  return (
    <section className="open" aria-labelledby="open-title">
      <h2 id="open-title">{t.dropTitle}</h2>
      <div
        className={`dropzone${over ? " over" : ""}`}
        data-testid="dropzone"
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          const file = e.dataTransfer.files[0];
          if (file) void read(file);
        }}
      >
        <p>{t.dropHelp}</p>
        <button type="button" onClick={() => input.current?.click()}>
          {t.dropChoose}
        </button>
        <input
          ref={input}
          type="file"
          accept=".pcap,.pcapng,.cap"
          hidden
          data-testid="file-input"
          onChange={(e) => {
            const file = e.currentTarget.files?.[0];
            if (file) void read(file);
            e.currentTarget.value = "";
          }}
        />
      </div>
      <div aria-live="polite" className="drop-status">
        {status.kind === "reading" && <p>{t.dropReading}</p>}
        {status.kind === "error" && (
          <p className="error" role="alert">
            <strong>
              {t.dropError} {status.name}.
            </strong>{" "}
            {status.message}
          </p>
        )}
        {status.kind === "done" && (
          <>
            <h3>
              {status.name}: {t.dropResult(status.connections.length)}
            </h3>
            {status.connections.length === 0 ? (
              <p>{t.dropNone}</p>
            ) : (
              <div className="table-wrap">
                <table className="connections" data-testid="scan-result">
                  <thead>
                    <tr>
                      <th scope="col">{t.colServer}</th>
                      <th scope="col">{t.colState}</th>
                      <th scope="col">{t.colClient}</th>
                      <th scope="col">{t.colWhy}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {status.connections.map((c, i) => {
                      const state = asState(c.state);
                      return (
                        <tr key={i}>
                          <th scope="row">
                            {c.sni ?? c.server} {c.protocol.toUpperCase()} {c.port}
                          </th>
                          <td>
                            <span className="state">
                              <Lock state={state} label="" />
                              {t.states[state]}
                            </span>
                          </td>
                          <td>{c.client}</td>
                          <td>{explain(lang, [c.reason]).what}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}
