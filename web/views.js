import { escapeHtml, words, safeUrl, folio, author, evidenceName } from "./catalog.js";

const h = escapeHtml;

function locusMark(place, number) {
  const symbols = { "登记台": "ledger", "棺足": "end", "食案": "table", "宾席": "seat" };
  const kind = place.symbol || symbols[place.landmark];
  if (["ledger", "end", "table", "seat"].includes(kind)) {
    return `<span class="locus-mark mark-${kind}" aria-hidden="true"><i></i><b></b><em></em></span>`;
  }
  return `<span class="locus-mark mark-generic" aria-hidden="true"><i>${number}</i></span>`;
}

function routeHtml(catalog, active, records, mode) {
  const points = catalog.places.map((place, index) => {
    const slot = catalog.slots.get(place.id);
    const row = Math.floor(slot / 2);
    return { place, index, row, col: row % 2 ? 1 - (slot % 2) : slot % 2 };
  });
  const rows = [...new Set(points.map(p => p.row))];
  for (const p of points) p.drawRow = rows.indexOf(p.row);
  function link(point, visual) {
    const { place, index, col, drawRow } = point;
    const rec = records[place.id];
    const current = place.id === active;
    const status = rec?.completed ? "已写重建" : rec?.visits ? "已到访" : "";
    const count = String(index + 1).padStart(2, "0");
    const aria = `第${index + 1}站 ${place.landmark}，${place.title}${status ? "，" + status : ""}`;
    const css = visual ? `style="grid-column:${col + 1};grid-row:${drawRow + 1}"` : "";
    return `<button class="locus${current ? " current" : ""}${rec?.completed ? " reconstructed" : ""}" type="button"
      data-action="go" data-place-id="${h(place.id)}" ${css} aria-current="${current ? "step" : "false"}" aria-label="${h(aria)}">
      ${visual ? locusMark(place, count) : ""}
      <span class="locus-label"><span class="step-no">${count}</span><strong>${h(place.landmark)}</strong></span>
      <span class="locus-task">${h(place.title)}</span>
      ${rec?.completed ? '<span class="locus-check" aria-hidden="true">✓</span>' : ""}
    </button>`;
  }
  if (mode === "text") {
    return `<nav aria-label="专题地标"><ol class="text-route">${points.map(p => `<li>${link(p, false)}</li>`).join("")}</ol></nav>`;
  }
  function horizontal(row) {
    return `<i class="thread across" aria-hidden="true" style="--r:${row}"></i>`;
  }
  function vertical(col, begin, end) {
    return `<i class="thread down" aria-hidden="true" style="--c:${col};--r:${begin};--rows:${end - begin}"></i>`;
  }
  const joins = [];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i];
    if (a.drawRow !== b.drawRow) joins.push(vertical(a.col, a.drawRow, b.drawRow));
    if (a.col !== b.col) joins.push(horizontal(b.drawRow));
  }
  return `<nav class="map-window" aria-label="专题地标"><div class="route-map" style="--rows:${Math.max(rows.length, 1)}">
    ${joins.join("")}${points.map(p => link(p, true)).join("")}
  </div></nav>`;
}

function evidenceHtml(item, catalog, { inline = false, verification = true } = {}) {
  const source = catalog.sources.get(item.source);
  const parents = catalog.dependencies(item);
  const refs = parents.map(p => `<button class="inline-link" type="button" data-action="inspect" data-id="${h(p.id)}">${h(evidenceName(p, catalog.sources.get(p.source)))}</button>`);
  const links = catalog.links(item).map(link => {
    const page = link.kind === "page";
    return `<a href="${h(safeUrl(link.url))}" target="_blank" rel="noopener noreferrer" data-action="${page ? "page" : "source"}"
      data-evidence="${h(item.id)}" data-label="${h(link.label || "阅读来源")}">${h(link.label || "阅读来源")} <span aria-hidden="true">${page ? "▧" : "↗"}</span></a>`;
  });
  return `<article class="evidence-card"${inline ? ` data-evidence-id="${h(item.id)}" tabindex="-1"` : ""}>
    <div class="evidence-meta"><span class="kind">${h(item.kind || "材料")}</span><span class="folio">${h(folio(item))}</span></div>
    <h4>${h(item.locator || evidenceName(item, source))}</h4>
    <p class="credit">${h(author(source))}${source?.title && source.title !== author(source) ? ` · <cite>${h(source.title)}</cite>` : ""}</p>
    <p class="observation">${h(words(item.observation))}</p>
    ${verification && item.check ? `<p class="audit-line"><b>核证</b>${h(words(item.check))}</p>` : ""}
    ${verification && refs.length ? `<div class="audit-line parentage"><b>依据所从</b>${refs.join('<span class="ref-sep"> / </span>')}</div>` : ""}
    ${links.length ? `<div class="source-links">${links.join("")}</div>` : ""}
  </article>`;
}

function comparisonTable(table) {
  if (!table?.headers?.length || !Array.isArray(table.rows) || !table.rows.length) return "";
  return `<div class="comparison-scroll" tabindex="0" aria-label="${h(table.caption || "案例对照")}"><table class="comparison-table">
    <caption>${h(table.caption || "案例对照")}</caption>
    <thead><tr>${table.headers.map(t => `<th scope="col">${h(words(t))}</th>`).join("")}</tr></thead>
    <tbody>${table.rows.map(row => `<tr>${row.map((cell, index) => index ? `<td>${h(words(cell))}</td>` : `<th scope="row">${h(words(cell))}</th>`).join("")}</tr>`).join("")}</tbody>
  </table></div>`;
}

function feedbackHtml(p, rec, catalog) {
  const records = (p.evidence || []).map(id => catalog.evidenceById.get(id)).filter(e => e && catalog.evidenceIds.has(e.id));
  const conditions = (p.conditions || []).map(line => `<li>${h(words(line))}</li>`).join("");
  return `<section class="feedback" data-feedback-ready="${h(p.id)}" aria-label="本站解释与依据">
    <div class="section-line"><h3>怎样解释</h3><button type="button" class="quiet-link" data-action="conceal">收起解释</button></div>
    ${rec.prediction || rec.completed ? `<details class="my-answer"><summary>回看我的${rec.completed ? "判断与重建" : "判断"}</summary>
      ${rec.prediction ? `<p><b>最初判断</b>${h(rec.prediction)}</p>` : ""}
      ${rec.completed ? `<p><b>最近一次重建</b>${h(rec.lastRecall)}</p>` : ""}</details>` : ""}
    ${(p.explanation || []).map(line => `<p class="argument">${h(words(line))}</p>`).join("")}
    ${comparisonTable(p.comparison)}
    <div class="argument-parts">
      ${conditions ? `<section><h4>成立条件</h4><ul>${conditions}</ul></section>` : ""}
      ${p.alternative ? `<section><h4>竞争解释</h4><p>${h(words(p.alternative))}</p></section>` : ""}
      ${p.update ? `<section class="update-case"><h4>怎样改判</h4><p>${h(words(p.update))}</p></section>` : ""}
    </div>
    <div class="practice-bar"><button class="primary" type="button" data-action="recall">收起依据，凭记忆重建 <span aria-hidden="true">→</span></button></div>
    <section class="evidence-ledger" id="station-evidence" aria-labelledby="evidence-title">
      <div class="section-line"><h3 id="evidence-title">逐项依据 <small>${records.length}</small></h3>
      ${catalog.evidence.length >= 2 ? '<button class="quiet-link" type="button" data-action="compare">对读两项证据 ↗</button>' : ""}</div>
      ${records.map(item => evidenceHtml(item, catalog, { inline: true })).join("")}
    </section>
  </section>`;
}

function stationHtml(p, rec, catalog) {
  const n = catalog.places.findIndex(x => x.id === p.id);
  const next = catalog.places[n + 1], prev = catalog.places[n - 1];
  let panel;
  if (rec.phase === "feedback") {
    panel = feedbackHtml(p, rec, catalog);
  } else if (rec.phase === "recall") {
    panel = `<section class="exercise recall-box">
      <h3>凭记忆重建</h3><label for="recall">${h(p.recall || p.question)}</label>
      <textarea id="recall" data-write="recall" rows="4" placeholder="写出你的推理和仍需确认的地方。">${h(rec.recallDraft)}</textarea>
      <div class="exercise-actions"><button type="button" class="primary" data-action="submit-recall">保存重建并对照 <span aria-hidden="true">→</span></button>
      <button type="button" class="quiet-link" data-action="cancel-recall">回看依据</button></div>
    </section>`;
  } else {
    panel = `<section class="exercise predict-box">
      <h3>先作判断</h3><label for="prediction">${h(p.prediction || p.question)}</label>
      <textarea id="prediction" data-write="prediction" rows="3" placeholder="记下你的判断，稍后可以和原页对照。">${h(rec.prediction)}</textarea>
      <div class="exercise-actions"><button type="button" class="primary" data-action="reveal">展开解释与依据 <span aria-hidden="true">→</span></button>
      <button type="button" class="quiet-link" data-action="jump-evidence">直达证据</button></div>
    </section>`;
  }
  return `<div class="station-head">
    <div class="station-locus"><span class="pin" aria-hidden="true"></span>${h(p.landmark)}<span class="station-count">${String(n + 1).padStart(2, "0")} / ${String(catalog.places.length).padStart(2, "0")}</span></div>
    <h2 id="place-title">${h(p.title)}</h2><p class="place-question">${h(p.question)}</p>
  </div>${panel}<nav class="neighbors" aria-label="沿路径移动">
    ${prev ? `<button type="button" data-action="go" data-place-id="${h(prev.id)}">← 上一站 · ${h(prev.landmark)}</button>` : '<span></span>'}
    ${next ? `<button type="button" data-action="go" data-place-id="${h(next.id)}">下一站 · ${h(next.landmark)} →</button>` : '<button type="button" data-action="walk">重走整条路径 ↗</button>'}
  </nav>`;
}

export { routeHtml, stationHtml, evidenceHtml };
