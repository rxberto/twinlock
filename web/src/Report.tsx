import { reportUrl } from "./data";
import type { Texts } from "./i18n";

export function Report({ t }: { t: Texts }) {
  return (
    <section className="report" aria-labelledby="report-title">
      <h2 id="report-title">{t.reportTitle}</h2>
      <p className="help">{t.reportHelp}</p>
      <p className="downloads">
        <a className="button" href={reportUrl("html")} download="informe-twinlock.html">
          {t.reportDownloadHtml}
        </a>
        <a className="button" href={reportUrl("md")} download="informe-twinlock.md">
          {t.reportDownloadMd}
        </a>
      </p>
      {/* No scripts, no forms, its own origin: the report is only looked at. */}
      <iframe
        className="report-frame"
        src={reportUrl("html")}
        title={t.reportFrame}
        sandbox=""
        referrerPolicy="no-referrer"
      />
    </section>
  );
}
