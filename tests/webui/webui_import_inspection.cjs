/* Original-file inspection and import round trips against the isolated harness. */
const assert = require("node:assert/strict");
const { chromium, webkit } = require(process.env.STUDIO_PLAYWRIGHT || "playwright");
const { metadataImage } = require("../support/webui_fixtures.cjs");
const base = process.env.STUDIO_TEST_URL;
if (!base) throw new Error("Set STUDIO_TEST_URL to an isolated WebUI harness.");
const prefix = `${base}/astrbot_plugin_image_studio/`;
const kinds = ["novelai-stealth", "novelai", "comfyui", "comfyui-webp", "a1111", "plain"];

async function verify(engine, browserType, width) {
  const browser = await browserType.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  const marker = `inspect-${engine}-${width}-${Date.now()}`;
  const errors = [], staging = [], reads = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("request", request => {
    if (/\/imports\/(prepare|upload\/)/.test(request.url())) staging.push(request.url());
    if (request.url().endsWith("/imports/inspect-image")) reads.push(request);
  });
  try {
    await page.goto(base);
    const frame = page.frames().find(item => item.url().includes("/ui/"));
    await frame.locator("#runtimeStatus").filter({ hasText: "已加载" }).waitFor({ state: "attached" });
    await frame.locator('[data-view="import"]').click();
    const before = (await (await page.request.get(prefix + "gallery/list")).json()).total;
    await frame.locator("#importFiles").setInputFiles(kinds.map(kind => metadataImage(kind, marker)));
    await frame.locator(".import-card").nth(kinds.length - 1).waitFor();
    await frame.locator("#confirmImportButton:not(:disabled)").waitFor();
    assert.equal(reads.length, kinds.length);
    assert.ok(reads.every(request => request.headers()["content-type"].startsWith("multipart/form-data")));
    assert.equal(staging.length, 0, "inspection must not prepare or stage imports");
    assert.equal((await (await page.request.get(prefix + "gallery/list")).json()).total, before);
    const cards = frame.locator(".import-card");
    assert.deepEqual(await cards.locator('[data-import-field="generation_engine"]').evaluateAll(fields => fields.map(field => field.value)), ["novelai", "novelai", "comfyui", "comfyui", "a1111", "unknown"]);
    assert.match(await cards.first().locator(".import-card-status").textContent(), /已识别 NovelAI/);
    assert.match(await cards.last().locator(".import-card-status").textContent(), /未识别到支持的生图参数/);
    for (let index = 0; index < kinds.length - 1; index++) {
      assert.ok(await cards.nth(index).locator('[data-import-field="prompt"]').inputValue());
      assert.ok(await cards.nth(index).locator('[data-import-field="model"]').inputValue());
      assert.match(await cards.nth(index).locator(".import-file-meta").textContent(), /96 × 128/);
    }
    await cards.first().locator('[data-import-field="prompt"]').fill(`${marker} manual prompt`);
    const committed = page.waitForResponse(response => /\/imports\/group\/[^/]+\/commit$/.test(response.url()));
    await frame.locator("#confirmImportButton").click();
    const result = await (await committed).json();
    assert.equal(result.generation_ids.length, kinds.length);
    await frame.locator(".import-card").waitFor({ state: "detached" });
    for (let index = 0; index < kinds.length; index++) {
      const detail = await (await page.request.get(prefix + `gallery/detail/${result.generation_ids[index]}?assets=0`)).json();
      assert.equal(detail.images[0].metadata.format, ["novelai", "novelai", "comfyui", "comfyui", "a1111", "unknown"][index]);
      if (index === 0) {
        assert.equal(detail.original_prompt, `${marker} manual prompt`);
        assert.equal(detail.images[0].metadata.normalized.prompt, "synthetic mountains");
        assert.equal(detail.images[0].metadata.normalized.seed, 1234);
      }
    }

    await page.route("**/imports/inspect-image", route => route.fulfill({ status: 503, json: { message: "测试读取服务暂时不可用" } }));
    await frame.locator("#importFiles").setInputFiles(metadataImage("plain", marker + "-failed"));
    await frame.locator("#confirmImportButton:not(:disabled)").waitFor();
    assert.match(await cards.first().locator(".import-card-status").textContent(), /图片参数读取失败：测试读取服务暂时不可用/);
    assert.doesNotMatch(await cards.first().locator(".import-card-status").textContent(), /未识别到/);
    await frame.locator("#cancelImportButton").click();
    await page.unroute("**/imports/inspect-image");

    let release, entered;
    const gate = new Promise(resolve => { release = resolve; });
    const started = new Promise(resolve => { entered = resolve; });
    await page.route("**/imports/inspect-image", async route => { entered(); await gate; await route.continue(); });
    const pending = page.waitForResponse(response => response.url().endsWith("/imports/inspect-image"));
    await frame.locator("#importFiles").setInputFiles(metadataImage("novelai-stealth", marker + "-cancelled"));
    await started;
    assert.match(await cards.first().locator(".import-card-status").textContent(), /正在识别/);
    await cards.first().locator("[data-remove-import]").click();
    release(); await pending;
    await frame.waitForFunction(() => document.getElementById("importFiles").value === "");
    assert.equal(await cards.count(), 0, "late responses cannot restore a removed draft");
    assert.deepEqual(errors, []);
    console.log(`${engine} ${width}: original-byte inspection, stealth/PNG/EXIF parity, manual edits, failures and cancellation passed`);
  } finally { await browser.close(); }
}

(async () => {
  for (const [engine, browserType] of Object.entries({ chromium, webkit })) {
    if (process.env.STUDIO_BROWSER && process.env.STUDIO_BROWSER !== engine) continue;
    for (const width of [1440, 390]) await verify(engine, browserType, width);
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
