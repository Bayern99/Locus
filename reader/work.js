const bar = document.getElementById("bar");
const outline = document.getElementById("outline");
const reading = document.getElementById("reading");
const embedded = window.parent !== window;
const baseline = new URLSearchParams(location.search).has("baseline");
const atlases = embedded || baseline ? Promise.resolve([]) :
  fetch("/api/atlases").then(r => r.ok ? r.json() : []).catch(() => []);
const names = {
  "synthesis.md": "全书综合", "argument-map.md": "论证脉络", "reading-map.md": "精读地图",
  "contradictions.md": "疑点与异文", "source.md": "原文",
};
let data, book, doc, page, units, group, unit, qs, request = 0;
const inquiries = fetch("/api/inquiries").then(r => r.ok ? r.json() : []).catch(() => []);

function node(tag, cls, ...children) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  el.append(...children.filter(c => c != null));
  return el;
}
function link(text, href, cls) {
  const a = node("a", cls, text);
  a.href = href;
  if (!href.startsWith("/works?")) {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  }
  return a;
}
function button(text, action) {
  const b = node("button", "", text);
  b.type = "button";
  b.onclick = action;
  return b;
}
function url(params) {
  return "/works?" + new URLSearchParams({book, ...params});
}
function toDoc(name, label, extra = {}) {
  const a = link(label || names[name], url({doc: name, ...extra}));
  if (name === doc && !page && !Object.keys(extra).length) a.setAttribute("aria-current", "page");
  return a;
}
function print(n) {
  const o = data.offsets.find(range => {
    const [lo, hi] = range.pdf_pages.split(/[-–]/).map(Number);
    return n >= lo && n <= (hi ?? lo);
  });
  return Number.isInteger(o?.printed_minus_pdf) ? n + o.printed_minus_pdf : "";
}
function pageLabel(n) {
  return "PDF " + n + (print(n) ? " · 印刷 " + print(n) : "");
}
function toPage(n, text = pageLabel(n), line, quote) {
  const params = {doc, page:n};
  if (line) params.line = line;
  if (quote) params.quote = quote;
  const a = link(text, url(params), "page-link");
  a.title = "查看 " + pageLabel(n);
  return a;
}
function contains(u, p) {
  return u.pages.some(([a, b]) => p >= a && p <= b);
}
function chKey(s) {
  const m = /第\s*([\d一二三四五六七八九十]+)\s*章|Chapter\s+(\d+)/i.exec(s);
  if (!m) return "";
  const value = m[1] || m[2];
  const n = Number(value) || "〇一二三四五六七八九十".indexOf(value);
  return "ch" + String(n).padStart(2,"0");
}
function chName(g) {
  return /^ch\d+$/.test(g.key) ? "第 " + Number(g.key.slice(2)) + " 章" : g.title;
}
function rangeLabel(u) {
  return u.pages.map(([a,b]) => a === b ? a : a + "–" + b).join("、");
}
function sectionTitle(u) {
  const name = u.heading.replace(/^.*? > /, "");
  return name === u.title || name === u.id ? u.title : name;
}
function fileLink(text, target, source) {
  try {
    const dest = new URL(target, "https://work.invalid/" + source);
    if (dest.origin !== "https://work.invalid") {
      return /^https?:$/.test(dest.protocol) ? link(text, dest.href) : text;
    }
    const path = decodeURIComponent(dest.pathname.slice(1));
    if (data.files.includes(path)) {
      if (path === "source.md" && data.pages.length) {
        const p = Number(dest.hash.match(/(?:page[=-])(\d+)/)?.[1]) || unit?.pages[0]?.[0] || data.pages[0];
        return toPage(p, text);
      }
      return toDoc(path, text, dest.hash ? {anchor:decodeURIComponent(dest.hash.slice(1))} : {});
    }
  } catch { /* Malformed note links remain readable text. */ }
  return text;
}

// Physical citations can contain several disjoint ranges. Bare print page
// numbers and citations to another work should never silently open a PDF.
const pdfPattern = /PDF\s*(?:第\s*|pp?\.?\s*)?\d+(?:\s*[-–—、,，]\s*\d+)*/gi;
const numberRange = /(\d+)(?:\s*[-–—]\s*(\d+))?/g;
function citedRanges(s) {
  return [...s.matchAll(pdfPattern)].flatMap(m =>
    [...m[0].matchAll(numberRange)].map(n => [Number(n[1]), Number(n[2] || n[1])]));
}
function citation(token, line) {
  const fragment = document.createDocumentFragment();
  let start = 0;
  for (const m of token.matchAll(numberRange)) {
    fragment.append(token.slice(start, m.index));
    fragment.append(data.pages.includes(+m[1]) ? toPage(+m[1], m[0], line) : m[0]);
    start = m.index + m[0].length;
  }
  return fragment;
}
const tokenPattern = new RegExp([
  /\[([^\]]+)\]\(([^)]+)\)/.source, /\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`/.source,
  pdfPattern.source, /第\s*[\d一二三四五六七八九十]+\s*章|Chapter\s+\d+|[a-z0-9]+-s\d+/.source,
].join("|"), "gi");
function inline(s, line, source = doc) {
  const f = document.createDocumentFragment();
  let start = 0;
  for (const m of s.matchAll(tokenPattern)) {
    f.append(s.slice(start, m.index));
    const t = m[0];
    let out = t;
    if (m[1]) out = fileLink(m[1], m[2], source);
    else if (t.startsWith("**")) out = node("strong", "", inline(t.slice(2,-2), line, source));
    else if (t.startsWith("*")) out = node("em", "", inline(t.slice(1,-1), line, source));
    else if (t.startsWith("`")) out = node("code", "", t.slice(1,-1));
    else if (/^PDF/i.test(t)) out = citation(t, line);
    else {
      const item = units.find(u => u.id === t) || data.chapters.find(g => g.key === chKey(t));
      if (item?.doc && (item.doc !== doc || page)) out = toDoc(item.doc, t);
    }
    f.append(out);
    start = m.index + t.length;
  }
  f.append(s.slice(start));
  return f;
}
function audit(check) {
  const links = node("div", "row", ...check.pages.map(p => toPage(p)));
  if (page || doc !== check.doc) {
    const line = check.lines[0];
    links.append(toDoc(check.doc, "对照精读段落", line ? {line} : {}));
  }
  return node("aside", "audit", node("strong", "", "核对注 · " + check.label), node("p", "", check.note), links);
}
function blocks(lines) {
  const article = node("article");
  const technical = node("details", "record", node("summary", "", "精读记录与覆盖范围"));
  const checks = data.checks.filter(c => c.doc === doc);
  let list, table, raw = false;
  for (const [i, s] of lines.entries()) {
    if (!s.trim()) { list = table = null; continue; }
    const h = /^(#{1,6})\s+(.+)/.exec(s), li = /^(?:[-*]|(\d+)\.)\s+(.+)/.exec(s);
    const line = i+1;
    if (h?.[1] === "#") { raw = /^- /.test(lines.slice(i+1).find(t => t.trim()) || ""); continue; }
    if (h) raw = /^Source and coverage$/i.test(h[2]);
    if (!li) list = null;
    if (!s.startsWith("|")) table = null;
    const parent = raw ? technical : article;
    let el;
    if (h) el = node("h" + h[1].length, "", inline(h[2], line));
    else if (s.startsWith("|")) {
      if (/^\|[- :|]+$/.test(s)) continue;
      const header = !table;
      if (!table) {
        table = node("table");
        parent.append(node("div", "tablewrap", table));
      }
      el = node("tr", "", ...s.replace(/^\||\|\s*$/g, "").split("|").map(c =>
        node(header ? "th" : "td", "", inline(c.trim(), line))));
      table.append(el);
    } else if (li) {
      const tag = li[1] ? "ol" : "ul";
      if (!list || list.localName !== tag) { list = node(tag); parent.append(list); }
      el = node("li", "", inline(li[2], line));
      if (li[1]) el.value = +li[1];
      list.append(el);
    } else if (/^>/.test(s)) el = node("blockquote", "", inline(s.replace(/^>\s*/, ""), line));
    else if (/^---+$/.test(s)) el = node("hr");
    else el = node("p", "", inline(s, line));
    el.id = "L" + line;
    el.dataset.line = line;
    if (!el.parentNode) parent.append(el);
    for (const check of checks.filter(c => c.lines.includes(line))) {
      if (table) el.lastElementChild.append(audit(check));
      else if (list) el.append(audit(check));
      else el.after(audit(check));
    }
  }
  if (technical.childElementCount > 1) article.prepend(technical);
  return article;
}

function disclosure(title, ...content) {
  return node("details", "", node("summary", "", title), ...content);
}
function renderHeader() {
  const chooser = node("select", "books");
  chooser.setAttribute("aria-label", "选择作品");
  data.books.forEach(b => chooser.add(new Option(b.author + " · " + b.title, b.id)));
  chooser.value = book;
  chooser.onchange = () => visit(url({book:chooser.value}));
  const toc = button("作品目录", () => {
    const visible = document.body.classList.toggle("show");
    toc.setAttribute("aria-expanded", visible);
    if (visible) outline.querySelector('[aria-current]')?.scrollIntoView({block:"nearest"});
  });
  toc.className = "toggle";
  toc.setAttribute("aria-controls","outline");
  toc.setAttribute("aria-expanded","false");
  const back = button("← 返回", () => history.back());
  back.hidden = !history.state?.depth;
  bar.replaceChildren(back, toc, chooser);
  atlases.then(items => {
    const found = items.find(item => item.book === book);
    if (!found || !chooser.isConnected) return;
    const params = new URLSearchParams({id:found.id});
    if (page) params.set("page",page);
    else if (group) params.set("chapter",group.key);
    chooser.after(link("视觉研读 ↗","/atlas?" + params));
  });
  if (!embedded) bar.append(link("推理研读 ↗","/inquiry"));
}
function unitLink(u, p) {
  if (!u.doc) return node("span","",sectionTitle(u) + " · 无精读");
  const a = toDoc(u.doc, sectionTitle(u), p ? {near:p} : {});
  if (u.pages.length) a.append(node("small","","PDF " + rangeLabel(u)));
  if (u.boundary === "inferred") a.append(node("small","","推定分界"));
  if (page && contains(u,page)) a.setAttribute("aria-current","location");
  a.title = u.heading + " · " + u.title;
  return a;
}
function renderOutline() {
  outline.replaceChildren(node("p","caption","作品全貌"));
  for (const [file, label] of Object.entries(names)) {
    if (data.files.includes(file)) outline.append(toDoc(file,label));
  }
  outline.append(node("p","caption","按原作顺序"));
  for (const g of data.chapters) {
    const section = disclosure(chName(g) + (g.doc ? "　" + g.title : ""));
    section.dataset.key = g.key;
    if (g.doc) section.append(toDoc(g.doc, "章综合"));
    section.append(...g.units.map(u => unitLink(u, page && contains(u,page) ? page : null)));
    section.open = g === group;
    outline.append(section);
  }
}
function mapEntry(g) {
  const rows = data.argument.split("\n");
  const i = rows.findIndex(s => s.startsWith("### ") &&
    (chKey(s) === g.key || (g.key === "intro" && s.includes("引言"))));
  if (i < 0) return null;
  const prose = rows.slice(i+1).find(s => s.trim());
  const title = rows[i].split("｜").at(-1).replace(/^#+ /, "");
  return disclosure("本章在全书中的作用 · " + title, node("p", "", inline(prose || "", null, "argument-map.md")),
    toDoc("argument-map.md","连读前后论证 →", {line:i+1}));
}
function related(container, spans) {
  const current = book;
  inquiries.then(items => {
    if (!Array.isArray(items)) return;
    const links = items.flatMap(item => {
      const shared = (item.pages?.[current] || []).filter(n => spans.some(([lo,hi]) => n >= lo && n <= hi));
      if (!shared.length) return [];
      const a = link(item.title + " ↗", "/inquiry?" + new URLSearchParams({id:item.id}));
      const box=node("article","",a,node("small","","同用 PDF " + shared.join("、")));
      return [{box,item,shared}];
    });
    if (!links.length) return;
    const panel=disclosure("这些原页的新读法与我的核查 · " + links.length, ...links.map(x=>x.box));
    container.append(panel);
    panel.addEventListener("toggle",()=>{
      for (const x of links) loadUses(x,current).catch(()=>x.box.append(node("p","","新读法暂时无法核对。")));
    }, {once:true});
  });
}
async function loadUses({item,box,shared}, slug) {
  const r=await fetch("/api/inquiry?"+new URLSearchParams({id:item.id}));
  if (!r.ok) throw Error("unavailable");
  const {reading:d,release,changed}=await r.json();
  if(Object.keys(changed).length||release!==item.release) {
    box.append(node("p","","输入或研读有变化，回到研读检查版本。"));
    return;
  }
  const links=d.sources.filter(s=>s.book===slug&&shared.includes(s.page));
  const ids=new Set(links.map(s=>s.id));
  const entries=[];
  try {
    for(const key of Object.keys(localStorage)) {
      if(key.startsWith("inquiry/"+d.id+"/entry/")) {
        const e=JSON.parse(localStorage.getItem(key));
        if(e.version===release) entries.push(e);
      }
    }
  } catch { /* Published annotations remain accessible without browser storage. */ }
  for(const e of d.reread) if(ids.has(e.ref)) box.append(node("p","","研读改判　"+e.now));
  if (entries.some(e=>e.type==="feedback")) {
    for(const e of d.trial?.adjustments||[]) if(ids.has(e.ref))
      box.append(node("p","","案例检验后　"+e.effect));
  }
  const latest=new Map();
  entries.sort((a,b)=>a.time-b.time).filter(e=>e.type==="review").forEach(e=>latest.set(e.parent,e));
  for(const e of latest.values()) if(e.refs.some(id=>ids.has(id)))
    box.append(node("p","","我的核查 · "+e.decision+"　"+e.note));
  for(const s of d.steps) if(s.refs.some(ref=>ids.has(ref))) {
    box.append(node("p","",link(s.title+" ↗","/inquiry?"+new URLSearchParams({id:d.id,step:s.id}))));
  }
  if(!links.length) box.append(link("这页用于检验 · 查看任务 ↗","/inquiry?id="+d.id+"#apply"));
}
function lineMenu(lines) {
  const heads = lines.flatMap((s, i) => /^##+ /.test(s) ? [toDoc(doc,s.replace(/^#+\s*/,""),{line:i+1})] : []);
  if (!heads.length) return null;
  return disclosure("本篇精读栏目", node("div","menu", ...heads));
}
function contextLinks(ctx) {
  if (unit?.id.startsWith("ch")) atlases.then(items => {
    const current = items.find(i => i.book === book);
    if (!ctx.isConnected || !current) return;
    ctx.prepend(link("用本节检验解释 ↗", "/atlas?" + new URLSearchParams({id:current.id,view:"reason",section:unit.id})));
    if (!(current.features || []).includes("diagram")) return;
    const args = new URLSearchParams({id:current.id,view:"diagram",section:unit.id});
    ctx.prepend(link("从本节生成图读 ↗", "/atlas?" + args));
  });
  if (group?.doc && (doc !== group.doc || page)) ctx.append(toDoc(group.doc,chName(group) + "综合"));
  for (const key of ["argument-map.md","synthesis.md"]) {
    if (data.files.includes(key) && (key !== doc || page)) ctx.append(toDoc(key,names[key]));
  }
}
function pageMenu() {
  const form = node("form", "jump");
  const field = node("input");
  Object.assign(field, {type:"number", min:data.pages[0], max:data.pages.at(-1),
    value:page || unit?.pages[0]?.[0] || group?.units[0].pages[0]?.[0] || data.pages[0], required:true});
  field.setAttribute("aria-label","输入 PDF 物理页码");
  form.append("PDF", field, node("button","",page ? "转至" : "读原页"));
  form.onsubmit = e => {
    e.preventDefault();
    visit(toPage(+field.value).href);
  };
  return form;
}
function renderNote() {
  const lines = data.text.split(/\r?\n/);
  const head = node("section","note-head");
  const scope = unit ? "单元精读" : group ? "章综合" : (names[doc] || "精读笔记");
  const caption = group ? data.book.creator + "　/　" + chName(group) + "　/　" + scope :
    data.book.creator + "　/　" + data.book.edition;
  const title = unit?.title || group?.title || names[doc] || lines[0].replace(/^#+\s*/, "");
  head.append(node("p","caption",caption), node("h1","",title));
  if (unit) {
    head.append(node("p","sub","精读档案所记的原作位置　" + unit.heading +
      (unit.boundary === "inferred" ? "（分界由精读推定）" : "")));
  } else head.append(node("p","sub", data.book.title));
  const nav = node("div","row");
  if (unit?.pages.length) nav.append(toPage(unit.pages[0][0],"原页 " + rangeLabel(unit)));
  contextLinks(nav);
  if (data.pages.length) nav.append(pageMenu());
  head.append(nav);
  const ctx = node("section","context");
  if (group) {
    const here = mapEntry(group);
    if (here) ctx.append(here);
    if (!unit) ctx.append(disclosure("顺读本章的 " + group.units.length + " 个精读单元",
      node("div","menu", ...group.units.map(u => unitLink(u)))));
  }
  const menu = lineMenu(lines);
  if (menu) ctx.append(menu);
  const spans = unit?.pages || (group ? group.units.flatMap(u => u.pages) : [[1,Infinity]]);
  const checks = data.checks.filter(c => c.pages.some(n => spans.some(([a,b]) => n>=a && n<=b)));
  if (checks.length) {
    const label = unit ? "本单元" : group ? "本章" : "本书";
    const box = disclosure(label + "核对注 · " + checks.map(c => c.label).join("、"), ...checks.map(c => {
      const note = audit(c);
      if (c.doc === doc && c.lines.length) note.append(toDoc(c.doc,"跳到相关段落", {line:c.lines[0]}));
      return note;
    }));
    box.className = "checklist";
    ctx.append(box);
  }
  related(ctx, spans);
  const articles = blocks(lines);
  const next = node("div","next");
  const sequence = unit ? units : data.chapters.filter(g => g.doc);
  const index = sequence.indexOf(unit || group);
  if (index>=0) {
    for (const [step,text] of [[-1,"← 上一"],[1,"下一"]]) {
      const entry = sequence[index+step];
      if (entry?.doc) next.append(toDoc(entry.doc, text + (unit ? "单元" : "章") + " · " + entry.title));
    }
  }
  const desc = unit ? "以下是精读解释。论点、证据和引文等小标题是笔记栏目。"
    : "以下为精读者的整理。原作顺序见作品目录。";
  reading.replaceChildren(head,ctx,node("p","role",desc),articles,next);
}

function highlight(text, quote) {
  const body = node("div", "extraction");
  body.tabIndex = 0;
  const raw = text.normalize("NFKC");
  let count = 0, start = 0;
  if (quote?.trim()) {
    const parts = quote.normalize("NFKC").trim().split(/\s+/);
    const pattern = new RegExp(parts.map(s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("\\s+"), "gu");
    for (const m of raw.matchAll(pattern)) {
      body.append(raw.slice(start,m.index), node("mark","",m[0]));
      start = m.index + m[0].length;
      count++;
    }
  }
  body.append(raw.slice(start));
  const msg = !quote ? "" : !count ? "此页提取文本未找到引句，请核对页图和版次。" :
    count === 1 ? "已标出所引文字。" : "找到 " + count + " 处相同文字，需核对所指位置。";
  return node("section","text-panel",node("p","source-label","本页提取文本　" + msg + "版式、图表以页图为准。"),body);
}
function originalPanel() {
  const url = "/work/image?" + new URLSearchParams({book,page});
  const image = node("img");
  const open = link(image, url);
  open.title = "按原尺寸查看页图";
  image.alt = pageLabel(page) + " 原版页图";
  image.onerror = () => open.replaceWith(node("p", "audit", "页图无法打开。请核对原件是否可用、指纹是否一致。"));
  image.src = url;
  return node("section","image-panel",
    node("p","source-label","原版页图　",link("放大 ↗",url),"　",
      link("整本 PDF ↗","/work/original?" + new URLSearchParams({book}) + "#page=" + page)), open);
}
function renderPage() {
  const here = units.filter(u => contains(u,page));
  const header = node("section","page-head");
  const location = [data.book.creator, group && chName(group), ...here.map(sectionTitle)].filter(Boolean);
  const prev = data.pages[data.pages.indexOf(page)-1], next = data.pages[data.pages.indexOf(page)+1];
  const returnSteps = history.state?.returnSteps;
  const back = returnSteps ? button("回到笔记原处", () => history.go(-returnSteps))
    : qs.has("doc") && doc !== "source.md" ? toDoc(doc,"回到笔记", qs.has("line") ? {line:qs.get("line")} : {}) : null;
  const nav = node("div","row turn", prev ? toPage(prev,"← 上一页") : null,
    node("h1","",pageLabel(page)),next ? toPage(next,"下一页 →") : null, pageMenu(), back);
  header.append(node("p","caption",location.join("　/　")),nav);
  const ctx = node("section","context");
  const checks = data.checks.filter(c => c.pages.includes(page));
  const short = node("div","row");
  for (const u of here) {
    if (u.doc) short.append(toDoc(u.doc,here.length>1 ? "精读 · " + sectionTitle(u) : "本页精读", {near:page}));
  }
  contextLinks(short);
  ctx.append(short);
  related(ctx, [[page,page]]);
  const grid = node("div","original",originalPanel(),highlight(data.text, qs.get("quote")));
  const choice = node("div","which row");
  const imageTab = button("页图", () => select("image"));
  const textTab = button("本页文字", () => select("text"));
  function select(mode) {
    grid.dataset.mode = mode;
    imageTab.setAttribute("aria-pressed",mode === "image");
    textTab.setAttribute("aria-pressed",mode === "text");
  }
  choice.append(imageTab,textTab);
  select(history.state?.mode || (qs.has("quote") ? "text" : "image"));
  const notes = checks.map(c => {
    const entry = disclosure("核对注 · " + c.label, audit(c));
    entry.className = "checklist";
    return entry;
  });
  reading.replaceChildren(header,ctx,...notes,choice,grid);
}

function focusLine() {
  const lines = [...reading.querySelectorAll("[data-line]")];
  let target;
  if (qs.get("line")) {
    target = lines.find(e => +e.dataset.line >= +qs.get("line"));
  } else if (qs.get("anchor")) {
    const anchor = qs.get("anchor").toLowerCase();
    target = lines.find(e => e.id.toLowerCase() === anchor ||
      e.textContent.toLowerCase().replaceAll(/\s+/g,"-") === anchor);
  } else if (qs.get("near")) {
    const n = +qs.get("near");
    const raw = data.text.split("\n");
    // Prefer a precise account of the page to the multi-page metadata at the top.
    const scored = lines.filter(e => !e.closest(".record")).map(el => {
      const s = raw[Number(el.dataset.line)-1];
      const score = Math.max(0, ...citedRanges(s).filter(([a,b]) => a<=n && b>=n)
        .map(([a,b]) => (a === b ? 5 : b-a <= 3 ? 3 : 1) +
             (/图\s*\d|fig\.?\s*\d/i.test(s) ? 1 : 0) + (el.matches("p") && s.length > 90 ? 3 : 0)));
      return {el,score};
    });
    scored.sort((a,b) => b.score-a.score);
    target = scored[0]?.score ? scored[0].el : null;
  }
  if (!target) return;
  if (target.closest("details")) target.closest("details").open = true;
  target.classList.add("located");
  target.tabIndex = -1;
  target.focus({preventScroll:true});
  target.scrollIntoView();
}
function savePosition() {
  const open = [...document.querySelectorAll("details")].map(d => d.open);
  history.replaceState({...history.state, open, y:window.scrollY, sidebar:outline.scrollTop,
    mode:reading.querySelector(".original")?.dataset.mode, text:reading.querySelector(".extraction")?.scrollTop},"");
}
function visit(dest) {
  const target = new URL(dest,location.href);
  const depth = history.state?.depth || 0;
  const sameWork = book === target.searchParams.get("book");
  const turning = target.searchParams.has("page") || target.searchParams.get("doc") === "source.md";
  const returnSteps = !sameWork || !turning ? 0 : !page ? 1 :
    (history.state?.returnSteps ? history.state.returnSteps+1 : 0);
  savePosition();
  history.pushState({depth:depth+1, returnSteps},"",target);
  read();
}
async function read() {
  const task = ++request;
  const params = new URLSearchParams(location.search);
  const saved = history.state || {};
  reading.setAttribute("aria-busy","true");
  document.body.classList.remove("show");
  try {
    const args = new URLSearchParams();
    for (const key of ["book","doc","page"]) if (params.has(key)) args.set(key,params.get(key));
    const r = await fetch("/api/work?" + args);
    if (!r.ok) throw new Error(await r.text());
    const result = await r.json();
    if (task !== request) return;
    qs = params;
    data = result;
    book = data.book.archive;
    ({doc,page} = data);
    units = data.chapters.flatMap(g => g.units);
    unit = units.find(u => page ? contains(u,page) : u.doc === doc);
    group = data.chapters.find(g => page ? g.units.includes(unit) : g.doc === doc || g.units.includes(unit));
    document.title = (page ? pageLabel(page) : unit?.title || group?.title || names[doc]) + " · " + data.book.creator;
    document.body.classList.toggle("is-page",!!page);
    renderHeader();
    renderOutline();
    if (page) renderPage();
    else renderNote();
    await new Promise(requestAnimationFrame);
    if (task !== request) return;
    if (saved.open) {
      document.querySelectorAll("details").forEach((d,i) => d.open = !!saved.open[i]);
      outline.scrollTop = saved.sidebar;
    } else outline.querySelector("[aria-current]")?.scrollIntoView({block:"nearest"});
    window.scrollTo(0,saved.y || 0);
    if (page) {
      const text = reading.querySelector(".extraction"), match = text.querySelector("mark");
      if (saved.text != null) text.scrollTop = saved.text;
      else if (match) {
        text.scrollTop = match.offsetTop - text.clientHeight/3;
        const firstLine = match.getClientRects()[0];
        if (saved.y == null && firstLine && firstLine.bottom > window.innerHeight - 20) {
          window.scrollBy(0, firstLine.top - window.innerHeight/3);
        }
      }
    } else if (saved.y == null) focusLine();
    reading.setAttribute("aria-busy","false");
  } catch (error) {
    if (task !== request) return;
    reading.replaceChildren(node("p","audit",error.message), link("重新选择作品", "/works?"));
    reading.setAttribute("aria-busy","false");
  }
}
history.scrollRestoration = "manual";
document.body.classList.toggle("embedded",embedded);
document.addEventListener("click",e => {
  const a = e.target.closest('a[href^="/works?"]');
  if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  visit(a.href);
});
document.addEventListener("keydown",e => {
  if (e.key === "Escape" && document.body.classList.contains("show")) bar.querySelector(".toggle").click();
});
window.addEventListener("popstate",read);
read();
