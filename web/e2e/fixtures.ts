import AxeBuilder from "@axe-core/playwright";
import { test as base, expect, type Page } from "@playwright/test";

const LOCAL_HOSTS = new Set(["127.0.0.1", "localhost"]);

/**
 * Every test counts what leaves the machine and what goes wrong in the page:
 * a request to any host but this one, a script error or a blocked resource
 * (a Content Security Policy report) fails the test.
 */
interface Watch {
  offMachine: string[];
  problems: string[];
  /** Accept console errors that match, for this test only (say why where it is used). */
  allow: (pattern: RegExp) => void;
}

export const test = base.extend<{ watch: Watch }>({
  watch: [
    async ({ page }, use) => {
      const offMachine: string[] = [];
      const problems: string[] = [];
      const allowed: RegExp[] = [];
      page.on("request", (request) => {
        const url = new URL(request.url());
        if (url.protocol === "data:" || url.protocol === "blob:") return;
        if (!LOCAL_HOSTS.has(url.hostname)) offMachine.push(request.url());
      });
      // Nothing may reach another host, even if the page asked.
      await page.route(
        (url) => !["data:", "blob:"].includes(url.protocol) && !LOCAL_HOSTS.has(url.hostname),
        (route) => route.abort("blockedbyclient"),
      );
      page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
      page.on("console", (message) => {
        const text = message.text();
        // A 422 is the answer to the corrupt capture that a test drops on purpose.
        if (message.type() === "error" && !text.includes("422") && !allowed.some((a) => a.test(text))) {
          problems.push(`console: ${text}`);
        }
      });
      const watch = { offMachine, problems, allow: (pattern: RegExp) => allowed.push(pattern) };
      await use(watch);
      expect(offMachine, "requests that left the machine").toEqual([]);
      expect(problems, "errors in the page").toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

/** Serious or critical accessibility problems on the page as it stands. */
export async function axeProblems(page: Page): Promise<string[]> {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  return result.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => `${v.id}: ${v.help} (${v.nodes.map((n) => n.target.join(" ")).join(", ")})`);
}
