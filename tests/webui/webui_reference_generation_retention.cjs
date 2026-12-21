/* Isolated browser generation replies; no upstream image service is called. */
const assert = require("node:assert/strict");
const playwright = require(process.env.STUDIO_PLAYWRIGHT || "playwright");
const base = process.env.STUDIO_TEST_URL;
if (!base) throw new Error("Set STUDIO_TEST_URL to an isolated WebUI harness.");

async function choose(frame, selector, value) {
  await frame.locator(selector).evaluate((input, next) => { input.value = next; input.dispatchEvent(new Event("change", { bubbles: true })); }, value);
}

async function verify(browser, width) {
  const page = await browser.newPage({ viewport: { width, height: 950 }, hasTouch: width < 600 });
  page.setDefaultTimeout(12000);
  const errors = [], requests = [], comfyRequests = [];
  let imageUrl, uploadCount = 0, pendingReply, responseStatus = 200, warning = "", job;
  page.on("pageerror", error => errors.push(error.message));
  await page.addInitScript(() => {
    let factory;
    Object.defineProperty(window, "ImageStudioLibrary", { configurable: true, get: () => factory, set(value) {
      factory = hooks => { window.__retentionState = hooks.state; return value(hooks); };
    } });
  });
  try {
    const bootstrap = await (await page.request.get(`${base}/astrbot_plugin_image_studio/studio/bootstrap`)).json();
    const template = bootstrap.models.find(model => model.model_ref === "natural:studio-image");
    bootstrap.providers.push({ id: "retention-comfy", name: "参考图测试工作流", kind: "comfyui", enabled: true });
    bootstrap.models.push({ ...template, id: "workflow", name: "参考图测试工作流", provider_id: "retention-comfy", provider_name: "参考图测试工作流", provider_kind: "comfyui", model_ref: "retention-comfy:workflow", prompt_required: true, parameters: {}, comfyui: { api_graph: {}, bindings: [], outputs: [] } });
    await page.route("**/studio/bootstrap", route => route.fulfill({ json: bootstrap }));
    await page.route("**/studio/reference/upload", route => route.fulfill({ json: { id: `reference-${++uploadCount}`, filename: `reference-${uploadCount}.png`, width: 32, height: 32, preview_data_url: imageUrl } }));
    const result = (provider = "参考图测试结果") => ({ provider_name: provider, model: "fixture", elapsed_ms: 1, images: [{ data_url: imageUrl }], ...(warning ? { warning } : {}) });
    await page.route("**/studio/generate", async route => {
      requests.push(route.request().postDataJSON());
      if (pendingReply) await pendingReply;
      await route.fulfill({ status: responseStatus, json: responseStatus === 200 ? result() : { message: "测试生成失败" } });
    });
    await page.route("**/comfy/jobs**", async route => {
      if (route.request().method() === "POST") {
        comfyRequests.push(route.request().postDataJSON());
        job = { id: `reference-job-${comfyRequests.length}`, model_name: "参考图测试工作流", status: "running", created_at: 1 };
        return route.fulfill({ json: { job } });
      }
      const id = new URL(route.request().url()).searchParams.get("id");
      return route.fulfill({ json: id ? { job } : { jobs: [] } });
    });
    await page.goto(base);
    const frame = page.frames().find(item => item.url().includes("/ui/"));
    await frame.locator("#runtimeStatus").filter({ hasText: "已加载" }).waitFor({ state: "attached" });
    imageUrl = await frame.evaluate(() => { const canvas = document.createElement("canvas"); canvas.width = 32; canvas.height = 32; canvas.getContext("2d").fillRect(0, 0, 32, 32); return canvas.toDataURL("image/png"); });
    const bytes = Buffer.from(imageUrl.split(",")[1], "base64");
    const upload = async () => {
      await frame.locator("#referenceUpload").setInputFiles({ name: "reference.png", mimeType: "image/png", buffer: bytes });
      await frame.waitForFunction(() => document.getElementById("referenceChooseButton").getAttribute("aria-busy") === "false");
    };
    const snapshot = () => frame.evaluate(() => structuredClone(window.__retentionState.references));
    const submit = async () => { await frame.locator("#generateButton").click(); await frame.waitForFunction(() => !document.getElementById("generateButton").disabled); };
    await frame.locator('[data-mode="img2img"]').click();
    await frame.locator("#prompt").fill("reference retention fixture");
    await choose(frame, '[data-model-parameter="quality"]', "high");
    await upload(); await upload();
    const initial = await snapshot();
    assert.equal(initial.length, 2);
    for (const outcome of ["success", "partial", "failure"]) {
      warning = outcome === "partial" ? "部分图片未生成" : "";
      responseStatus = outcome === "failure" ? 503 : 200;
      await submit();
      assert.deepEqual(await snapshot(), initial, `${outcome} keeps the existing references`);
      assert.deepEqual(requests.at(-1).reference_ids, initial.map(item => item.id));
      assert.equal(await frame.locator(".reference-item").count(), 2);
      assert.equal(await frame.locator('[data-model-parameter="quality"]').inputValue(), "high");
      if (outcome !== "success") await frame.locator("#generationError").filter({ hasText: outcome === "partial" ? warning : "测试生成失败" }).waitFor();
    }
    responseStatus = 200; warning = "";
    let release;
    pendingReply = new Promise(resolve => { release = resolve; });
    const started = page.waitForRequest(request => request.url().endsWith("/studio/generate"));
    await frame.locator("#generateButton").click(); await started;
    await frame.locator("[data-reference-index]").first().click(); await upload();
    await frame.locator("#prompt").fill("next generation prompt");
    await choose(frame, '[data-model-parameter="quality"]', "low");
    const edited = await snapshot();
    release(); pendingReply = null;
    await frame.waitForFunction(() => !document.getElementById("generateButton").disabled);
    assert.deepEqual(await snapshot(), edited, "late generation responses preserve references edited while running");
    assert.equal(await frame.locator("#prompt").inputValue(), "next generation prompt");
    assert.equal(await frame.locator('[data-model-parameter="quality"]').inputValue(), "low");
    await submit();
    assert.deepEqual(requests.at(-1).reference_ids, edited.map(item => item.id), "the next generation uses the current references without reuploading");
    await frame.locator("[data-reference-index]").first().click();
    const afterRemoval = await snapshot();
    await frame.locator('[data-mode="text2img"]').click();
    await frame.locator('[data-mode="img2img"]').click();
    assert.deepEqual(await snapshot(), afterRemoval, "mode switching retains its existing reference behavior");

    await choose(frame, "#modelChoice", "@comfy:retention-comfy");
    await choose(frame, "#comfyWorkflowChoice", "retention-comfy:workflow");
    for (const status of ["succeeded", "partial"]) {
      await submit();
      const submitted = await snapshot();
      assert.deepEqual(comfyRequests.at(-1).reference_ids, submitted.map(item => item.id));
      await upload();
      const nextReferences = await snapshot();
      job = { ...job, status, result: result(`工作流${status}`) };
      await frame.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
      await frame.locator("#resultMeta").filter({ hasText: `工作流${status}` }).waitFor();
      assert.deepEqual(await snapshot(), nextReferences, "asynchronous workflow completion preserves the current references");
    }
    assert.deepEqual(errors, []);
    console.log(`${width}: success, partial, failure, pending edits, repeat generation and asynchronous workflows retain references`);
  } finally { await page.close(); }
}

(async () => {
  const browser = await playwright[process.env.STUDIO_BROWSER || "chromium"].launch({ headless: true });
  try { for (const width of [1440, 390]) await verify(browser, width); }
  finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
