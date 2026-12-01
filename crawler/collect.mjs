// 用 ego-browser 打开职点迷津列表页并抽取岗位卡片。
// 列表带查询参数时是客户端渲染，所以必须由浏览器执行 JS。
//
// 运行：ego-browser nodejs < crawler/collect.mjs
// 可通过 crawler/config.json 控制本轮处理数量（maxPerRun）与请求间隔。

const ROOT = "D:/Github项目/personal-agent-wt/p1-crawler";
const fs = await import("node:fs/promises");

const cfg = JSON.parse(
  await fs.readFile(`${ROOT}/crawler/config.json`, "utf8"),
);
const urls = JSON.parse(
  await fs.readFile(`${ROOT}/${cfg.urlsFile}`, "utf8"),
);

let progress = { index: 0 };
try {
  progress = JSON.parse(
    await fs.readFile(`${ROOT}/${cfg.progressFile}`, "utf8"),
  );
} catch {
  // 首次运行
}

const task = await taskSpace("crawl zhidianmijin jobs");
const page = task.page("p1");

const start = progress.index;
const end = Math.min(urls.length, start + cfg.maxPerRun);

let ok = 0;
let failed = 0;
let cardsTotal = 0;

for (let i = start; i < end; i += 1) {
  const item = urls[i];
  const record = {
    url: item.url,
    query: item.query,
    type: item.type,
    sort: item.sort,
    fetched_at: new Date().toISOString(),
    cards: [],
    error: null,
  };

  try {
    await page.goto(item.url, {
      waitUntil: "domcontentloaded",
      timeout: 45000,
    });
    await page.waitForSelector("[data-job-card]", { timeout: 15000 });
    record.cards = await page.evaluate(() =>
      [...document.querySelectorAll("[data-job-card]")].map((card) => ({
        href: card.querySelector("h3 a")?.getAttribute("href") || "",
        title: card.querySelector("h3 a")?.innerText.trim() || "",
        reqs: [...card.querySelectorAll('ul[aria-label="岗位要求"] li')].map(
          (li) => li.innerText.trim(),
        ),
        lines: card.innerText
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
      })),
    );
    ok += 1;
    cardsTotal += record.cards.length;
  } catch (err) {
    record.error = String(err).slice(0, 200);
    failed += 1;
  }

  await fs.appendFile(
    `${ROOT}/${cfg.outFile}`,
    `${JSON.stringify(record)}\n`,
    "utf8",
  );

  progress = { index: i + 1, updated_at: new Date().toISOString() };
  await fs.writeFile(
    `${ROOT}/${cfg.progressFile}`,
    JSON.stringify(progress),
    "utf8",
  );

  console.log(
    `${i + 1}/${urls.length} ${item.type}/${item.query}/${item.sort} cards=${record.cards.length}${record.error ? ` error=${record.error}` : ""}`,
  );

  await page.waitForTimeout(cfg.delayMs + Math.random() * 800);
}

console.log(
  JSON.stringify({
    done: progress.index,
    total: urls.length,
    ok,
    failed,
    cards: cardsTotal,
  }),
);
