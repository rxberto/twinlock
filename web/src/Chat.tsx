// "Ask": questions about the twin answered by Claude, only when the user started
// Twinlock with `twinlock ui --chat`. Before anything is sent the page shows the
// question exactly as it will leave the machine, with every address and name
// replaced by a pseudonym; after each answer it shows every request as sent.
// Answers carry names from the network: they are only ever shown as text.

import { useEffect, useState } from "react";
import { askChat, type ChatAnswer, type ChatPreview, type ChatStatus, DEMO, LoadError, loadChatStatus, previewChat } from "./data";
import type { Lang } from "./i18n";

const MAX_QUESTION = 2000;

type Words = {
  title: string;
  intro: string;
  off: string;
  offDemo: string;
  turnOn: string;
  sends: string;
  question: string;
  placeholder: string;
  preview: string;
  ask: string;
  asking: string;
  newChat: string;
  willSend: string;
  pseudonyms: string;
  noPseudonyms: string;
  you: string;
  answer: string;
  tools: (names: string) => string;
  cost: (usd: string, spent: string, cap: string) => string;
  unsupported: (figures: string) => string;
  sent: (n: number) => string;
  model: (name: string) => string;
  loading: string;
  failed: string;
};

const WORDS: Record<Lang, Words> = {
  es: {
    title: "Preguntar",
    intro:
      "Haz preguntas sobre tu red en tus palabras. Las responde Claude, el modelo de Anthropic, consultando el gemelo con herramientas que solo leen: cada cifra sale de Twinlock.",
    off: "El chat está apagado. Todo lo demás funciona sin él.",
    offDemo: "En la demostración no hay chat: solo funciona en tu equipo, con tu propia cuenta de Anthropic.",
    turnOn: "Para encenderlo: twinlock ui --chat (con ant auth login hecho, o con ANTHROPIC_API_KEY).",
    sends: "Qué sale de este equipo",
    question: "Tu pregunta",
    placeholder: "¿Qué cambio primero? ¿Qué se rompe si activo ML-DSA-65?",
    preview: "Ver lo que se enviará",
    ask: "Preguntar",
    asking: "Pensando…",
    newChat: "Conversación nueva",
    willSend: "Así saldrá tu pregunta",
    pseudonyms: "Seudónimos (solo se ven aquí, nunca se envían)",
    noPseudonyms: "Tu pregunta no nombra ningún equipo ni dirección.",
    you: "Tú",
    answer: "Respuesta",
    tools: (names) => `Consultó: ${names}.`,
    cost: (usd, spent, cap) => `Costó ${usd} $; esta conversación lleva ${spent} $ de un máximo de ${cap} $ (precios supuestos).`,
    unsupported: (figures) =>
      `Cuidado: estas cifras no salen de ninguna herramienta: ${figures}. No te fíes de ellas.`,
    sent: (n) => `Lo que salió de este equipo (${n} ${n === 1 ? "envío" : "envíos"})`,
    model: (name) => `Modelo: ${name}.`,
    loading: "Cargando…",
    failed: "No se pudo responder",
  },
  en: {
    title: "Ask",
    intro:
      "Ask about your network in your own words. Claude, Anthropic's model, answers by looking at the twin with read-only tools: every figure comes from Twinlock.",
    off: "The chat is off. Everything else works without it.",
    offDemo: "The demo has no chat: it only works on your machine, with your own Anthropic account.",
    turnOn: "To turn it on: twinlock ui --chat (after ant auth login, or with ANTHROPIC_API_KEY).",
    sends: "What leaves this machine",
    question: "Your question",
    placeholder: "What do I change first? What breaks if I turn on ML-DSA-65?",
    preview: "See what will be sent",
    ask: "Ask",
    asking: "Thinking…",
    newChat: "New conversation",
    willSend: "Your question will leave as",
    pseudonyms: "Pseudonyms (shown only here, never sent)",
    noPseudonyms: "Your question names no machine or address.",
    you: "You",
    answer: "Answer",
    tools: (names) => `It looked at: ${names}.`,
    cost: (usd, spent, cap) => `It cost $${usd}; this conversation has spent $${spent} of at most $${cap} (assumed prices).`,
    unsupported: (figures) => `Careful: these figures come from no tool: ${figures}. Do not trust them.`,
    sent: (n) => `What left this machine (${n} ${n === 1 ? "request" : "requests"})`,
    model: (name) => `Model: ${name}.`,
    loading: "Loading…",
    failed: "No answer",
  },
};

function money(v: number, lang: Lang): string {
  return v.toLocaleString(lang === "es" ? "es-ES" : "en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

export function Chat({ lang }: { lang: Lang }) {
  const w = WORDS[lang];
  const [status, setStatus] = useState<ChatStatus | null>(null);
  const [question, setQuestion] = useState("");
  const [preview, setPreview] = useState<ChatPreview | null>(null);
  const [conversation, setConversation] = useState<string | null>(null);
  const [turns, setTurns] = useState<{ question: string; answer: ChatAnswer }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    loadChatStatus().then(
      (s) => live && setStatus(s),
      (err: unknown) => live && setError(err instanceof LoadError ? err.message : String(err)),
    );
    return () => {
      live = false;
    };
  }, []);

  const fail = (err: unknown) => setError(err instanceof LoadError ? err.message : String(err));

  const showPreview = () => {
    setError(null);
    previewChat(question, conversation).then(setPreview, fail);
  };

  const send = () => {
    const asked = question.trim();
    if (!asked || busy) return;
    setBusy(true);
    setError(null);
    askChat(asked, conversation).then(
      (a) => {
        setConversation(a.conversation);
        setTurns((t) => [...t, { question: asked, answer: a }]);
        setQuestion("");
        setPreview(null);
        setBusy(false);
      },
      (err: unknown) => {
        fail(err);
        setBusy(false);
      },
    );
  };

  const cap = status?.cap_usd?.value ?? 0;

  return (
    <section className="whatif chat" aria-labelledby="chat-title">
      <h2 id="chat-title">{w.title}</h2>
      <p className="help">{w.intro}</p>
      {!status && !error && <p className="status">{w.loading}</p>}
      {status && !status.enabled && (
        <div className="note" data-testid="chat-off">
          <p>{DEMO ? w.offDemo : w.off}</p>
          {!DEMO && (
            <p>
              <code>{w.turnOn}</code>
            </p>
          )}
          {!DEMO && status.sends && (
            <p>
              <strong>{w.sends}:</strong> {status.sends}
            </p>
          )}
        </div>
      )}
      {status?.enabled && (
        <>
          <p className="help">
            <strong>{w.sends}:</strong> {status.sends} {status.model ? w.model(status.model) : null}
          </p>
          <ol className="chat-turns" aria-live="polite">
            {turns.map((t, i) => (
              <li key={i} className="chat-turn">
                <p className="chat-question">
                  <strong>{w.you}:</strong> {t.question}
                </p>
                <div className="chat-answer" data-testid="chat-answer">
                  <strong>{w.answer}:</strong>
                  <p className="chat-text">{t.answer.answer}</p>
                </div>
                {t.answer.unsupported.length > 0 && (
                  <p className="status error" role="alert">
                    {w.unsupported(t.answer.unsupported.join(", "))}
                  </p>
                )}
                <p className="help">
                  {t.answer.tools.length > 0 && w.tools(t.answer.tools.map((c) => c.name).join(", "))}{" "}
                  {w.cost(money(t.answer.cost_usd.value, lang), money(t.answer.spent_usd.value, lang), money(cap, lang))}
                </p>
                <details>
                  <summary>{w.sent(t.answer.sent.length)}</summary>
                  <pre className="chat-sent" tabIndex={0}>
                    {JSON.stringify(t.answer.sent, null, 1)}
                  </pre>
                </details>
              </li>
            ))}
          </ol>
          <form
            className="chat-form"
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
          >
            <label className="field grow">
              <span>{w.question}</span>
              <textarea
                value={question}
                maxLength={MAX_QUESTION}
                rows={3}
                placeholder={w.placeholder}
                onChange={(e) => {
                  setQuestion(e.currentTarget.value);
                  setPreview(null);
                }}
                data-testid="chat-question"
              />
            </label>
            <div className="chat-buttons">
              <button type="button" onClick={showPreview} disabled={!question.trim() || busy}>
                {w.preview}
              </button>
              <button type="submit" disabled={!question.trim() || busy}>
                {busy ? w.asking : w.ask}
              </button>
              {turns.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    setConversation(null);
                    setTurns([]);
                  }}
                  disabled={busy}
                >
                  {w.newChat}
                </button>
              )}
            </div>
          </form>
          {preview && (
            <div className="note" data-testid="chat-preview">
              <p>
                <strong>{w.willSend}:</strong>
              </p>
              <pre className="chat-sent">{preview.question_sent}</pre>
              {Object.keys(preview.pseudonyms).length === 0 ? (
                <p>{w.noPseudonyms}</p>
              ) : (
                <table>
                  <caption>{w.pseudonyms}</caption>
                  <tbody>
                    {Object.entries(preview.pseudonyms).map(([token, real]) => (
                      <tr key={token}>
                        <th scope="row">{token}</th>
                        <td>{real}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          )}
        </>
      )}
      {error && (
        <p className="status error" role="alert">
          <strong>{w.failed}.</strong> {error}
        </p>
      )}
    </section>
  );
}
