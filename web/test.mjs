import { chromium } from "playwright";
import { globSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: process.env.CHROME_CHANNEL });
try {
  const page = await browser.newPage({ reducedMotion: "reduce" });
  const base = "https://gutted.dev";
  await page.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.origin !== base) return route.abort();
    return route.fulfill({
      path:
        "dist" +
        url.pathname +
        (url.pathname.endsWith("/") ? "index.html" : ""),
    });
  });
  const errors = new Set();
  page.on("pageerror", (err) => errors.add(err.message));
  for (const file of globSync("**/index.html", { cwd: "dist" })) {
    const url =
      base + "/" + file.replaceAll("\\", "/").replace("index.html", "");
    await page.goto(url);
    for (const href of await page
      .locator("a")
      .evaluateAll((nodes) => nodes.map((a) => a.href))) {
      if (!href.startsWith(base)) continue;
      const target = new URL(href);
      const html = readFileSync(
        "dist" + target.pathname + "index.html",
        "utf8",
      );
      if (target.hash && !html.includes('id="' + target.hash.slice(1) + '"'))
        errors.add(href);
    }
    for (const width of [1280, 375]) {
      await page.setViewportSize({ width, height: 850 });
      await page.evaluate(() => document.fonts.ready);
      if (
        await page.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        )
      )
        errors.add(url + " overflow " + width);
    }
  }
  await page.goto(base + "/");
  await page.getByLabel("Next plate").click();
  assert.equal(
    await page.locator("figure img").getAttribute("src"),
    "/lungs.webp",
  );
  await page.getByLabel("Previous plate").click();
  assert.equal(
    await page.locator("figure img").getAttribute("src"),
    "/heart.webp",
  );
  const trace = page.locator(".trace");
  assert.equal(await trace.evaluate((el) => el.getAnimations().length), 0);
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await page.locator(".plate.loaded.visible").waitFor();
  assert.equal(
    await trace.evaluate((el) => el.getAnimations()[0].playState),
    "running",
  );
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  assert.deepEqual([...errors], []);
} finally {
  await browser.close();
}
