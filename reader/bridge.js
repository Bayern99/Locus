import { escapeHtml as h, evidenceName, folio, makeCatalog as baseCatalog } from "../web/catalog.js";
export * from "../web/catalog.js";

const roles = {support:"支持", challenge:"异议", limit:"限制", context:"背景"};
const normalize = s => s.normalize("NFKC").toLowerCase().replace(/\s+/g, " ").trim();
const reasons = r => r ? [r.conclusion, ...r.basis.map(b => b.reason),
  ...r.requires.map(b => b.reason), r.delta?.why].filter(Boolean) : [];

// An excerpt can serve several stations. Prefer one explicitly named in
// the query, including the common plural of an English station name.
function namedOwner(c, ref, query) {
  const tokens = new Set(query.match(/[a-z][a-z0-9-]*/g) || []);
  return c.places.find(p => p.evidence.includes(ref) &&
    (tokens.has(p.id) || tokens.has(p.id + "s") || query.includes(normalize(p.landmark))));
}

// The scoped import map routes only the ordinary learner through here. The CLI
// shares the index. Keep the release records used for rendering/export intact.
export function makeCatalog(topic, scope, order, study) {
  const c = baseCatalog(topic, scope, order, study);
  if (c.restricted) return c;
  const index = baseCatalog({
    ...topic,
    places:topic.places.map(p => ({...p, explanation:[...p.explanation, ...reasons(p.reasoning)]})),
    evidence:topic.evidence.map(e => ({...e, check:[e.check, e.excerpts, e.shared]}))
  }, scope, order, study);
  c.search = input => {
    const q = normalize(input);
    return index.search(input).map(doc => {
      if (!q) return doc;
      const e = doc.type === "evidence" && c.evidenceById.get(doc.id);
      const lines = e ? e.excerpts || [] : reasons(c.placesById.get(doc.id).reasoning);
      const match = lines.find(line => normalize(line).includes(q));
      const summary = match || (e && e.locator === folio(e) ? e.observation : doc.summary);
      const owner = e && namedOwner(c, e.id, q);
      return owner ? {...doc, summary, owner:owner.id, group:owner.landmark} : {...doc, summary};
    });
  };
  if (typeof document !== "undefined" && document.querySelector("#argument-data")) mount(topic, c);
  return c;
}

function walk(place, row, c) {
  const r = place.reasoning;
  const paragraphs = r ? [r.conclusion] : place.explanation;
  const refs = r?.basis || place.evidence.map(ref => ({ref}));
  const premises = (r?.requires || []).map(p => `<p>前提 · ${h(c.placesById.get(p.id).title)}　${h(p.reason)}</p>`);
  row.replaceChildren(row.querySelector("strong"));
  row.insertAdjacentHTML("beforeend",
    paragraphs.map(text => `<p>${h(text)}</p>`).join("") + premises.join("") +
    `<details${r ? " open" : ""}><summary>${r ? "各条依据的作用" : "逐项回查"}</summary>` +
    refs.map(({ref, reason, role}) => {
      const e = c.evidenceById.get(ref);
      const name = evidenceName(e, c.sources.get(e.source));
      return `<p>${role ? h(roles[role]) + " · " : ""}<button class="inline-link" data-action="inspect"
        data-id="${h(ref)}">${h(name)}</button>　${h(reason || e.locator)}</p>`;
    }).join("") + "</details>");
}

function workLink(book, args, label) {
  return `<a target="_blank" rel="noopener" href="/works?${h(new URLSearchParams({book,...args}))}">${h(label)} ↗</a>`;
}

function evidence(card, c, fixed, hit) {
  const id = card.dataset.evidenceId || card.closest("[data-evidence-ready]")?.dataset.evidenceReady ||
    card.querySelector("[data-evidence]")?.dataset.evidence;
  const e = c.evidenceById.get(id);
  if (!e) return;
  if (e.locator === folio(e)) card.querySelector(".folio").remove();
  const book = c.sources.get(e.source)?.archive;
  const links = card.querySelector(".source-links");
  if (!links) return;
  const notes = [];
  for (const a of links.querySelectorAll("a")) {
    const path = new URL(a.href).pathname;
    if (!book || !path.startsWith("/note/" + encodeURIComponent(book) + "/")) continue;
    const doc = decodeURIComponent(path.split("/").slice(3).join("/"));
    notes.push({doc, label:a.dataset.label.replace(/^精读 · /, "")});
    a.prepend("发布时");
  }
  let chosen = e.excerpts?.[0];
  card.querySelectorAll(".reason-quote blockquote").forEach((quote, i) => {
    const excerpt = e.excerpts[i];
    if (hit?.id === id && normalize(excerpt).includes(hit.query)) {
      chosen = excerpt;
      quote.closest("details").open = true;
      quote.classList.add("bridge-hit");
    }
    if (!fixed && book && e.pages.length === 1) {
      quote.insertAdjacentHTML("beforeend", workLink(book, {page:e.pages[0], quote:excerpt}, "定位此句"));
    }
  });
  if (!book || fixed) return;
  const current = e.pages.map(page => workLink(book, {page, ...(chosen && e.pages.length === 1 ? {quote:chosen} : {})},
    "原页与前后文" + (e.pages.length > 1 ? " · " + page : "")));
  for (const {doc,label} of notes) {
    current.push(workLink(book, {doc, ...(e.pages.length === 1 ? {near:e.pages[0]} : {})},
      "现行精读与核对注" + (notes.length > 1 ? " · " + label : "")));
  }
  if (current.length) links.insertAdjacentHTML("beforebegin", `<div class="source-links bridge-links">${current.join("")}</div>`);
}

async function related(id) {
  const response = await fetch("/api/inquiries");
  if (!response.ok) return;
  const items = (await response.json()).filter(x => x.topics.includes(id));
  if (!items.length) return;
  document.querySelector("#topic-question").insertAdjacentHTML("afterend",
    '<nav class="bridge-related" aria-label="相关研读"><h2>从这里继续研读</h2>' +
    items.map(d => `<a href="/inquiry?id=${encodeURIComponent(d.id)}">${h(d.title)} →</a>
      <details><summary>看主要判断</summary><p>${h(d.lead)}</p></details>`).join("") + "</nav>");
}

function mount(topic, c) {
  const fixed = new URLSearchParams(location.search).has("release");
  if (!fixed) {
    document.querySelector(".catalog").insertAdjacentHTML("beforeend",
      '<a href="/atlas">视觉研读</a><a href="/inquiry">推理研读</a><a href="/works">作品阅读</a>');
    related(topic.id).catch(() => {}); // The topic works independently of optional inquiries.
  }
  const sheet = document.querySelector("#sheet");
  const body = document.querySelector("#sheet-body");
  const station = document.querySelector("#station");
  const history = [];
  let restore, hit;
  const originalOwner = c.owner;
  c.owner = (ref, prefer) => originalOwner(ref, hit?.id === ref ? (hit.owner || prefer) : prefer);
  sheet.addEventListener("click", event => {
    const control = event.target.closest("[data-action]");
    if (!control) return;
    const action = control.dataset.action;
    if (action === "result" && control.dataset.type === "evidence") {
      const query = normalize(body.querySelector("#find").value);
      hit = {id:control.dataset.id, query, owner:namedOwner(c, control.dataset.id, query)?.id};
    }
    if (action === "inspect" || (action === "page" && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey)) {
      history.push({top:sheet.scrollTop, open:[...body.querySelectorAll("details")].map(d => d.open),
        target:[...body.querySelectorAll("[data-action]")].indexOf(control)});
    }
    if (action === "sheet-back") restore = history.pop();
  });
  sheet.addEventListener("close", () => { history.length = 0; });
  function refresh(root) {
    root.querySelectorAll(".evidence-card").forEach(card => evidence(card, c, fixed, hit));
    hit = null;
    if (root === station) return;
    body.querySelectorAll(".walk-list > li").forEach((row,i) => walk(c.places[i], row, c));
    body.querySelectorAll("select[data-choose] option").forEach(option => {
      const e = c.evidenceById.get(option.value);
      if (e.locator === folio(e)) option.textContent = evidenceName(e, c.sources.get(e.source)) + " · " + e.kind;
    });
    const frame = body.querySelector("#source-frame");
    const page = c.evidenceById.get(body.querySelector("[data-evidence]")?.dataset.evidence);
    if (frame && page?.pages.length === 1 && page.locator === folio(page)) {
      frame.alt = body.querySelector(".target-note").textContent = evidenceName(page, c.sources.get(page.source));
    }
    if (restore) {
      body.querySelectorAll("details").forEach((d,i) => { d.open = !!restore.open[i]; });
      body.querySelectorAll("[data-action]")[restore.target]?.focus({preventScroll:true});
      sheet.scrollTop = restore.top;
      restore = null;
    }
  }
  for (const root of [station,body]) {
    // The argument extension adds excerpts in its own observer on the same redraw.
    new MutationObserver(() => queueMicrotask(() => refresh(root))).observe(root, {childList:true});
  }
}
