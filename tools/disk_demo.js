// Render memory/disk panel with 2, 4 and 7 mock disks for layout review.
// Uses the live HUD page/CSS; mock data lives only in this headless page.
const path = require("path");
const { chromium } = require("C:/Users/Announcement/.dsh/profiles/desktop/node_modules/playwright-core");

const root = path.resolve(__dirname, "..");
const cases = [
  { n: 2, disks: [["C:", 82], ["D:", 67]] },
  { n: 4, disks: [["C:", 82], ["D:", 83], ["E:", 67], ["F:", 45]] },
  { n: 7, disks: [["C:", 82], ["D:", 83], ["E:", 67], ["F:", 45], ["G:", 91], ["H:", 55], ["I:", 78]] },
];

(async () => {
  const browser = await chromium.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true,
    args: ["--hide-scrollbars", "--disable-gpu", "--force-device-scale-factor=1"],
  });
  const page = await browser.newPage({ viewport: { width: 1680, height: 1050 }, deviceScaleFactor: 2 });
  await page.goto("http://127.0.0.1:8765/", { waitUntil: "domcontentloaded", timeout: 20000 });
  await page.waitForTimeout(3500);

  for (const item of cases) {
    const info = await page.evaluate(({ n, disks }) => {
      const host = document.getElementById("disk-grid");
      const title = document.querySelector(".disk-title");
      title.textContent = `DISK / 硬盘 · ${n} DISKS (示例)`;
      host.style.setProperty("--disk-cols", String(Math.min(4, disks.length)));
      host.innerHTML = "";
      for (const [label, percent] of disks) {
        const card = document.createElement("div");
        card.className = "disk-item";
        const line = document.createElement("div");
        line.className = "disk-line";
        const name = document.createElement("span");
        name.className = "disk-name";
        name.textContent = label;
        const pct = document.createElement("b");
        pct.className = "disk-pct" + (percent >= 90 ? " danger" : "");
        pct.textContent = `${percent}%`;
        line.append(name, pct);
        const bar = document.createElement("div");
        bar.className = "disk-bar";
        const fill = document.createElement("i");
        fill.style.width = `${percent}%`;
        if (percent >= 90) fill.classList.add("danger");
        bar.appendChild(fill);
        card.append(line, bar);
        host.appendChild(card);
      }
      const panel = document.querySelector(".memory-panel");
      return { scroll: panel.scrollHeight, client: panel.clientHeight, width: panel.clientWidth };
    }, item);
    const out = path.join(root, "docs", `disk_demo_${item.n}.png`);
    await page.locator(".memory-panel").screenshot({ path: out });
    console.log(JSON.stringify({ out, n: item.n, ...info }));
  }
  await browser.close();
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
