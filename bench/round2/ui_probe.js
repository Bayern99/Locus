/* Probe only the ordinary reader on the isolated test origin. */
const entry = new URL(location.href);
const params = entry.searchParams;
const record = {
  release: params.get("release"), browser: navigator.userAgent,
  viewport: [innerWidth, innerHeight, devicePixelRatio], measurements: [], done: false
};
const $ = (sel, node = document) => node.querySelector(sel);
const all = (sel, node = document) => Array.from(node.querySelectorAll(sel));
const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
const elapsed = start => +(performance.now() - start).toFixed(2);
const ensure = (pass, msg) => { if (!pass) throw new Error(msg); };
const equal = (a,b) => JSON.stringify(a) === JSON.stringify(b);
const normalized = s => s.replace(/\s+/g," ").trim();
const editions = new Map();

async function edition(release) {
  if (!editions.has(release)) {
    const query = new URLSearchParams({ id: params.get("topic"), release });
    const res = await fetch("/api/topic?" + query);
    ensure(res.ok, "发布件无法打开 " + release);
    const t = await res.json();
    ensure(t.release === release, "版本错位");
    editions.set(release,t);
  }
  return editions.get(release);
}

async function digest(s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map(n => n.toString(16).padStart(2,"0")).join("");
}

async function save() {
  const result = await fetch(entry, { method: "POST", body: JSON.stringify(record) });
  ensure(result.ok, "计时写入失败");
  return (await result.json()).next;
}

function verify(p,t) {
  const block = $("[data-feedback-ready]");
  const panel = $("[data-reasoning-id]",block);
  const r = p.reasoning;
  ensure(panel?.dataset.reasoningId === p.id && panel.dataset.view === r.view && panel.dataset.status === r.status, p.id+" 判断结构错位");
  ensure(panel.offsetHeight && $(".reason-claim",panel).textContent === r.conclusion, "判断未显示");
  for (const text of [...p.explanation,...p.conditions,p.alternative,p.update]) {
    ensure(normalized(block.innerText).includes(normalized(text)),p.id+" 解释、条件、竞争解释或改判标准未显示");
  }
  const cards = all("[data-evidence-id]",block);
  ensure(equal(cards.map(card=>card.dataset.evidenceId),p.evidence),p.id+" 逐项依据错位");
  const buttons = all("[data-role][data-ref]",panel);
  ensure(buttons.length===r.basis.length, p.id+" 依据数量错位");
  for (const b of r.basis) {
    const link = buttons.find(x=>x.dataset.ref===b.ref);
    const item = t.evidence.find(e=>e.id===b.ref);
    const source = t.sources.find(s=>s.id===item.source);
    const line = link?.closest(".reason-item");
    const card = cards.find(c=>c.dataset.evidenceId===b.ref);
    ensure(link?.dataset.role===b.role && line.dataset.kind===b.role && $("p",line).textContent===b.reason, b.ref+" 关系错位");
    ensure(link.title.includes(item.locator) && link.title.includes(source.title), b.ref+" 来源错位");
    ensure(card && card.textContent.includes(item.observation), b.ref+" 原记录错位");
    ensure(equal(all(".reason-quote blockquote",card).map(n=>n.textContent),item.excerpts || []),b.ref+" 引句错位");
  }
  const premises = all("[data-requires]",panel);
  ensure(equal(premises.map(e=>e.dataset.requires), r.requires.map(x=>x.id)),p.id+" 前提错位");
  r.requires.forEach((dep,i)=>ensure(premises[i].textContent.includes(dep.reason), "前提理由缺失"));
  if (r.view==="gap") ensure($(".reason-gap .update-case",panel)?.textContent.includes(p.update), "未把待补材料放在缺口旁");
  if (r.status==="conditional") ensure($(".reason-conditions",panel), "有条件判断缺少就近提示");
  return block;
}

function values(p,block,t) {
  const rows=all(".comparison-table tbody tr",block).map(row=>all("th,td",row).map(c=>c.textContent));
  ensure(equal(rows,p.comparison?.rows || []),p.id+" 展示表格与发布内容不符");
  if (p.comparison?.headers[0] !== "原数值") return rows;
  for (const [value,where,quote] of rows) {
    const matches = t.evidence.filter(e=>p.evidence.includes(e.id) &&
      where===t.sources.find(s=>s.id===e.source).creator+" · PDF "+e.pages[0]);
    ensure(quote.includes(value) && matches.some(e=>e.excerpts.some(x=>normalized(x).includes(normalized(quote)))), "数值与原页引句错位");
  }
  return rows;
}

async function compareVersions(p, panel) {
  const d = p.reasoning.delta;
  const previous = $("[data-previous-release]",panel);
  if (!d) { ensure(!previous, "出现多余旧判断"); return null; }
  const old=await edition(d.previousRelease);
  const prior=old.places.find(place=>place.id===p.id)?.reasoning;
  ensure(prior && prior.status===d.previousStatus && prior.conclusion===d.previous && prior.view===d.previousView,"旧判断错位");
  ensure(previous.dataset.previousRelease===old.release && previous.innerText.includes(d.why), "修订缘由错位");
  $("summary",previous).click();
  ensure(previous.innerText.includes(d.previous), "旧判断未显示");
  const links=all("a",previous).map(link=>new URL(link.href));
  ensure(links.every(url=>url.searchParams.get("release")===old.release), "历史链接未锁版");
  const expected=[p.id,...[...d.changed,...d.removed].map(id=>"evidence:"+id)];
  ensure(equal(links.map(url=>decodeURIComponent(url.hash.slice(1))).sort(),expected.sort()), "旧条目定位错位");
  const refs=all("button[data-id]",previous).map(b=>b.dataset.id);
  ensure(equal(refs,[...d.added,...d.changed]), "新条目定位错位");
  return {from:old.release,previousView:prior.view,added:d.added,changed:d.changed,removed:d.removed};
}

async function checkEvidence(panel,t) {
  const shots=[];
  for(const b of all("[data-ref]",panel)){
    const ref=b.dataset.ref;
    const e=t.evidence.find(x=>x.id===ref);
    b.scrollIntoView({ block: "center" });
    const y=scrollY, hash=location.hash;
    b.click(); await frames();
    const card=$("[data-evidence-ready]");
    ensure(card.dataset.evidenceReady===ref && card.innerText.includes(e.observation),"原页入口错位");
    const links=all('[data-action="page"]',card).map(a=>a.href);
    ensure(links.length===e.links.filter(l=>l.kind==="page").length,ref+" 原页入口缺失");
    for (const url of links) {
      const link=all('[data-evidence-ready] [data-action="page"]').find(a=>a.href===url);
      const start=performance.now(); link.click();
      const image=$("#source-frame");
      await image.decode(); await frames();
      const ms=elapsed(start);
      ensure(image.naturalWidth>0 && image.dataset.pageReady==="true" && image.src===url, "原页未就绪");
      shots.push({ref,ms,path:new URL(url).pathname,width:image.naturalWidth});
      $("#sheet-back").click();
      ensure($("[data-evidence-ready]").dataset.evidenceReady===ref, "返回到错误依据");
    }
    $("#sheet [data-action=close]").click();
    ensure(document.activeElement===b && location.hash===hash && Math.abs(scrollY-y)<2,ref+" 阅读位置发生变化");
  }
  return shots;
}

async function measure(p,t,mode,samples){
  $("#route [data-place-id='"+p.id+"']").click();
  const row={place:p.id,mode,view:p.reasoning.view,status:p.reasoning.status,
             warmMs:[],ms:[],hidden:0,unfocused:0};
  record.measurements.push(row);
  for(let i=-2;i<samples;i++){
    $('[data-action="conceal"]')?.click();
    await frames();
    ensure(!$("[data-role]")&&!$("[data-reasoning-id]"), "预测阶段泄露反馈");
    const start=performance.now();
    $('[data-action="reveal"]').click(); await frames();
    const ms=elapsed(start);
    const block=verify(p,t);
    if(i>=0){
      if(document.hidden)row.hidden++;
      if(!document.hasFocus())row.unfocused++;
    }
    (i<0?row.warmMs:row.ms).push(ms);
    if(i===samples-1){
      const panel=$("[data-reasoning-id]",block);
      row.digest=await digest(normalized(block.textContent));
      row.values=values(p,block,t);
      row.basis=all("[data-role]",panel).map(b=>({ref:b.dataset.ref,role:b.dataset.role,label:b.textContent}));
      row.requires=all("[data-requires]",panel).map(e=>e.dataset.requires);
      row.revision=await compareVersions(p,panel);
      row.pages=await checkEvidence(panel,t);
    }
  }
  $('[data-action="conceal"]').click();
  $('[data-action="jump-evidence"]').click();await frames();
  const top=$("#station-evidence").getBoundingClientRect().top;
  ensure(top>=-2 && top<innerHeight && location.hash==="#"+p.id,"无法直达本站依据");
  $('[data-action="recall"]').click();await frames();
  ensure(!$("#station [data-reasoning-id]")&&!$("#station [data-evidence-id]"),"重建时反馈仍显示");
  $('[data-action="cancel-recall"]').click();
  return row;
}

function stats(values){
  const xs=[...values].sort((a,b)=>a-b);
  return {n:xs.length,p95:xs[Math.ceil(xs.length*.95)-1]??null,max:xs.at(-1)??null};
}

try{
  const t=await edition(record.release);
  while(!$("#app").dataset.appReady && performance.now()<15000)await new Promise(resolve=>setTimeout(resolve,30));
  ensure($("#app").dataset.appReady && JSON.parse($("#argument-data").textContent).release===record.release,"阅读页版本不符");
  await save();
  for (const p of t.places){
    const hashes=[];
    for(const mode of ["visual","text"]){
      $('[data-action="mode"][data-mode="'+mode+'"]').click();
      const row=await measure(p,t,mode,Number(params.get("samples")));
      hashes.push(row.digest);
      await save();
    }
    ensure(hashes[0]===hashes[1],p.id+" 两种模式的正文有差异");
  }
  record.feedback=stats(record.measurements.flatMap(x=>x.ms));
  record.pages=stats(record.measurements.flatMap(x=>x.pages.map(p=>p.ms)));
  record.done=true;
} catch (error) {
  record.error=String(error);
}
const next=await save();
if(next) location.replace(next);
else document.body.textContent=record.error || "设备调取检验完成，原始数据已保存到本地。";
