// `make screenshots`: the pictures of the README, from the public demo, light and dark.
import { expect, test } from "@playwright/test";

const OUT = new URL("../../docs/assets/", import.meta.url).pathname;

for (const scheme of ["light", "dark"] as const) {
  test(`map, ${scheme}`, async ({ browser, baseURL }) => {
    const page = await browser.newPage({
      baseURL: baseURL ?? "",
      colorScheme: scheme,
      locale: "en-GB",
      viewport: { width: 1280, height: 860 },
      deviceScaleFactor: 2,
    });
    await page.goto("./");
    await expect(page.getByTestId("map")).toBeVisible();
    await page.screenshot({ path: `${OUT}ui-map-${scheme}.jpg`, type: "jpeg", quality: 78 });
    await page.close();
  });
}

test("sheet", async ({ browser, baseURL }) => {
  const page = await browser.newPage({
    baseURL: baseURL ?? "",
    locale: "en-GB",
    viewport: { width: 1280, height: 860 },
    deviceScaleFactor: 2,
  });
  await page.goto("./");
  await page.getByRole("link", { name: /^atm-switch/ }).first().click();
  await expect(page.getByRole("article")).toBeVisible();
  await page.screenshot({ path: `${OUT}ui-sheet.jpg`, type: "jpeg", quality: 78 });
  await page.close();
});

test("phone", async ({ browser, baseURL }) => {
  const page = await browser.newPage({
    baseURL: baseURL ?? "",
    locale: "es-ES",
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 2,
    isMobile: true,
    hasTouch: true,
  });
  await page.goto("./");
  await expect(page.getByTestId("headline")).toBeVisible();
  await page.screenshot({ path: `${OUT}ui-phone.jpg`, type: "jpeg", quality: 78 });
  await page.close();
});

test("what if", async ({ browser, baseURL }) => {
  const page = await browser.newPage({
    baseURL: baseURL ?? "",
    locale: "en-GB",
    viewport: { width: 1280, height: 1000 },
    deviceScaleFactor: 2,
  });
  await page.goto("./#/whatif");
  await page.getByTestId("whatif-change").selectOption("hybrid-mldsa87-full");
  await page.getByLabel("Machines also show their own certificate").check();
  await expect(page.getByTestId("whatif-headline")).toContainText("break");
  await page.getByTestId("whatif-headline").evaluate((e) => window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 24));
  await page.screenshot({ path: `${OUT}ui-whatif.jpg`, type: "jpeg", quality: 78 });
  await page.close();
});

test("satellites", async ({ browser, baseURL }) => {
  const page = await browser.newPage({
    baseURL: baseURL ?? "",
    locale: "en-GB",
    viewport: { width: 1280, height: 1000 },
    deviceScaleFactor: 2,
  });
  await page.goto("./#/satellite");
  await expect(page.getByTestId("satellite-headline")).toContainText("hours work");
  await page.getByTestId("satellite-headline").evaluate((e) => window.scrollTo(0, e.getBoundingClientRect().top + window.scrollY - 140));
  await page.screenshot({ path: `${OUT}ui-satellite.jpg`, type: "jpeg", quality: 78 });
  await page.close();
});
