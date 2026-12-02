// Start palace.py serve and run with Playwright and Chrome. Browser profiles
// are disposable. Test entries are never used as participant data.
const {chromium} = require("playwright");
const assert = require("node:assert/strict");
const {writeFileSync} = require("node:fs");
const url = "http://127.0.0.1:" + Number(process.argv[2]);
const specs = {
  ensemble:{ref:"absence", remove:"map", touched:["selection","test"], probe:"2", direct:"test"},
  tradition:{ref:"arrangement", remove:"stones", touched:["region","replacement","listener"], probe:"3", direct:"replacement"}
};
const advance = page => page.evaluate(() => new Promise(resolve =>
  requestAnimationFrame(() => requestAnimationFrame(() => resolve(Math.round(performance.now()))))));
const view = (page,v) => page.click(`#tabs [data-view="${v}"]`);
const norm = str => str.normalize("NFKC").replace(/\s+/g," ").trim();
const fit = async page => assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));

async function trial(page,t) {
  await view(page,"apply");
  const count = selector => page.locator(selector).count();
  const first = "浏览器验证记录。预期两种分布有不同解释。";
  const revised = "浏览器验证记录。需要比较同一次活动的材料。";
  const box = '[data-field="c0"]';
  assert.equal(await count("#new-case,#feedback,.reflection"),0);
  await page.fill("#prediction", first);
  await page.click('[data-action="predict"]');
  assert.equal(await count("#prediction,#feedback,"+box),0);
  assert.ok((await page.innerText("#body")).includes(first));
  assert.ok((await page.innerText("#new-case")).includes(t.after[0].reading));
  await page.getByText("核对新增原页",{exact:true}).click();
  await page.locator("#new-case [data-work]").first().click();
  const quoted = page.frameLocator("iframe").locator('[aria-busy="false"] mark');
  assert.equal(norm(await quoted.innerText()), t.after[0].quote);
  await page.click("#close");
  await page.fill("#revision",revised);
  await page.click('[data-action="revise"]');
  assert.ok((await page.innerText("#feedback")).includes(t.revise));
  await page.getByText("逐项检查自己的回答",{exact:true}).click();
  assert.equal(await count('#new-case input[type="checkbox"]'), t.criteria.length);
  await page.check(box);
  await fit(page);
  await page.reload();
  await page.waitForSelector("#feedback");
  assert.ok(await page.isChecked(box));
  assert.equal(await page.inputValue("#revision"),revised);
  await page.locator("#feedback [data-step]").first().click();
  for(const edit of t.adjustments){
    const block = page.locator("#step-"+edit.step+" .reflection").filter({hasText:edit.effect});
    assert.equal(await block.locator("[data-ref]").getAttribute("data-ref"), edit.ref);
  }
  await view(page,"notes");
  const history = await page.textContent("#records");
  assert.ok(history.includes(first) && history.includes(revised));
  return {base:t.basedOn, newPage:t.after[0].page, criteria:t.criteria.length,
    revisedSteps:t.adjustments.map(x=>x.step), draftsRestored:true};
}

async function bypass(browser,id) {
  const page=await browser.newPage();
  await page.goto(url + "/inquiry?id="+id+"#apply");
  await page.click('[data-action="reveal"]');
  await page.waitForSelector("#feedback");
  assert.ok((await page.innerText("#body")).includes("直接查看"));
  await view(page,"notes");
  assert.equal(await page.locator("#records .personal").count(),0);
  await page.close();
}

async function tally(page) {
  const out = () => page.innerText("#total");
  const all = await out();
  assert.match(all,/3 \s*\/ 4.*2 \s*\/ 3/s);
  const drum = page.getByLabel("53 号",{exact:true});
  await drum.uncheck();
  const without53 = await out();
  assert.match(without53,/3 \s*\/ 3.*2 \s*\/ 2/s);
  await drum.check();
  assert.equal(await out(),all);
  await fit(page);
  return {all,without53};
}

async function check(browser,id,viewport) {
  const page = await browser.newPage({viewport});
  page.setDefaultTimeout(8000);
  await page.route("**/api/continue/run", route => route.abort());
  const faults = [];
  page.on("pageerror", err=>faults.push(err.message));
  const spec = specs[id];
  const record = {id,viewport};
  const pending = page.waitForResponse(r => r.url().includes("/api/inquiry?"));
  await page.goto(url + "/inquiry?id="+id);
  await page.waitForSelector(".sequence .citation");
  record.navigationMs = await advance(page);
  const row = await (await pending).json();
  const d = row.reading;
  record.release = row.release;
  assert.deepEqual(row.changed,{});
  assert.equal(await page.innerText("h1"), d.title);
  assert.equal(await page.locator(".sequence>li").count(), d.steps.length);
  await fit(page);
  if (id==="setting-check") {
    record.tally = await tally(page);
    assert.deepEqual(faults,[]);
    await page.close();
    return record;
  }

  const src = d.sources.find(s => s.id === spec.ref);
  const citation = page.locator(`.sequence [data-ref="${spec.ref}"]`).last();
  await citation.scrollIntoViewIfNeeded();
  await citation.click();
  const y = await page.evaluate(()=>scrollY);
  const original = page.locator("#inside [data-work]").first();
  await original.evaluate(a=>a.addEventListener("click", ()=>window.clicked=performance.now(), {once:true}));
  await original.click();
  const frame = page.frameLocator("iframe");
  const mark = frame.locator('[aria-busy="false"] mark');
  await mark.waitFor();
  record.originalMs = Math.round(await advance(page) - await page.evaluate(()=>window.clicked));
  assert.equal(norm(await mark.innerText()), src.quote);
  assert.equal(await mark.count(), 1);
  record.markOnScreen = await mark.evaluate(e=>{
    const a=e.getBoundingClientRect(), b=e.closest(".extraction").getBoundingClientRect();
    return Math.min(a.bottom,b.bottom,innerHeight)>Math.max(0,a.top,b.top);
  });
  assert.ok(record.markOnScreen, id+" 页面虽有定位，引句却没有出现在视野里");
  const image = frame.locator(".image-panel img");
  await image.evaluate(img=>img.decode());
  assert.ok(await image.evaluate(img=>img.naturalWidth>0));
  await page.click("#close");
  assert.ok(await original.evaluate(el=>el===document.activeElement));
  await page.locator("#inside [data-work]").nth(1).click();
  const line = frame.locator("[data-line].located");
  await line.waitFor();
  assert.equal(+await line.getAttribute("data-line"), src.notes[0].line);
  await page.click("#close");
  await page.click("#close");
  await advance(page);
  assert.ok(await citation.evaluate(el=>el===document.activeElement));
  record.returnDeltaPx = await page.evaluate(()=>scrollY) - y;
  assert.ok(Math.abs(record.returnDeltaPx)<=1);

  await view(page,"compare");
  await fit(page);
  const pair = () => page.locator("select[data-pair]").evaluateAll(els=>els.map(el=>el.value));
  const prior = await pair();
  const book = ref => d.sources.find(s=>s.id===ref).book;
  assert.notEqual(book(prior[0]),book(prior[1]));
  assert.ok(prior.every(ref=>d.steps[0].refs.includes(ref)));
  await page.selectOption('[data-pair="0"]',prior[1]);
  assert.deepEqual(await pair(),[prior[1],prior[0]]);
  await page.click("[data-pair-note]");
  const field = page.locator("#note");
  const thought = "浏览器验证记录。所选材料是否来自同一次活动？";
  const review = "浏览器验证记录。逐项查过，仍不足以确认同场。";
  const step = await page.locator("#focus").inputValue();
  await field.fill(thought);
  await page.click('[data-action="save"]');
  await page.getByText("核查并带回推导").click();
  const checked = await page.locator("#records [data-ref]").evaluateAll(els=>els.map(x=>x.dataset.ref));
  assert.deepEqual(checked.sort(),prior.slice().sort());
  await page.check(`[data-checked-ref="${prior[0]}"]`);
  await page.fill('[data-field^="check-"]',review);
  await page.selectOption("[data-decision]","有条件采纳");
  await page.click("[data-review]");
  const annotation = page.locator("#step-"+step+" .personal");
  assert.ok((await annotation.innerText()).includes(review));
  await page.reload();
  assert.ok((await annotation.innerText()).includes(review));
  const used = page.locator(`.sequence [data-ref="${prior[0]}"]`).first();
  await used.click();
  assert.ok((await page.innerText("#inside .personal")).includes(review));
  await page.click("#close");
  await page.locator(`.sequence [data-ref="${prior[1]}"]`).first().click();
  assert.equal(await page.locator("#inside .personal").count(),0);
  await page.click("#close");
  record.review = {step,compared:checked,annotated:prior[0]};

  await view(page,"probe");
  await fit(page);
  // Restore the full pool after the two-source question, then remove one.
  const toggle = () => page.locator("#removals summary").click();
  for (const s of d.sources.filter(x=>!prior.includes(x.id))) {
    if (!await page.locator("#removals").evaluate(d=>d.open)) await toggle();
    await page.uncheck(`[data-exclude="${s.id}"]`);
  }
  if (!await page.locator("#removals").evaluate(d=>d.open)) await toggle();
  await page.check(`[data-exclude="${spec.remove}"]`);
  const affected = () => page.locator(".changes li.changed button").evaluateAll(els=>els.map(x=>x.dataset.note));
  assert.deepEqual(await affected(),spec.touched);
  await page.selectOption("#scenario",spec.probe);
  assert.ok((await page.locator(".changes li").filter({has:page.locator(`[data-note="${spec.direct}"]`)}).innerText()).includes("条件变化"));
  record.withdrawing = {ref:spec.remove,reviewSteps:await affected()};
  await fit(page);
  record.trial = await trial(page,d.trial);
  assert.deepEqual(faults,[]);
  await page.close();
  return record;
}

async function run() {
  const browser = await chromium.launch({channel:"chrome",headless:true});
  try {
    const rows=[];
    for(const viewport of [{width:1280,height:800},{width:375,height:812}]) {
      for(const id of [...Object.keys(specs),"setting-check"]) rows.push(await check(browser,id,viewport));
    }
    for(const id of Object.keys(specs)) await bypass(browser,id);
    const result = {device:process.platform+" "+process.arch+" · Chrome "+browser.version(),
      measuredAt:new Date().toISOString(),human:false,
      timings:"本机服务已运行，独立浏览器上下文，每种组合各一次。navigationMs 从导航开始至推导依据按钮出现，originalMs 从点击依据内的原文链接到作品提取文本完成定位。两项均计入脚本观察和随后两个动画帧的时间，不计入读者思考时间，不代表原图下载速度。",
      directRevealWithoutPrediction:Object.keys(specs),rows};
    const text=JSON.stringify(result,null,2)+"\n";
    if (process.argv[3]) writeFileSync(process.argv[3],text);
    console.log(text);
  } finally {
    await browser.close();
  }
}

run().catch(err=>{console.error(err);process.exitCode=1});
