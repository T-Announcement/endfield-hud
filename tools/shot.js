// Headless screenshot + layout probe for the HUD using the bundled playwright-core.
const path = require("path");
const { chromium } = require("C:/Users/Announcement/.dsh/profiles/desktop/node_modules/playwright-core");

const root = path.resolve(__dirname, "..");
const out = process.argv[2] || path.join(root, "docs", "preview.png");
const width = parseInt(process.argv[3] || "1680", 10);
const height = parseInt(process.argv[4] || "1050", 10);
const waitMs = parseInt(process.argv[5] || "9000", 10);

(async () => {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
    args: ["--hide-scrollbars", "--disable-gpu", "--force-device-scale-factor=1"],
  });
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  const logs = [];
  page.on("console", (msg) => logs.push(`[${msg.type()}] ${msg.text()}`));
  page.on("pageerror", (err) => logs.push(`[pageerror] ${err.stack || err.message}`));
  await page.goto("http://127.0.0.1:8765/", { waitUntil: "domcontentloaded", timeout: 20000 });
  await page.waitForTimeout(waitMs);
  const metrics = await page.evaluate(() => ({
    body: [document.body.scrollWidth, document.body.scrollHeight],
    doc: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
    viewport: [window.innerWidth, window.innerHeight],
    panels: Array.from(document.querySelectorAll(".panel")).map((el) => {
      const r = el.getBoundingClientRect();
      return [el.className, Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height),
        el.scrollHeight > el.clientHeight + 1 ? "overflow" : "ok"];
    }),
  }));
  await page.screenshot({ path: out, fullPage: false });
  console.log(JSON.stringify({ out, metrics, logs }, null, 2));
  await browser.close();
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
