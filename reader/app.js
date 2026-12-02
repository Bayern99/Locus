import { escapeHtml as h, author, evidenceName, folio, makeCatalog } from "/web/catalog.js";

// Only the ordinary reader loads this extension. The study retains its frozen renderer.
const data = document.getElementById("argument-data");
const topic = data ? JSON.parse(data.textContent) : null;
const params = new URLSearchParams(location.search);
const scope = params.has("places") ? new Set(params.get("places").split(",").map(id => id.trim())) : null;
const catalog = topic?.places.some(p => p.reasoning) ? makeCatalog(topic, scope, [], false) : null;
const status = { supported: "有依据", conditional: "有条件成立", disputed: "有争议", insufficient: "依据不足" };
const roles = { support: "支持", challenge: "异议", limit: "限制", context: "背景" };
const prompts = {
  conflict: "这项判断有分歧，哪些依据支持它，哪些提出异议？",
  gap: "现有材料能说明到哪一步，还缺什么？",
  chain: "这一步依赖什么前提，当前依据又补了哪一环？",
  joint: "几处材料各自为这项判断提供了什么？",
  single: "这条依据能支持多大范围的判断？"
};

function inspect(ref, role = "", compact = false) {
  const record = catalog.evidenceById.get(ref);
  if (!record || !catalog.evidenceIds.has(ref)) return "当前选段未包含此项依据";
  const source = catalog.sources.get(record.source);
  let label = compact ? folio(record) || record.locator : evidenceName(record, source);
  const samePage = catalog.evidence.some(e => e.id !== ref && e.source === record.source &&
    e.pages?.length && e.pages.join() === record.pages?.join());
  if (samePage) label += " · " + record.locator;
  const title = `${source.title} · ${record.locator}`;
  return `<button type="button" class="inline-link" title="${h(title)}" aria-label="${h(label + " · " + title)}"
    data-action="inspect" data-id="${h(ref)}"${role ? ` data-role="${h(role)}" data-ref="${h(ref)}"` : ""}>${h(label)}</button>`;
}

function previousLink(release, hash, label, ref) {
  const url = new URL("/", location.href);
  url.searchParams.set("topic", topic.id);
  url.searchParams.set("release", release);
  url.hash = encodeURIComponent(hash);
  return `<a class="inline-link" data-action="source"${ref ? ` data-old-ref="${h(ref)}"` : ""}
    target="_blank" rel="noopener noreferrer" href="${h(url.href)}">${h(label)} ↗</a>`;
}

function deltaHtml(p) {
  const d = p.reasoning.delta;
  if (!d || catalog.restricted) return "";
  const differences = [
    ["纳入", (d.added || []).map(ref => inspect(ref))],
    ["变更", (d.changed || []).map(ref => `${inspect(ref)} ${previousLink(d.previousRelease, "evidence:" + ref, "旧记录")}`)],
    ["撤下", (d.removed || []).map(ref => previousLink(d.previousRelease, "evidence:" + ref, ref, ref))]
  ];
  return `<aside class="reason-delta" data-previous-release="${h(d.previousRelease)}">
    <p><b>修订依据</b> ${h(d.why)}</p>
    <details><summary>对照修订前的判断</summary>
      <p><b>原判断 · ${h(status[d.previousStatus] || d.previousStatus)}</b> ${h(d.previous)}</p>
      ${differences.filter(([, links]) => links.length).map(([label, links]) =>
        `<p><b>${label}</b> ${links.join("　")}</p>`).join("")}
      ${previousLink(d.previousRelease, p.id, "查看这一地标的旧版")}
    </details>
  </aside>`;
}

// Removed records no longer exist in the current edition. Name them from the edition we link to.
async function nameRemoved(delta) {
  const links = delta.querySelectorAll("[data-old-ref]");
  if (!links.length) return;
  const version = delta.dataset.previousRelease;
  try {
    const query = new URLSearchParams({ id: topic.id, release: version });
    const response = await fetch("/api/topic?" + query);
    if (!response.ok) return;
    const old = await response.json();
    if (old.release !== version) return;
    for (const link of links) {
      const item = old.evidence.find(e => e.id === link.dataset.oldRef);
      if (!item) continue;
      const source = old.sources.find(s => s.id === item.source);
      link.textContent = evidenceName(item, source) + " ↗";
      link.title = item.locator;
    }
  } catch {
    // The historical identifier and pinned link are usable offline.
  }
}

function prerequisites(requires) {
  if (!requires.length) return "";
  return `<section class="reason-premises"><h4>所需前提</h4>${requires.map(({id, reason}) => {
    if (!catalog.placeIds.has(id)) return "<p>这项前提在所选地标之外。</p>";
    const p = catalog.placesById.get(id);
    const claim = p.reasoning;
    return `<div data-requires="${h(id)}"><p>${h(reason)}</p>
      <details><summary>${h(p.landmark)} · ${h(p.title)}</summary>
        <p>${claim ? h(status[claim.status]) + " · " + h(claim.conclusion) : h(p.explanation[0])}</p>
        <ul>${p.conditions.map(s => `<li>${h(s)}</li>`).join("")}</ul>
        <div class="reason-links">${p.evidence.map(ref => inspect(ref)).join("")}</div>
      </details>
    </div>`;
  }).join("")}</section>`;
}

function sharedReferences(refs) {
  const mentions = new Map();
  for (const ref of new Set(refs)) {
    for (const term of new Set(catalog.evidenceById.get(ref)?.shared || [])) {
      if (!mentions.has(term)) mentions.set(term, []);
      mentions.get(term).push(ref);
    }
  }
  const overlaps = [...mentions].filter(([, ids]) => ids.length >= 2);
  if (!overlaps.length) return "";
  return `<details class="reason-shared"><summary>几项记录涉及相同对象或出处，独立性待核</summary>
    ${overlaps.map(([term, ids]) => `<p><b>${h(term)}</b> ${ids.map(id => inspect(id)).join("　")}</p>`).join("")}</details>`;
}

function basisGroup(label, basis, { byRole = false, bySource = false } = {}) {
  if (!basis.length) return "";
  return `<section class="reason-group">${label ? `<h4>${h(label)}</h4>` : ""}
    <ul>${basis.map(b => `<li class="reason-item" data-kind="${h(b.role)}">
      ${byRole ? "" : `<b>${h(roles[b.role])}</b>`} ${inspect(b.ref, b.role, bySource)}
      <p>${h(b.reason)}</p></li>`).join("")}</ul></section>`;
}

function basisHtml({view, basis}) {
  if (view === "conflict") {
    const group = role => basisGroup(roles[role], basis.filter(b => b.role === role), { byRole:true });
    return `<div class="reason-columns">${group("support")}${group("challenge")}</div>${group("limit")}${group("context")}`;
  }
  if (view === "joint") {
    const groups = new Map();
    for (const b of basis) {
      const key = catalog.evidenceById.get(b.ref).source;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(b);
    }
    const columns = [...groups].map(([key, items]) => {
      const source = catalog.sources.get(key);
      const sameAuthor = [...groups.keys()].some(k => k !== key && author(catalog.sources.get(k)) === author(source));
      return basisGroup(author(source) + (sameAuthor ? " · " + source.title : ""), items, { bySource:true });
    });
    return `<div class="reason-columns">${columns.join("")}</div>`;
  }
  if (view === "gap") {
    return `<div class="reason-columns reason-gap">${basisGroup("现有依据", basis)}</div>`;
  }
  return basisGroup(view === "chain" ? "本步依据" : "", basis);
}

function addExcerpt(card, id, expanded = false) {
  const item = catalog.evidenceById.get(id);
  if (!item?.excerpts?.length) return;
  card.querySelector(".observation")?.insertAdjacentHTML("afterend",
    `<details class="reason-quote"${expanded ? " open" : ""}><summary>原文摘录</summary>
      ${item.excerpts.map(txt => `<blockquote dir="auto">${h(txt)}</blockquote>`).join("")}</details>`);
}

function addReasoning(feedback, p) {
  const r = p.reasoning;
  // Place the inference immediately before the narrative. Keep the original paragraphs accessible.
  const view = document.createElement("section");
  view.className = "reasoning";
  view.dataset.reasoningId = p.id;
  view.dataset.view = r.view;
  view.dataset.status = r.status;
  view.innerHTML = `<p class="reason-status">${h(status[r.status])}</p>
    <p class="reason-claim">${h(r.conclusion)}</p>${deltaHtml(p)}
    <details class="reason-path" open><summary>${h(prompts[r.view])}</summary>
      ${prerequisites(r.requires)}${basisHtml(r)}${sharedReferences(r.basis.map(b => b.ref))}</details>`;
  const first = feedback.querySelector(".argument");
  if (first?.textContent === r.conclusion) {
    first.classList.add("reason-claim");
    view.querySelector(".reason-claim").replaceWith(first);
  }
  if (r.status === "conditional") {
    const conditions = feedback.querySelector(".argument-parts ul")?.parentElement;
    if (conditions) {
      conditions.parentElement.classList.add("reason-remaining");
      conditions.classList.add("reason-conditions");
      view.querySelector(".reason-claim").after(conditions);
    }
  }
  if (r.view === "gap") {
    const update = feedback.querySelector(".update-case");
    if (update) view.querySelector(".reason-gap").append(update);
  }
  const delta = view.querySelector(".reason-delta");
  if (delta) delta.querySelector("details").addEventListener("toggle", () => nameRemoved(delta), { once:true });
  (feedback.querySelector(".my-answer") || feedback.querySelector(".section-line")).after(view);
  feedback.querySelectorAll("[data-evidence-id]").forEach(card => addExcerpt(card, card.dataset.evidenceId));
}

function addSheetDetails(body) {
  const card = body.querySelector("[data-evidence-ready]");
  if (card) addExcerpt(card, card.dataset.evidenceReady, true);
  const note = body.querySelector(".pair-note");
  if (!note) return;
  const ids = [...body.querySelectorAll("select[data-choose]")].map(s => s.value);
  const joint = catalog.places.filter(p => ids.every(id => p.reasoning?.basis.some(b => b.ref === id)));
  note.insertAdjacentHTML("beforeend", sharedReferences(ids) + joint.map(p => {
    const rows = p.reasoning.basis.filter(b => ids.includes(b.ref));
    return `<section class="reason-pair"><h4>${h(p.title)}</h4><p>${h(p.reasoning.conclusion)}</p>
      ${basisGroup("", rows)}</section>`;
  }).join(""));
}

if (catalog && params.get("study") !== "1") {
  const station = document.getElementById("station");
  const sheetBody = document.getElementById("sheet-body");
  const sameEdition = () => document.getElementById("edition").textContent === `${topic.title}　·　版本 ${topic.revision}`;
  let jump = false;
  station.addEventListener("click", e => {
    jump = !!e.target.closest('[data-action="jump-evidence"]');
    // Native modal dismissal restores this exact reference, even for a pointer activation.
    e.target.closest('[data-action="inspect"]')?.focus({ preventScroll:true });
  });
  function render() {
    const feedback = station.querySelector("[data-feedback-ready]");
    const p = catalog.placesById.get(feedback?.dataset.feedbackReady);
    if (!p?.reasoning || feedback.querySelector("[data-reasoning-id]")) return;
    if (!sameEdition()) {
      feedback.insertAdjacentHTML("afterbegin", '<p role="status">专题刚刚更新。请刷新页面查看这一版的判断依据。</p>');
      return;
    }
    const focus = jump ? feedback.querySelector("#station-evidence") : document.activeElement?.closest("[data-evidence-id]");
    jump = false;
    addReasoning(feedback, p);
    focus?.scrollIntoView({ block:"start" });
  }
  new MutationObserver(render).observe(station, { childList:true });
  new MutationObserver(() => {
    if (sameEdition()) addSheetDetails(sheetBody);
  }).observe(sheetBody, { childList:true });
  render();
}
