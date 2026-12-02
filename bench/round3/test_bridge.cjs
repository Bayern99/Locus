// Run against a local palace.py serve instance with Playwright and Chrome.
const {chromium} = require("playwright");
const {execFileSync} = require("node:child_process");
const assert = require("node:assert/strict");

async function check() {
  const url = "http://127.0.0.1:" + Number(process.argv[2]);
  const current = await fetch(url + "/api/topic?id=held-bells").then(r => r.json());
  const ensemble = current.places.find(p => p.id === "ensemble");
  const query = "Any indications of ensembles";
  const ref = "r-f21dc4a3e1-p92";
  const reason = ensemble.reasoning.basis.find(b => b.ref === ref).reason;
  const lookup = q => JSON.parse(execFileSync(process.execPath,
    [require.resolve("../../engine/lookup.mjs"), q, "1"], {input:JSON.stringify(current)}));
  assert.equal(lookup(query).places[0].id, "ensemble");
  assert.equal(lookup(query).places[0].match, ref);
  assert.equal(lookup(reason).places[0].id, "ensemble");
  const browser = await chromium.launch({channel:"chrome", headless:true});
  try {
    const page = await browser.newPage({viewport:{width:390, height:800}});
    page.setDefaultTimeout(7000);
    const errors = [];
    page.on("pageerror", err => errors.push(err.message));
    const open = async q => {
      await page.goto(url + "/?" + q);
      await page.waitForSelector("#app[data-app-ready]");
    };
    const action = a => page.locator(`[data-action="${a}"]`).first().click();
    await open("topic=held-bells");
    await page.locator(".catalog a[href='/works']").waitFor();
    await page.locator(".bridge-related a[href*='ensemble']").waitFor();
    await action("search");
    await page.fill("#find",query);
    await page.locator("#found button").first().click();
    const card = page.locator(`[data-evidence-id="${ref}"]`);
    await card.locator(".bridge-hit").waitFor();
    assert.equal(await page.getAttribute("#app", "data-active-place"), "ensemble");
    assert.match(await card.locator(".bridge-hit").innerText(), /Any indications/);
    assert.equal(await card.locator(".folio").count(), 0);
    const link = await card.getByText("原页与前后文").getAttribute("href");
    assert.ok(new URL(link,url).searchParams.get("quote").includes(query));
    assert.equal(await card.getByText("发布时精读").count(), 1);
    assert.equal(await card.getByText("现行精读与核对注").count(), 1);
    await action("walk");
    await page.fill("#path-answer", "个人佩铃与多人协同发声分别需要什么条件？");
    await action("walk-submit");
    const row = page.locator(".walk-list > li").filter({hasText:ensemble.title});
    assert.ok((await row.innerText()).includes(ensemble.reasoning.conclusion));
    assert.ok((await row.innerText()).includes(reason));
    await row.locator(`button[data-id="${ref}"]`).click();
    await page.locator("#sheet [data-action=page]").first().click();
    await page.waitForSelector("#source-frame[data-page-ready=true]");
    await action("sheet-back");
    await action("sheet-back");
    assert.equal(await row.locator("button:focus").getAttribute("data-id"),ref);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await open("topic=held-bells&release=" + ensemble.reasoning.delta.previousRelease);
    await action("reveal");
    assert.equal(await page.locator(".bridge-related,a[href^='/works']").count(), 0);
    assert.equal(await page.locator(`[data-evidence-id="${ref}"]`).count(), 0);
    await open("topic=taosi");
    await action("reveal");
    await page.locator(".bridge-links").first().waitFor();
    for (const args of ["study=1","places=inventory"]) {
      await open("topic=taosi&" + args);
      assert.equal(await page.locator("script[type=importmap],.bridge-related").count(), 0);
    }
    assert.deepEqual(errors, []);
    console.log("Ordinary, pinned and scoped reading, lookup and review passed.");
  } finally {
    await browser.close();
  }
}

check().catch(err => { console.error(err); process.exitCode = 1; });
