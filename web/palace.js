import { escapeHtml, words, safeUrl, pageRange, author, evidenceName, makeCatalog } from "./catalog.js";
import { routeHtml, stationHtml, evidenceHtml } from "./views.js";
import { progressStore } from "./progress.js";

const $ = selector => document.querySelector(selector);
const h = escapeHtml;
const initialUrl = new URL(location.href);
const params = initialUrl.searchParams;
const topicId = params.get("topic") || "taosi";
const study = params.get("study") === "1";
const run = params.get("run") || "";
const release = params.get("release") || "";
const scope = params.has("places") ? new Set(params.get("places").split(",").map(s => s.trim()).filter(Boolean)) : null;
const context = { topic: topicId, scope: scope ? [...scope].sort() : null, run: study ? run : null, release };
const storageKey = `reading-palace/1/${JSON.stringify(context)}${study ? "/" + (params.get("mode") || "visual") : ""}`;
const storage = progressStore(storageKey);
const session = crypto.randomUUID?.() || String(Date.now());
const sessionStart = performance.now();
let topic, catalog, state, mode, channel, scene;
let stack = [], menuTopics = [], storageIssue = "", saveEnabled = true;
const meter = { whenPainted: Promise.resolve(null), lastPaint: null };
window.palace = meter;

function painted(action, started) {
  const id = state?.active;
  meter.whenPainted = new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => {
    const result = { action, place: id, ms: performance.now() - started };
    meter.lastPaint = result;
    document.dispatchEvent(new CustomEvent("palace:painted", { detail: result }));
    resolve(result);
  })));
}

function freshState() {
  return {
    schema: 1, topic: topicId, context, route: [], active: null, seenRevision: null, mode: "visual",
    records: Object.create(null), pairs: Object.create(null), pathDraft: "", events: []
  };
}

function loadState() {
  const blank = freshState();
  try {
    return storage.read(blank);
  } catch {
    saveEnabled = false;
    storageIssue = "浏览器储存暂时无法读取。本次记录仍可在「学习记录」中导出。";
    return blank;
  }
}

function showNotice() {
  const old = state.seenRevision && String(state.seenRevision) !== String(topic.revision) && !catalog.restricted;
  $("#notice").hidden = !storageIssue && !old;
  $("#notice").innerHTML = [h(storageIssue), old ? '这个专题已有新修订。<button type="button" class="text-link" data-action="changes">查看变动和相关地标</button>' : ""].filter(Boolean).join(" ");
}

function save(row) {
  if (!saveEnabled) return;
  try {
    storage.write(state, row);
  } catch {
    saveEnabled = false;
    storageIssue = "浏览器储存空间不可用。本次作答已保留在当前窗口，请在「学习记录」中导出。";
    if (topic && catalog) showNotice();
  }
}

function recFor(id) {
  if (!Object.hasOwn(state.records, id)) {
    state.records[id] = { phase: "predict", prediction: "", recallDraft: "", lastRecall: "", completed: 0, visits: 0 };
  }
  return state.records[id];
}

function log(action, extra = {}) {
  const item = { id: crypto.randomUUID?.() || `${Date.now()}-${Math.random()}`,
    at: new Date().toISOString(), ms: Math.round(performance.now() - sessionStart), session,
    topic: topic.id, revision: topic.revision, release: topic.release || release, run: study ? run : null, mode, place: state.active, action, ...extra };
  state.events.push(item);
  save(item);
  if (!study || !run) return;
  const notification = { type: "study-event", run, action, mode, at: item.at, place: item.place, evidence: item.evidence || "" };
  if (channel) channel.postMessage(notification);
  else if (window.opener) window.opener.postMessage(notification, location.origin);
  else if (window.parent !== window) window.parent.postMessage(notification, location.origin);
}

function announce(message) {
  $("#a11y-live").textContent = message;
}

function refresh() {
  const p = catalog.placesById.get(state.active);
  document.body.dataset.mode = mode;
  $("#app").dataset.activePlace = p.id;
  $("#station").innerHTML = stationHtml(p, recFor(p.id), catalog);
  $("#route").innerHTML = routeHtml(catalog, p.id, state.records, mode);
  const count = catalog.places.filter(x => recFor(x.id).completed).length;
  $("#route-progress").textContent = `已写重建 ${count} / ${catalog.places.length}`;
  $(".modes").hidden = study;
  $("#fixed-mode").hidden = !study;
  $("#fixed-mode").textContent = mode === "text" ? "文字版" : "空间版";
  document.querySelectorAll(".modes button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
}

function setHash(id, replace = false) {
  const url = new URL(location.href);
  url.hash = encodeURIComponent(id);
  if (url.href !== location.href) history[replace ? "replaceState" : "pushState"](null, "", url);
}

function go(id, { focus = true, replace = false, fromHistory = false, origin = "route" } = {}) {
  if (!catalog.placeIds.has(id)) return;
  const started = performance.now();
  const rec = recFor(id);
  const revisiting = rec.visits > 0;
  state.active = id;
  rec.visits++;
  rec.lastVisit = new Date().toISOString();
  log(revisiting ? "revisit" : "visit", { origin });
  if (!fromHistory) setHash(id, replace);
  refresh();
  if (focus) {
    $("#station").focus({ preventScroll: true });
    $("#station").scrollIntoView({ block: "start" });
  }
  painted("place", started);
}

function reveal(origin = "prediction", targetEvidence = "") {
  const started = performance.now();
  const rec = recFor(state.active);
  if (rec.phase === "predict" && rec.prediction.trim()) log("prediction", { answer: rec.prediction });
  rec.phase = "feedback";
  rec.seenRevision = topic.revision;
  log("reveal", { origin });
  refresh();
  if (targetEvidence || origin === "jump-evidence") {
    const card = targetEvidence ? document.querySelector(`[data-evidence-id="${CSS.escape(targetEvidence)}"]`) : $("#station-evidence");
    if (card) {
      card.focus({ preventScroll: true });
      card.scrollIntoView({ block: "start" });
    }
    log("evidence", { evidence: targetEvidence, origin });
  } else {
    announce("本站解释、条件与逐项依据已展开。");
  }
  painted("feedback", started);
}

function showEvidence(id, fromSearch = false) {
  if (!catalog.evidenceIds.has(id)) return;
  const owner = catalog.owner(id, state.active);
  if (fromSearch && owner) {
    closeSheet();
    if (owner.id !== state.active) go(owner.id, { focus: false, origin: "search" });
    reveal("search", id);
  } else {
    log("evidence", { evidence: id, origin: scene?.name || "station" });
    openSheet("inspect", { id }, Boolean(scene));
  }
}

function currentPlace() {
  return catalog.placesById.get(state.active);
}

const titles = { search: "查找问题或证据", sources: "版本与阅读范围", changes: "修订记录", records: "学习记录",
  compare: "对读两项证据", inspect: "查核依据", page: "原版单页", walk: "凭记忆重走路径", topics: "已建专题" };

function openSheet(name, props = {}, nest = false) {
  const started = performance.now();
  if (nest && scene) stack.push(scene);
  else stack = [];
  scene = { name, ...props };
  const dialog = $("#sheet");
  dialog.dataset.sheet = name;
  if (!dialog.open) dialog.showModal();
  drawSheet();
  dialog.scrollTop = 0;
  if (name === "search") $("#find").focus();
  else $("#sheet-title").focus?.({ preventScroll: true });
  painted(name, started);
}

function finishSearch(chosen) {
  if (scene?.name !== "search" || !scene.q?.trim()) return;
  const matches = catalog.search(scene.q);
  log(matches.length ? "search-query" : "search-miss", { query: scene.q, count: matches.length, chosen: chosen || null });
}

function closeSheet() {
  if (!scene) return;
  finishSearch();
  scene = null;
  stack = [];
  if ($("#sheet").open) $("#sheet").close();
}

function drawSearchResults() {
  const matches = catalog.search(scene.q || "");
  $("#find-count").textContent = scene.q?.trim() ? `找到 ${matches.length} 项${matches.length > 40 ? "，显示前 40 项" : ""}` : "可从地标开始";
  $("#found").innerHTML = matches.length ? matches.slice(0, 40).map(d => `<li><button type="button" data-action="result" data-type="${d.type}" data-id="${h(d.id)}"><small>${h(d.type === "place" ? "地标" : `依据 · ${d.group}`)}</small><strong>${h(d.title)}</strong><span>${h(words(d.summary).slice(0, 160))}</span></button></li>`).join("") : '<li class="empty">可尝试墓号、书名、页码或较短的关键词。</li>';
}

function sourceCatalog() {
  const ids = [...catalog.visibleSourceIds];
  const editions = ids.map(id => {
    const source = catalog.sources.get(id);
    if (!source) return "";
    const related = catalog.evidence.filter(e => e.source === id);
    const pp = pageRange(related.flatMap(e => e.pages || []));
    const reading = !catalog.restricted && source.reading ? words(source.reading) : "";
    const entry = !catalog.restricted ? safeUrl(source.url) : "";
    return `<section class="item"><h3>${h(source.title)}</h3><p>${h(author(source))} · ${h(words(source.edition))}</p>
      ${reading ? `<p>${h(reading)}</p>` : ""}${pp ? `<p class="aux">本范围已标引的物理页　${h(pp)}</p>` : ""}
      ${entry ? `<a class="text-link" data-action="source" href="${h(entry)}" target="_blank" rel="noopener noreferrer">来源入口 ↗</a>` : ""}</section>`;
  }).join("");
  if (catalog.restricted || !topic.release || !Array.isArray(topic.auditFiles)) return editions;
  const files = topic.auditFiles.filter(path => typeof path === "string" && path.split("/").every(part => part && part !== "." && part !== ".."));
  if (!files.length) return editions;
  const base = `/proof/${encodeURIComponent(topic.id)}/${encodeURIComponent(topic.release)}/`;
  const links = files.map(path => {
    const fileName = path.split("/").at(-1);
    const label = fileName === "audit.md" ? "逐项核证簿" : fileName;
    return `<a href="${h(base + path.split("/").map(encodeURIComponent).join("/"))}" target="_blank" rel="noopener noreferrer" data-action="source">${h(label)} ↗</a>`;
  });
  return editions + `<section class="item"><h3>本版核证档案</h3><div class="source-links">${links.join("")}</div></section>`;
}

function revisionList() {
  const list = (topic.changes || []).filter(change => !catalog.restricted ||
    (change.affected?.length && change.affected.every(id => catalog.placeIds.has(id))));
  return list.length ? [...list].reverse().map(change => `<section class="item">
    <p class="aux">${h(change.date)}</p><p>${h(words(change.summary))}</p>
    <div class="source-links">${(change.affected || []).filter(id => catalog.placeIds.has(id)).map(id => `<button type="button" class="text-link" data-action="go" data-place-id="${h(id)}">${h(catalog.placesById.get(id).landmark)} →</button>`).join("")}</div></section>`).join("") : '<p class="empty">本次选段没有单独登记的修订。</p>';
}

const eventLabels = {
  open: "打开专题", visit: "到访", revisit: "回访", reveal: "展开解释", prediction: "保存判断",
  recall: "提交重建", "recall-start": "开始重建", "recall-back": "回看解释", evidence: "调取证据",
  source: "回查来源", "page-visible": "原页显示", "page-failed": "原页打开失败",
  compare: "对读", "pair-answer": "比较并查核来源", walk: "重走路径", "walk-answer": "提交路径重建",
  "search-query": "查找", "search-miss": "查找无结果", search: "打开查找", conceal: "收起解释", mode: "更换显示方式",
  changes: "查看修订", versions: "核对版本", hidden: "离开窗口", visible: "回到窗口", "test-return": "返回测量窗口"
};

function recordList() {
  const total = state.events.length;
  const graded = state.events.filter(x => ["recall", "walk-answer", "pair-answer"].includes(x.action) && x.answer?.trim()).length;
  const latest = state.events.slice(-60).reverse();
  return `<div class="record-grid"><span>访问地标 ${catalog.places.filter(p => recFor(p.id).visits > 0).length} / ${catalog.places.length}</span><span>已作答的重建与对读 ${graded} 次</span></div>
    <p class="storage-note">草稿会保存在当前浏览器。导出文件含本站作答、提示、回查、修订版本和时间，可留作备份。</p>
    <div class="actions"><button type="button" class="primary" data-action="export">导出完整记录</button>
    ${!study ? '<button type="button" class="text-link" data-action="choose-backup">从备份合并记录</button><input type="file" id="backup-file" accept=".json,application/json" hidden>' : ""}</div>
    <p role="status" id="backup-status" class="aux"></p>
    <details class="records-list"><summary>查看最近 ${latest.length} 条记录（共 ${total} 条）</summary><ol>
    ${latest.map(event => `<li><span class="aux">${h(new Date(event.at).toLocaleString("zh-CN"))}</span>　${h(eventLabels[event.action] || event.action)}
      ${catalog.placeIds.has(event.place) ? ` · ${h(catalog.placesById.get(event.place).landmark)}` : ""}
      ${event.query ? ` · ${h(event.query)}` : ""}${event.answer ? `<span class="own-quote">${h(event.answer)}</span>` : ""}</li>`).join("")}</ol></details>`;
}

function pairDefaults() {
  const items = currentPlace().evidence.map(id => catalog.evidenceById.get(id)).filter(Boolean);
  const first = items[0] || catalog.evidence[0];
  const second = [...items, ...catalog.evidence].find(e => e.id !== first.id && e.source !== first.source)
    || catalog.evidence.find(e => e.id !== first.id);
  return { left: first.id, right: second.id, checked: false };
}

function pairKey() {
  return JSON.stringify([scene.left, scene.right].sort());
}

function relationText(left, right) {
  const a = catalog.ancestors(left.id), b = catalog.ancestors(right.id);
  const shared = [...a].filter(id => b.has(id));
  if (shared.length) {
    const refs = shared.map(id => `<button type="button" class="inline-link" data-action="inspect" data-id="${h(id)}">${h(catalog.evidenceById.get(id).locator)}</button>`);
    return `两条依据链都能追到 ${refs.join("、")}。同一批材料可以包含不同观察。请核对两位作者分别采用了哪一条记录，再判断独立支持有几份。`;
  }
  const sources = new Set([...a].map(id => catalog.evidenceById.get(id).source));
  const common = [...new Set([...b].map(id => catalog.evidenceById.get(id).source))].filter(id => sources.has(id));
  if (common.length) return `两条依据链都经过${h(common.map(id => catalog.sources.get(id)?.title || id).join("、"))}。仍须核对具体观察和图表是否相同。`;
  return "目前的依据链尚未登记共同记录。请比较采集对象、记录方式和转引出处，再判断它们能否独立支撑同一解释。";
}

function compareView() {
  const left = catalog.evidenceById.get(scene.left), right = catalog.evidenceById.get(scene.right);
  const selector = (name, value, other, label) => `<label>${label}<select data-choose="${name}" aria-label="${label}">${catalog.evidence.map(e => `<option value="${h(e.id)}"${e.id === value ? " selected" : ""}${e.id === other ? " disabled" : ""}>${h(evidenceName(e, catalog.sources.get(e.source)))} · ${h(e.locator)}</option>`).join("")}</select></label>`;
  return `<div class="pair-selectors">${selector("left", left.id, right.id, "第一份材料")}${selector("right", right.id, left.id, "第二份材料")}</div>
    <div class="pair-cols">${evidenceHtml(left, catalog, { verification: scene.checked })}${evidenceHtml(right, catalog, { verification: scene.checked })}</div>
    <section class="pair-writing"><h3>并读后的判断</h3><label for="pair-answer">两份材料各自支持哪一步？它们依据的观察是否独立？</label>
    <textarea id="pair-answer" rows="2" data-write="pair"${scene.checked ? " readonly" : ""}>${h(scene.checked ? scene.answer : state.pairs[pairKey()] || "")}</textarea>
    <div class="actions">${scene.checked
      ? '<button type="button" class="quiet-link" data-action="pair-again">收起核证，重新比较</button>'
      : '<button type="button" class="primary" data-action="pair-check">核对已登记的来源关系</button>'}</div>
    ${scene.checked ? `<div class="pair-note" role="status">${relationText(left, right)}</div>` : ""}</section>`;
}

function walkView() {
  if (!scene.checked) return `<section class="walk-answer"><label for="path-answer">从记得的第一个地标出发，写下经过的次序。每到一处，说明它解决什么问题、依靠什么材料，以及你在哪一步会保留判断。</label>
    <textarea id="path-answer" data-write="walk" rows="6" placeholder="按自己的记忆写。">${h(state.pathDraft)}</textarea><div class="actions">
    <button type="button" class="primary" data-action="walk-submit">保存重建，展开路径</button><button type="button" class="quiet-link" data-action="close">回到专题</button></div></section>`;
  return `<section><h3>我重建的路径</h3><p class="own-quote">${h(scene.answer)}</p><ol class="walk-list">
    ${catalog.places.map(p => `<li><strong>${h(p.landmark)} · ${h(p.title)}</strong><p>${h((p.explanation || [p.question])[0])}</p>
    ${(p.evidence || []).slice(0, 2).map(id => catalog.evidenceIds.has(id) ? `<button type="button" class="inline-link" data-action="inspect" data-id="${h(id)}">${h(catalog.evidenceById.get(id).locator)}</button>` : "").join(" / ")}
    </li>`).join("")}</ol><div class="actions"><button type="button" class="primary" data-action="walk-again">重新闭卷</button></div></section>`;
}

function singlePageView() {
  const item = catalog.evidenceById.get(scene.id);
  return `<p class="target-note">${h(evidenceName(item, catalog.sources.get(item.source)))} · ${h(scene.label)}</p>
    <p class="aux" id="page-state" role="status">正在从本地打开单页…</p>
    <img class="source-frame" id="source-frame" alt="${h(scene.label)} · ${h(item.locator)}" src="${h(scene.url)}">
    <a class="text-link" href="${h(scene.url)}" target="_blank" rel="noopener noreferrer" data-action="source" data-evidence="${h(item.id)}">在新窗口查看原尺寸 ↗</a>`;
}

function markImage() {
  const image = $("#source-frame");
  if (!image) return;
  const id = scene.id;
  const ready = () => {
    if (!image.isConnected || image.dataset.pageReady) return;
    const ok = image.naturalWidth > 0;
    image.dataset.pageReady = String(ok);
    $("#page-state").textContent = ok ? "" : "本地单页未打开。可用下面的链接重试。";
    log(ok ? "page-visible" : "page-failed", { evidence: id });
    painted(ok ? "page" : "page-failed", scene.started || performance.now());
  };
  image.addEventListener("load", ready, { once: true });
  image.addEventListener("error", ready, { once: true });
  if (image.complete) ready();
}

function drawSheet() {
  $("#sheet").dataset.sheet = scene.name;
  $("#sheet-title").textContent = titles[scene.name];
  $("#sheet-back").hidden = stack.length === 0;
  let body;
  switch (scene.name) {
    case "search":
      body = `<label class="sr" for="find">检索专题</label><input id="find" type="search" autocomplete="off" placeholder="输入问题、墓号、作者或页码" value="${h(scene.q || "")}">
        <p class="aux" id="find-count" aria-live="polite"></p><ul class="result-list" id="found"></ul>`;
      break;
    case "sources": body = sourceCatalog(); break;
    case "changes": body = revisionList(); break;
    case "records": body = recordList(); break;
    case "compare": body = compareView(); break;
    case "walk": body = walkView(); break;
    case "inspect": body = `<div data-evidence-ready="${h(scene.id)}">${evidenceHtml(catalog.evidenceById.get(scene.id), catalog)}</div>`; break;
    case "page": body = singlePageView(); break;
    case "topics":
      body = menuTopics.map(t => `<section class="item"><button type="button" class="text-link" data-action="topic-select" data-id="${h(t.id)}">${h(t.title)} →</button></section>`).join(""); break;
  }
  $("#sheet-body").innerHTML = body;
  if (scene.name === "search") drawSearchResults();
  if (scene.name === "page") markImage();
}

function downloadRecords() {
  const file = JSON.stringify({ format: "reading-palace-records-v1", exportedAt: new Date().toISOString(),
    topic: topic.id, revision: topic.revision, release: topic.release || release, context, state }, null, 2);
  const url = URL.createObjectURL(new Blob([file], { type: "application/json;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = `记忆宫殿-${topic.id}-${new Date().toISOString().slice(0, 10)}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

async function importRecords(file) {
  const out = $("#backup-status");
  if (!file || study) return;
  try {
    const data = JSON.parse(await file.text());
    if (data.format !== "reading-palace-records-v1" || data.topic !== topic.id ||
        JSON.stringify(context) !== JSON.stringify(data.context) || !Array.isArray(data.state?.events)) {
      throw new Error("请选取这个专题、同一地标范围的学习备份。");
    }
    const saved = data.state;
    const combined = new Map(state.events.map(e => [e.id, e]));
    const initial = combined.size;
    for (const row of saved.events) {
      if (row && typeof row.id === "string" && typeof row.at === "string" && typeof row.action === "string" &&
          (!row.place || catalog.placeIds.has(row.place)) && !combined.has(row.id)) {
        combined.set(row.id, row);
        if (saveEnabled) storage.writeRow(row);
      }
    }
    for (const p of catalog.places) {
      const newer = saved.records?.[p.id];
      if (!newer || typeof newer !== "object") continue;
      const local = recFor(p.id);
      const remoteTime = newer.edited || newer.lastVisit || "";
      const localTime = local.edited || local.lastVisit || "";
      if (remoteTime > localTime || !local.visits) {
        for (const key of ["prediction", "recallDraft", "lastRecall", "edited", "lastVisit", "seenRevision"]) {
          if (typeof newer[key] === "string") local[key] = newer[key];
        }
        if (["predict", "feedback", "recall"].includes(newer.phase)) local.phase = newer.phase;
      }
    }
    state.events = [...combined.values()].sort((a, b) => String(a.at).localeCompare(String(b.at)));
    for (const p of catalog.places) {
      const rows = state.events.filter(e => e.place === p.id);
      const rec = recFor(p.id);
      rec.completed = rows.filter(e => e.action === "recall").length;
      rec.visits = rows.filter(e => e.action === "visit" || e.action === "revisit").length;
    }
    if (!state.pathDraft && typeof saved.pathDraft === "string") state.pathDraft = saved.pathDraft;
    for (const [key, answer] of Object.entries(saved.pairs || {})) {
      if (!state.pairs[key] && typeof answer === "string") state.pairs[key] = answer;
    }
    save();
    refresh();
    drawSheet();
    $("#backup-status").textContent = `已合并 ${combined.size - initial} 条新记录。重复记录只保留一次。`;
  } catch (error) {
    if (out) out.textContent = error instanceof SyntaxError ? "所选文件无法作为 JSON 读取。" : error.message;
  }
}

function nonempty(id) {
  const field = $(id);
  field.setCustomValidity(field.value.trim() ? "" : "请先写下你的重建；要回看，可选旁边的按钮。");
  if (!field.reportValidity()) { field.focus(); return false; }
  return true;
}

function switchMode(newMode) {
  if (study || !["text", "visual"].includes(newMode) || mode === newMode) return;
  mode = newMode;
  state.mode = mode;
  const url = new URL(location.href);
  url.searchParams.set("mode", mode);
  history.replaceState(null, "", url);
  log("mode");
  refresh();
}

function onAction(event) {
  const control = event.target.closest?.("[data-action]");
  if (!control || !catalog) return;
  const { action } = control.dataset;
  if (action === "page" || action === "source") {
    const evidence = control.dataset.evidence || "";
    log("source", { evidence, label: control.dataset.label || control.textContent.trim(), url: control.href });
    if (action === "source" || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const url = safeUrl(control.href);
    const item = catalog.evidenceById.get(evidence);
    if (!item || !catalog.links(item).some(l => l.kind === "page" && safeUrl(l.url) === url)) return;
    openSheet("page", { id: evidence, label: control.dataset.label, url, started: performance.now() }, Boolean(scene));
    return;
  }
  const rec = recFor(state.active);
  switch (action) {
    case "go":
      closeSheet(); go(control.dataset.placeId); break;
    case "reveal":
      reveal(); break;
    case "conceal":
      rec.phase = "predict"; log("conceal"); refresh(); $("#prediction").focus({ preventScroll: true }); break;
    case "jump-evidence":
      reveal("jump-evidence"); break;
    case "recall":
      rec.phase = "recall"; log("recall-start"); refresh(); $("#recall").focus(); break;
    case "submit-recall":
      if (!nonempty("#recall")) return;
      rec.lastRecall = rec.recallDraft;
      rec.recallDraft = "";
      rec.completed++;
      rec.edited = new Date().toISOString();
      log("recall", { answer: rec.lastRecall });
      reveal("reconstruction");
      $("#station").scrollIntoView({ block: "start" });
      break;
    case "cancel-recall":
      log("recall-back"); reveal("assisted"); break;
    case "walk":
      log("walk"); openSheet("walk", { checked: false }); break;
    case "walk-submit":
      if (!nonempty("#path-answer")) return;
      scene.answer = state.pathDraft;
      state.pathDraft = "";
      log("walk-answer", { answer: scene.answer });
      scene.checked = true; drawSheet(); $("#sheet").scrollTop = 0; break;
    case "walk-again":
      state.pathDraft = ""; scene.checked = false; log("walk"); drawSheet(); $("#path-answer").focus(); break;
    case "compare":
      if (catalog.evidence.length < 2) return;
      log("compare"); openSheet("compare", pairDefaults()); break;
    case "pair-check":
      scene.answer = state.pairs[pairKey()] || "";
      state.pairs[pairKey()] = "";
      log(scene.answer.trim() ? "pair-answer" : "pair-check", { evidence: scene.left, otherEvidence: scene.right, answer: scene.answer });
      scene.checked = true; drawSheet(); $(".pair-note").scrollIntoView({ block: "nearest" }); break;
    case "pair-again":
      scene.checked = false; drawSheet(); $("#pair-answer").focus(); break;
    case "inspect":
      showEvidence(control.dataset.id); break;
    case "search":
      log("search"); openSheet("search", { q: "" }); break;
    case "result": {
      const id = control.dataset.id;
      finishSearch(id);
      scene.q = "";
      if (control.dataset.type === "place") { closeSheet(); go(id, { origin: "search" }); }
      else showEvidence(id, true);
      break;
    }
    case "mode":
      switchMode(control.dataset.mode); break;
    case "sources":
      log("versions"); openSheet("sources"); break;
    case "changes":
      state.seenRevision = topic.revision;
      log("changes"); showNotice(); openSheet("changes"); break;
    case "records":
      openSheet("records"); break;
    case "export":
      downloadRecords(); break;
    case "choose-backup":
      if (!study) $("#backup-file").click(); break;
    case "topics":
      if (!catalog.restricted) openSheet("topics"); break;
    case "topic-select":
      if (!catalog.restricted && menuTopics.some(t => t.id === control.dataset.id)) {
        const url = new URL("/", location.origin);
        url.searchParams.set("topic", control.dataset.id);
        url.searchParams.set("mode", mode);
        location.assign(url);
      }
      break;
    case "sheet-back":
      if (stack.length) { scene = stack.pop(); drawSheet(); $("#sheet").scrollTop = 0; }
      break;
    case "close":
      closeSheet(); break;
  }
}

document.addEventListener("click", onAction);
document.addEventListener("input", event => {
  const field = event.target;
  if (!state || !(field instanceof HTMLElement)) return;
  if (field.id === "find" && scene?.name === "search") {
    scene.q = field.value; drawSearchResults(); return;
  }
  const binding = field.dataset.write;
  if (!binding) return;
  field.setCustomValidity("");
  const rec = recFor(state.active);
  switch (binding) {
    case "prediction": rec.prediction = field.value; rec.edited = new Date().toISOString(); break;
    case "recall": rec.recallDraft = field.value; rec.edited = new Date().toISOString(); break;
    case "walk": state.pathDraft = field.value; break;
    case "pair": state.pairs[pairKey()] = field.value; break;
  }
  save();
});
document.addEventListener("change", event => {
  const field = event.target;
  if (field.id === "backup-file") { void importRecords(field.files?.[0]); return; }
  if (scene?.name !== "compare" || !(field instanceof HTMLSelectElement) || !catalog.evidenceIds.has(field.value)) return;
  const side = field.dataset.choose;
  if (!["left", "right"].includes(side)) return;
  scene[side] = field.value; scene.checked = false;
  log("compare", { evidence: scene.left, otherEvidence: scene.right });
  drawSheet(); document.querySelector(`[data-choose="${side}"]`)?.focus();
});
document.addEventListener("keydown", event => {
  if (!catalog || event.isComposing) return;
  if (event.key === "Escape" && scene) {
    event.preventDefault(); closeSheet(); return;
  }
  if (event.target.id === "find" && event.key === "Enter") {
    event.preventDefault();
    const result = $("#found button");
    if (result) result.click();
    else { finishSearch(); announce("未找到相符材料。"); }
    return;
  }
  const typing = event.target.matches?.("input,textarea,select,[contenteditable=true]");
  if ((!typing && event.key === "/" && !event.ctrlKey && !event.metaKey && !scene) ||
      ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k" && (!scene || scene.name === "search"))) {
    event.preventDefault();
    if (scene?.name === "search") $("#find").focus();
    else { log("search"); openSheet("search", { q: "" }); }
  }
});
$("#sheet").addEventListener("cancel", event => { event.preventDefault(); closeSheet(); });
$("#sheet").addEventListener("click", event => {
  if (event.target !== $("#sheet")) return;
  const rect = $("#sheet").getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) closeSheet();
});
document.addEventListener("visibilitychange", () => {
  if (state?.active) log(document.hidden ? "hidden" : "visible");
});
window.addEventListener("storage", event => {
  if (!state) return;
  try { storage.accept(state, event.key, event.newValue, document.activeElement?.dataset.write); }
  catch { announce("另一个窗口的记录暂时无法合并。"); }
});

function decodeHash() {
  try { return decodeURIComponent(location.hash.slice(1)); } catch { return ""; }
}

function selectedFromHash(hash) {
  if (catalog.placeIds.has(hash)) return hash;
  if (hash.startsWith("place-") && catalog.placeIds.has(hash.slice(6))) return hash.slice(6);
  return null;
}

window.addEventListener("hashchange", () => {
  if (!catalog) return;
  closeSheet();
  const hash = decodeHash(), id = selectedFromHash(hash);
  if (id && id !== state.active) go(id, { fromHistory: true, origin: "history" });
  else if (hash.startsWith("evidence:") && catalog.evidenceIds.has(hash.slice(9))) showEvidence(hash.slice(9), true);
  else if (!id) setHash(state.active, true);
});

async function boot() {
  const started = performance.now();
  const api = new URL("/api/topic", location.origin);
  api.searchParams.set("id", topicId);
  if (release) api.searchParams.set("release", release);
  const response = await fetch(api, { cache: "no-store" });
  if (!response.ok) throw new Error("所选专题或发布版本无法打开。");
  topic = await response.json();
  if (release && topic.release !== release) throw new Error("返回的专题与指定版本不一致。");
  if (topic.id !== topicId || !Array.isArray(topic.places) || !Array.isArray(topic.evidence) || !Array.isArray(topic.sources)) {
    throw new Error("专题数据不完整。");
  }
  state = loadState();
  catalog = makeCatalog(topic, scope, Array.isArray(state.route) ? state.route : [], study);
  if (!catalog.places.length || (scope && [...scope].some(id => !catalog.placeIds.has(id)))) {
    throw new Error("本次学习指定的地标在这个版本中无法找到。");
  }
  mode = (params.get("mode") || state.mode) === "text" ? "text" : "visual";
  if (!state.seenRevision) state.seenRevision = topic.revision;
  state.route = catalog.order;
  state.mode = mode;
  if (study && run && "BroadcastChannel" in window) {
    try { channel = new BroadcastChannel("palace-study"); } catch { /* A containing study window can receive postMessage. */ }
  }
  document.title = `${topic.title} · 记忆宫殿`;
  $("#topic-title").textContent = topic.title;
  $("#topic-sub").textContent = topic.subtitle || "";
  $("#topic-question").textContent = topic.question || "";
  $("#edition").textContent = `${topic.title}　·　版本 ${topic.revision}`;
  $("#study-entry").hidden = catalog.restricted;
  $("#home").href = initialUrl.pathname + initialUrl.search;
  $("#home").addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    window.scrollTo({ top: 0 });
    $("#topic-title").focus?.({ preventScroll: true });
  });
  $("#workspace").hidden = false; $("#tools").hidden = false; $("#loading").hidden = true;
  const hash = decodeHash();
  const id = selectedFromHash(hash) || (catalog.placeIds.has(state.active) ? state.active : catalog.places[0].id);
  state.active = id;
  log("open");
  go(id, { focus: false, replace: true, origin: "open" });
  if (hash.startsWith("evidence:") && catalog.evidenceIds.has(hash.slice(9))) showEvidence(hash.slice(9), true);
  showNotice();
  $("#app").setAttribute("aria-busy", "false");
  $("#app").dataset.appReady = "true";
  painted("open", started);
  if (!catalog.restricted) {
    fetch("/api/topics").then(r => r.ok ? r.json() : []).then(list => {
      if (Array.isArray(list) && list.length > 1) { menuTopics = list; $("#topic-switch").hidden = false; }
    }).catch(() => {});
  }
}

boot().catch(error => {
  $("#workspace").hidden = true; $("#tools").hidden = true; $("#loading").hidden = false;
  $("#loading").textContent = `${error.message} 请确认本地服务已经启动，并从已发布的专题或指定的测试入口重新进入。`;
  $("#app").setAttribute("aria-busy", "false");
});
