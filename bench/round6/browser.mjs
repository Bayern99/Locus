// Run with an ego-browser Page and a fresh, isolated test origin.
import assert from "node:assert/strict";

const ready = page => page.waitForSelector(".reason-panel h2", {timeout:10000});
const resize = (page,width,height) => page.cdp("Emulation.setDeviceMetricsOverride",
  {width,height,mobile:false,deviceScaleFactor:1});

export async function cases(page, origin, ids) {
  const samples=[];
  for (const [key,id] of ids) {
    for (const [width,height] of [[1280,800],[375,812]]) {
      await resize(page,width,height);
      await page.goto(origin+"/atlas?view=reason&id="+id+"&key="+key+"&mode=flow");
      await ready(page);
      const summary=await page.evaluate(()=>{
        const q=selector=>document.querySelector(selector);
        const entries=selector=>[...document.querySelectorAll(selector)];
        function check(ok,msg){if(!ok) throw Error(location.href+" "+msg);}
        const noOverflow=()=>check(document.documentElement.scrollWidth<=innerWidth,"document overflow");
        const nodes=entries(".reason-tree button");
        if(nodes.length){
          check(new Set(nodes.map(n=>n.dataset.node)).size===nodes.length,"duplicate premise");
          nodes.forEach((n,i)=>{
            const a=n.getBoundingClientRect();
            for(const m of nodes.slice(i+1)){
              const b=m.getBoundingClientRect();
              check(a.right<=b.left||a.left>=b.right||a.bottom<=b.top||a.top>=b.bottom,n.title+" overlaps "+m.title);
            }
          });
        }
        for (const n of nodes) {
          q('.reason-tree [data-node="'+n.dataset.node+'"]').click();
          check(n.title.includes(q('.reason-panel h2').textContent),"wrong focus");
        }
        const modes=entries(".reason-tabs button").map(b=>b.dataset.mode);
        for (const mode of modes) {
          q('[data-mode="'+mode+'"]').click();
          noOverflow();
          if(mode==="contrast"){
            q(".reason-stage .r-action").click();
            q('[data-key="both"]').click();
            check(q(".contrast-answer").textContent.includes("参考判断"),"answer not revealed");
          }
          if(mode==="sets"){
            q(".cut-way").click();
            check(!q(".basis-matrix"),"cut didn't stop root");
            q(".cut-way").click();
            check(q(".basis-matrix"),"restoration failed");
            if(!q(".reason-changes").hidden)q(".r-controls .link").click();
          }
          if(mode==="plate"){
            for(let i=0;i<entries(".spot-number").length;i++){
              entries(".spot-number")[i].click();
              check(entries('.spot-number[aria-pressed="true"]').length===1,"ambiguous figure position");
              check(q(".r-map-read").textContent.length>4,"region has no interpretation");
            }
          }
          if(mode==="field"){
            const selectIndex=i=>{
              const s=q(".subset select");
              s.selectedIndex=i; s.dispatchEvent(new Event("change"));
            };
            selectIndex(1);
            check(!q(".reason-changes").hidden, "subset not applied");
            selectIndex(0);
            check(q(".reason-changes").hidden, "subset not restored");
          }
          if(mode==="ratio"){
            const slider=q(".ratio-input input"),clue=q(".ratio-clue input");
            clue.click();
            for(const n of [1,2,3,4]){
              slider.value=n;slider.dispatchEvent(new Event("input"));
              check(entries(".audience")[1].querySelectorAll(".people i").length===n*7,"ratio wrong");
              check(q(".ratio-result b").textContent===(n<3?"排除这组人数":"这组人数仍可能"),"threshold wrong");
            }
          }
        }
        q('[data-mode="phrases"]').click();
        for (const b of entries('.phrase-keys button')){
          b.click();
          check(q(".phrase-original mark"),"missing quote");
          noOverflow();
        }
        q(".phrase-keys button").click();
        const side=q(".phrase-side:has(mark)");
        side.querySelector(".r-pages button:last-child").click();
        check(side.querySelector(".expanded mark"),"context lost");
        side.querySelector(".r-pages button").click();
        return {nodes:nodes.length,modes,cited:side.querySelector("mark").textContent};
      });
      await page.waitForFunction(()=>document.querySelector("dialog.source iframe")?.contentDocument?.querySelector(".extraction mark"));
      await page.evaluate(()=>document.querySelector("dialog.source").close());
      samples.push({key,width,height,...summary});
    }
  }
  return samples;
}

export async function reasoning(page, origin) {
  await resize(page,1280,800);
  await page.goto(origin+"/atlas?id=memory&view=reason&key=oracle");
  await ready(page);
  const latency = await page.evaluate(async ()=>{
    if(document.hidden) throw Error("Timing requires foreground tab");
    const elapsed=[];
    for(let i=0;i<40;i++){
      const start=performance.now();
      document.querySelector(".r-panel-tools .r-action").click();
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      elapsed.push(performance.now()-start);
    }
    return elapsed;
  });
  await page.click(".reason-tree [data-node=access]");
  await page.click('text="用这些前提推一步 ＋"');
  const form=".personal-rule-form textarea >> nth=";
  await page.fill(form+0,"软件验收样例 · 周人可能从旧录或知情者获知前代政治旧闻");
  await page.fill(form+1,"若微史能接触旧录便有机会查阅。");
  await page.click('text="＋ 另加一条理由"');
  await page.fill(form+2,"商裔史官可能带来旧闻");
  await page.click('.pr-edit-route:nth-child(2) input[value=scribes]');
  await page.fill(form+3,"需要证实两路都不可达");
  await page.click('text="保存我的推论"');
  const status=()=>page.evaluate(()=>document.querySelector(".pr-summary .r-state").dataset.value);
  async function toggle(id){
    await page.click(".reason-tree [data-node="+id+"]");
    await page.click(".r-panel-tools .r-action");
  }
  await toggle("nearby");
  assert.equal(await status(),"2");
  assert.match(await page.evaluate(()=>document.querySelector(".r-outcome").innerText),/可通过商臣知事/);
  await toggle("scribes");
  assert.equal(await status(),"0");
  await toggle("nearby");await toggle("access");
  assert.equal(await status(),"1");
  await page.click('text="写我的判断"');
  await page.fill(".reason-form textarea >> nth=0","软件验收 · 只剩一条有争议的理由");
  await page.click('text="保存这次判断"');
  await page.reload();
  await ready(page);
  await page.click('text="我的判断"');
  await page.click(".r-entry button >> nth=0");
  assert.equal(await status(),"1");
  await page.click('text="回原书检验 →"');
  assert.match(await page.evaluate(()=>document.querySelector(".reason-form textarea").value),/理由二/);
  return {latencyMs:latency,restored:true};
}

// Isolate the allocation branches on separate origins and never supply a human score.
export async function trial(page, origin, condition, dir) {
  await page.goto(origin+"/atlas?id=memory&view=reason-trial");
  await page.waitForSelector(".reason-trial-form");
  await page.evaluate(condition=>{
    if(localStorage.getItem("palace/reason-trial/salt-register-v1/current"))throw Error("use unused origin");
    const get=crypto.getRandomValues;
    crypto.getRandomValues=bytes=>{bytes[0]=condition==="reason"?1:0;return bytes;};
    const form=document.querySelector(".reason-trial-form");
    for(const select of form.querySelectorAll("select")) select.selectedIndex=1;
    try{form.requestSubmit();}finally{crypto.getRandomValues=get;}
  },condition);
  await page.waitForSelector("iframe.is-ready",{timeout:12000});
  const ok=await page.evaluate(()=>{
    const frame=document.querySelector("iframe.is-ready");
    return !frame.contentDocument.querySelector("#toolbar").offsetWidth&&frame.contentDocument.querySelector("h1")?.textContent;
  });
  assert(ok);
  await page.click('text="合卷作答"');
  await page.evaluate(()=>{
    const form=document.querySelector(".reason-trial-answers");
    for(const input of form.querySelectorAll("textarea"))input.value="软件验收，无真人答案";
    for(const select of form.querySelectorAll("select"))select.selectedIndex=1;
    form.requestSubmit();
  });
  const fs=await import("node:fs/promises");
  const results=[];
  for(const kind of ["下载匿名原答","下载分配与用时"]){
    const event=page.waitForEvent("download");
    await page.click('text="'+kind+'"');
    const path=dir+"/"+condition+kind+".json";
    await (await event).saveAs(path);
    results.push(JSON.parse(await fs.readFile(path,"utf8")));
  }
  const [anon,info]=results;
  assert.equal(anon.code,info.id);
  assert.equal(anon.condition,undefined);
  assert.equal(info.original,undefined);
  assert.equal(info.condition,condition);
  return {condition,title:ok,version:info.stimulus};
}
