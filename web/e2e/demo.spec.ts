import { readFileSync } from "node:fs";
import { axeProblems, expect, test } from "./fixtures";

// What the page must say comes from the API's own files for the example bank,
// not from the interface: the interface only has to show it right.
const demo = (name: string): unknown =>
  JSON.parse(readFileSync(new URL(`../demo-public/demo/${name}.json`, import.meta.url), "utf8"));
const services = demo("services") as { id: string; machine: string; state: string; reasons: string[] }[];
const links = demo("links") as { service_id: string }[];
const summary = demo("summary") as { links_active: number };
const stateOf = new Map(services.map((s) => [s.id, s.state]));
// Every connection seen (the summary counts them with its own query), plus one
// for each service that only a probe saw: it has a lock too.
const linked = new Set(links.map((l) => l.service_id));
const unlinked = services.filter((s) => !linked.has(s.id));
const total = summary.links_active + unlinked.length;
const need =
  links.filter((l) => stateOf.get(l.service_id) !== "pq").length + unlinked.filter((s) => s.state !== "pq").length;
const escapeRegExp = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const serverBound = services.find((s) => s.state === "classical" && s.reasons.includes("server"));

test("reads the conclusion, opens a connection to change, sees why and downloads the report", async ({
  page,
}) => {
  if (!serverBound) throw new Error("the example bank has no classical service held back by its server");
  await page.goto("./");
  await expect(page.getByTestId("headline")).toHaveText(`De ${total} conexiones, ${need} necesitan candado nuevo`);
  await expect(page.getByTestId("origin")).toContainText("Cifras medidas");

  await page.getByRole("link", { name: new RegExp(`^${escapeRegExp(serverBound.machine)}`) }).first().click();
  const sheet = page.getByRole("article");
  await expect(sheet.getByRole("heading", { level: 2 })).toContainText(serverBound.machine);
  await expect(sheet).toContainText("Candado antiguo");
  await expect(sheet.getByText("Quién lo frena")).toBeVisible();
  await expect(sheet.getByText("El servidor.", { exact: true })).toBeVisible();
  await expect(sheet.getByText("Qué hacer")).toBeVisible();

  await page.getByRole("link", { name: "Informe" }).click();
  await expect(page.frameLocator("iframe").locator("h1")).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Descargar (HTML)" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("informe-twinlock.html");
  const path = await download.path();
  expect(readFileSync(path, "utf8")).toContain("<html");
});

test("a classical service only a probe saw keeps the headline from saying all is fine", async ({ page }) => {
  const service = (machine: string, state: string) => ({
    id: `${machine}|443/tcp/tls`, machine, machine_key: machine, port: 443, transport: "tcp", protocol: "tls",
    state, reasons: [state === "pq" ? "ok" : "server"], versions: ["TLS 1.3"], groups: [], certificate: null,
    profiles: [], clients: state === "pq" ? 1 : 0,
  });
  const twin = {
    summary: { at: "2026-11-30T00:00:00Z", forget_after_days: 30, links_active: 1, machines_active: 3,
      machines_inactive: 0, origins: { links_active: "measured" }, services: { pq: 1, classical: 1 } },
    services: [service("intranet.example", "pq"), service("core.example", "classical")],
    links: [{ client: "192.0.2.10", client_key: "c", client_kind: null, profile: "lan",
      service: "intranet.example TLS 443/tcp", service_id: "intranet.example|443/tcp/tls" }],
    priorities: [],
    changes: [],
  };
  await page.route("**/demo/*.json", (route) => {
    const name = new URL(route.request().url()).pathname.split("/").pop()?.replace(".json", "") ?? "";
    return route.fulfill({ json: twin[name as keyof typeof twin] });
  });
  await page.goto("./");
  await expect(page.getByTestId("headline")).toHaveText("De 2 conexiones, 1 necesita candado nuevo");
  await expect(page.getByText("Cuenta también 1 servicio visto solo por la sonda.")).toBeVisible();
});

test("on a phone the list comes before the map", async ({ page, isMobile }) => {
  await page.goto("./");
  const list = page.getByRole("heading", { name: "Conexiones", level: 2 });
  const map = page.getByRole("heading", { name: /Quién se conecta a qué/ });
  if (isMobile) {
    await expect(list).toBeVisible();
    const [a, b] = await Promise.all([list.boundingBox(), map.boundingBox()]);
    expect(a && b && a.y < b.y).toBe(true);
  } else {
    await expect(map).toBeVisible();
    await expect(list).toHaveCount(0);
  }
});

test("speaks English to an English browser", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ locale: "en-GB", baseURL: baseURL ?? "" });
  const page = await context.newPage();
  await page.goto("./");
  await expect(page.getByTestId("headline")).toHaveText(`Of ${total} connections, ${need} need a new lock`);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await context.close();
});

test("filters, searches and sorts", async ({ page }) => {
  await page.goto("./#/connections");
  const rows = page.locator("table.connections tbody tr");
  await expect(rows).toHaveCount(services.length);

  await page.getByRole("checkbox", { name: "Candado nuevo" }).uncheck();
  const notPq = services.filter((s) => s.state !== "pq").length;
  await expect(rows).toHaveCount(notPq);

  await page.getByRole("searchbox").fill("payroll");
  await expect(rows).toHaveCount(services.filter((s) => s.state !== "pq" && s.machine.includes("payroll")).length);
  await page.getByRole("searchbox").fill("");

  const header = page.getByRole("columnheader", { name: /Conexiones/ });
  await header.getByRole("button").click();
  await expect(header).toHaveAttribute("aria-sort", "descending");
  const counts = await page.locator("table.connections tbody td.num:nth-of-type(3)").allTextContents();
  const numbers = counts.map(Number);
  expect(numbers).toEqual([...numbers].sort((a, b) => b - a));
});

test("no serious accessibility problems on any screen", async ({ page, watch }) => {
  // axe tries to run its script inside the report's frame too; the sandbox
  // stops it, which is what the sandbox is for. The report has no script of its own.
  watch.allow(/^Blocked script execution in '[^']*\/report\.html' because the document's frame is sandboxed/);
  for (const hash of ["#/", "#/connections", "#/open", "#/report"]) {
    await page.goto(`./${hash}`);
    await expect(page.getByTestId("headline")).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await axeProblems(page), hash).toEqual([]);
  }
  await page.goto("./#/");
  await page.getByRole("link", { name: /^atm-switch/ }).first().click();
  await page.getByText("Detalle técnico").click();
  expect(await axeProblems(page), "sheet").toEqual([]);
});

test("works with the keyboard alone", async ({ page, isMobile }) => {
  test.skip(isMobile, "a phone has no keyboard");
  await page.goto("./");
  await expect(page.getByTestId("headline")).toBeVisible();

  // The first Tab reaches the skip link, which takes the focus to the content.
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Saltar al contenido" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();

  // A group of the map is a button: Space selects it.
  const group = page.getByRole("button", { name: /^Cajeros · 4G/ });
  for (let i = 0; i < 40 && !(await group.evaluate((e) => e === document.activeElement)); i++) {
    await page.keyboard.press("Tab");
  }
  await expect(group).toBeFocused();
  await page.keyboard.press("Space");
  await expect(group).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("Space");
  await expect(group).toHaveAttribute("aria-pressed", "false");

  // Then a service, with Enter, opens its sheet.
  let name = "";
  for (let i = 0; i < 20; i++) {
    await page.keyboard.press("Tab");
    name = await page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? "");
    if (name.includes("Candado antiguo")) break;
  }
  expect(name).toContain("Candado antiguo");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("article").getByText("Quién lo frena")).toBeVisible();
  await expect(page.locator("main")).toBeFocused();
});

test("the demo does not pretend to read captures", async ({ page }) => {
  await page.goto("./#/open");
  await expect(page.getByText(/La demo no lee capturas/)).toBeVisible();
  await expect(page.locator("input[type=file]")).toHaveCount(0);
});

test("a map of 500 services moves smoothly", async ({ page, isMobile }) => {
  test.skip(isMobile, "measured once, on the desktop map");
  const big = syntheticTwin(500, 3000);
  await page.route("**/demo/*.json", (route) => {
    const name = new URL(route.request().url()).pathname.split("/").pop()?.replace(".json", "") ?? "";
    return route.fulfill({ json: big[name as keyof typeof big] });
  });
  await page.goto("./");
  await expect(page.getByTestId("headline")).toHaveText(/De 3000 conexiones/);
  const map = page.getByTestId("map");
  await expect(map.locator("a")).toHaveCount(500);
  const box = await map.boundingBox();
  if (!box) throw new Error("no map");

  await page.evaluate(() => {
    const w = window as unknown as { frames_: number[]; stop_: boolean };
    w.frames_ = [];
    w.stop_ = false;
    const tick = (t: number) => {
      w.frames_.push(t);
      if (!w.stop_) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
  // Drag from the empty corner above the groups: that moves the whole plan.
  await page.mouse.move(box.x + 8, box.y + 8);
  await page.mouse.down();
  await page.mouse.move(box.x + 408, box.y + 308, { steps: 60 });
  await page.mouse.up();
  const frames = await page.evaluate(() => {
    const w = window as unknown as { frames_: number[]; stop_: boolean };
    w.stop_ = true;
    return w.frames_;
  });
  const gaps = frames.slice(1).map((t, i) => t - (frames[i] ?? t));
  const sorted = [...gaps].sort((a, b) => a - b);
  const p95 = sorted[Math.floor(sorted.length * 0.95)] ?? Infinity;
  const transform = await map.locator("g").first().getAttribute("transform");
  expect(transform, "the plan moved").toMatch(/translate\((?!0 0\))/);
  expect(gaps.length, "frames drawn while dragging").toBeGreaterThan(10);
  expect(p95, "95% of frames within 50 ms (20 frames a second or better)").toBeLessThan(50);
});

test("zoom buttons change the scale and Fit puts it back", async ({ page }) => {
  await page.goto("./");
  const layer = page.getByTestId("map").locator("g").first();
  await page.getByRole("button", { name: "Acercar" }).click();
  await expect(layer).toHaveAttribute("transform", /scale\(1\.25\)/);
  await page.getByRole("button", { name: "Encajar" }).click();
  await expect(layer).toHaveAttribute("transform", "translate(0 0) scale(1)");
});

/** A made-up network of documentation addresses and .example names. */
function syntheticTwin(serviceCount: number, linkCount: number) {
  const profiles = ["lan", "fibre", "4g", "5g", "satellite", "internet"];
  const kinds = [null, "atm", "provider"];
  const states = ["classical", "unknown", "pq"];
  const svc = Array.from({ length: serviceCount }, (_, i) => {
    const machine = `svc${i}.example`;
    return {
      id: `${machine}|443/tcp/tls`,
      machine,
      machine_key: `m${i}`,
      port: 443,
      transport: "tcp",
      protocol: "tls",
      state: states[i % 3],
      reasons: [["server", "ok", "unknown"][i % 3]],
      versions: ["TLS 1.3"],
      groups: ["x25519"],
      certificate: null,
      profiles: [],
      clients: 0,
    };
  });
  const lnk = Array.from({ length: linkCount }, (_, i) => {
    const s = svc[(i * 7) % serviceCount];
    if (!s) throw new Error("unreachable");
    s.clients += 1;
    return {
      client: `192.0.2.${i % 250}`,
      client_key: `c${i % 900}`,
      client_kind: kinds[i % kinds.length] ?? null,
      service: `${s.machine} TLS 443/tcp`,
      service_id: s.id,
      profile: profiles[i % profiles.length],
      state: s.state,
      first_seen: "2026-11-01T00:00:00Z",
      last_seen: "2026-11-30T00:00:00Z",
    };
  });
  return {
    summary: {
      at: "2026-11-30T00:00:00Z",
      forget_after_days: 30,
      links_active: linkCount,
      machines_active: 900,
      machines_inactive: 0,
      origins: {},
      services: { classical: 167, unknown: 167, pq: 166 },
    },
    services: svc,
    links: lnk,
    priorities: [],
    changes: [],
  };
}

test("what if I change it: the counts, the breaking links and every input's origin", async ({ page }) => {
  // The expected counts come from the API's own answer for the example bank.
  const sim = demo("simulate-hybrid-mldsa87-full-1-0") as {
    counts: Record<string, number>;
    cases: { profile: string; result: string }[];
  };
  const c = { works: 0, slower: 0, breaks: 0, unknown: 0, ...sim.counts };
  const total = c.works + c.slower + c.breaks + c.unknown;
  expect(c.breaks).toBeGreaterThan(0);

  await page.goto("./");
  await page.getByRole("link", { name: "¿Y si lo cambio?" }).first().click();
  await expect(page.getByTestId("whatif-headline")).toContainText("se rompen");
  await page.getByTestId("whatif-change").selectOption("hybrid-mldsa87-full");
  await page.getByLabel("Los equipos también enseñan su certificado").check();
  await expect(page.getByTestId("whatif-headline")).toHaveText(
    `De ${total} conexiones: ${c.works} siguen bien, ${c.slower} van más lentas, ${c.breaks} se rompen y ${c.unknown} no se sabe`,
  );
  await expect(page.getByTestId("whatif-origin")).toContainText("Tiempos calculados por el simulador");
  // The cash machines on narrowband satellite: marked on the map, with a symbol and a word.
  const broken = page.locator('[data-mark="breaks"]').first();
  await expect(broken).toHaveAttribute("aria-label", /Se rompe: \d+/);
  await expect(broken).toContainText("✕");
  const row = page.locator('tr[data-result="breaks"]').first();
  await expect(row).toContainText("satélite para máquinas");
  await row.getByText("Datos usados").click();
  await expect(row).toContainText("medido");
  await expect(row).toContainText("supuesto");
  expect(await axeProblems(page)).toEqual([]);
});

test("satellites: hours that work, hours that do not, and why", async ({ page }) => {
  // The expected hours come from the API's own answer for the example bank.
  const view = demo("satellite-hybrid-0") as {
    networks: { low_orbit: { hours: { result: string }[] } | null }[];
  };
  const low = view.networks.find((n) => n.low_orbit)?.low_orbit;
  expect(low).toBeTruthy();
  const works = low!.hours.filter((h) => h.result === "works").length;
  expect(works).toBeGreaterThan(0);
  expect(works).toBeLessThan(24);

  await page.goto("./#/satellite");
  await expect(page.getByTestId("satellite-headline")).toHaveText(`${works} horas funcionan y ${24 - works} no`);
  await expect(page.locator('tr[data-result="no_link"]').first()).toContainText("No pasa ningún satélite");
  await expect(page.locator('tr[data-result="works"]').first()).toContainText("el saludo tarda");
  await expect(page.getByText(/Satélite geoestacionario a [\d.,]+ km/)).toBeVisible();
  // ML-DSA-65: connections that start late in a pass no longer finish; resuming sessions fixes it.
  await page.getByTestId("satellite-change").selectOption("hybrid-mldsa65");
  await expect(page.locator('tr[data-result="partial"]').first()).toContainText("ya no acaban a tiempo");
  await expect(page.getByTestId("satellite-remedy")).toContainText("Recomendado");
  // A change too big for the machine's wait: every hour with a satellite breaks, and no fix on the list helps.
  await page.getByTestId("satellite-change").selectOption("hybrid-mldsa87-full");
  await page.getByLabel("Los equipos también enseñan su certificado").check();
  await expect(page.locator('tr[data-result="breaks"]').first()).toContainText("el cajero espera 60 s");
  await expect(page.getByTestId("satellite-remedy")).toContainText("Ninguno de estos arreglos");
  expect(await axeProblems(page)).toEqual([]);
});

test("the demo has no chat, and says why", async ({ page }) => {
  await page.goto("./#/chat");
  await expect(page.getByTestId("chat-off")).toContainText("solo funciona en tu equipo");
  expect(await axeProblems(page)).toEqual([]);
});

test("a shared link to the demo shows a title, a description and a picture", async ({ page, request }) => {
  await page.goto("./");
  const content = (selector: string) => page.locator(selector).getAttribute("content");
  expect(await content('meta[property="og:title"]')).toContain("Twinlock");
  expect(await content('meta[property="og:description"]')).toContain("post-quantum");
  expect(await content('meta[name="twitter:card"]')).toBe("summary_large_image");
  const image = await content('meta[property="og:image"]');
  expect(image).toBe("https://rxberto.github.io/twinlock/social-preview.png");
  // The same picture is part of this build (the test fetches it here, not from GitHub).
  const local = await request.get("./social-preview.png");
  expect(local.ok()).toBe(true);
  expect(local.headers()["content-type"]).toContain("image/png");
});
