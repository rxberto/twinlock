import { readFileSync } from "node:fs";
import type { Page } from "@playwright/test";
import { axeProblems, expect, test } from "./fixtures";

// The server name an attacker chose (web/e2e/data/hostile-probe.json).
const HOSTILE = `<img src=x onerror="document.title='pwned'">.example`;

// What the example capture holds comes from examples/office.json, whose verdicts
// were set by how the connections were configured, not by Twinlock's reader.
const office = JSON.parse(readFileSync(new URL("../../examples/office.json", import.meta.url), "utf8")) as {
  connections: { state: string }[];
};
const OFFICE = new URL("../../examples/office.pcapng", import.meta.url);

/** Drop a file on the drop zone the way a browser does, with a DataTransfer. */
async function drop(page: Page, name: string, bytes: Buffer) {
  const transfer = await page.evaluateHandle(
    ({ name, data }) => {
      const t = new DataTransfer();
      t.items.add(new File([new Uint8Array(data)], name, { type: "application/octet-stream" }));
      return t;
    },
    { name, data: [...bytes] },
  );
  const zone = page.getByTestId("dropzone");
  await zone.dispatchEvent("dragover", { dataTransfer: transfer });
  await zone.dispatchEvent("drop", { dataTransfer: transfer });
}

test("a server name with HTML in it shows as text", async ({ page }) => {
  await page.goto("/#/connections");
  const cell = page.getByRole("rowheader", { name: `${HOSTILE} TLS 443/tcp` });
  await expect(cell).toBeVisible();
  await expect(page.locator("main img")).toHaveCount(0);

  await cell.getByRole("link").click();
  await expect(page.getByRole("heading", { level: 2 })).toHaveText(`${HOSTILE} TLS 443/tcp`);
  await page.getByText("Detalle técnico").click();
  await expect(page.locator("main b")).toHaveCount(0);
  await expect(page.locator("main img")).toHaveCount(0);
  expect(await page.title()).toBe("Twinlock");
});

test("dropping the example capture shows what it holds", async ({ page }) => {
  await page.goto("/#/open");
  await drop(page, "office.pcapng", readFileSync(OFFICE));
  const n = office.connections.length;
  await expect(page.getByRole("heading", { name: `office.pcapng: ${n} conexiones encontradas` })).toBeVisible();
  const rows = page.getByTestId("scan-result").locator("tbody tr");
  await expect(rows).toHaveCount(n);
  for (const [state, label] of [
    ["pq", "Candado nuevo"],
    ["classical", "Candado antiguo"],
    ["unknown", "No se sabe"],
  ] as const) {
    const expected = office.connections.filter((c) => c.state === state).length;
    const cell = page.locator("td .state", { hasText: new RegExp(`${label}$`) });
    await expect(rows.filter({ has: cell }), state).toHaveCount(expected);
  }
});

test("choosing the capture with the button works the same", async ({ page }) => {
  await page.goto("/#/open");
  await page.getByTestId("file-input").setInputFiles(OFFICE.pathname);
  await expect(page.getByTestId("scan-result").locator("tbody tr")).toHaveCount(office.connections.length);
});

test("a corrupt capture gives a clear error", async ({ page }) => {
  await page.goto("/#/open");
  await drop(page, "broken.pcap", Buffer.from("this is not a capture at all, just words"));
  const alert = page.getByRole("alert");
  await expect(alert).toContainText("No se ha podido leer broken.pcap");
  await expect(alert).toContainText("not a capture Twinlock can read");
  await expect(page.getByTestId("scan-result")).toHaveCount(0);
});

test("the local report loads and downloads", async ({ page }) => {
  await page.goto("/#/report");
  await expect(page.frameLocator("iframe").locator("h1")).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Descargar (Markdown)" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("informe-twinlock.md");
  expect(readFileSync(await download.path(), "utf8")).toMatch(/^# /m);
});

test("the open-a-capture screen is accessible", async ({ page }) => {
  await page.goto("/#/open");
  await expect(page.getByTestId("dropzone")).toBeVisible();
  expect(await axeProblems(page)).toEqual([]);
  await drop(page, "office.pcapng", readFileSync(OFFICE));
  await expect(page.getByTestId("scan-result")).toBeVisible();
  expect(await axeProblems(page)).toEqual([]);
});

test("the page refuses to be framed and allows no inline script", async ({ request }) => {
  const response = await request.get("/");
  const csp = response.headers()["content-security-policy"] ?? "";
  expect(csp).toContain("frame-ancestors 'none'");
  expect(csp).toContain("script-src 'self'");
  expect(csp).not.toContain("unsafe-inline");
  expect(response.headers()["x-content-type-options"]).toBe("nosniff");
});
