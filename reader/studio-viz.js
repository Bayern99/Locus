// Shared visual components for curated close reading and argument graphs.
import { STATUS_LABEL } from "./studio-logic.js";

const SVG_NS = "http://www.w3.org/2000/svg";

export function el(tag, cls = "", ...children) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  n.append(...children);
  return n;
}

export function svgEl(tag, attrs = {}) {
  const n = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, String(v));
  return n;
}

export function referenceButton(label, open) {
  const button = el("button", "ref-button", label);
  button.type = "button";
  button.onclick = open;
  return button;
}

function refLine(ref, openRef) {
  return el("div", "mini-ref",
    referenceButton(`PDF ${ref.p} ↗`, () => openRef(ref)),
    " ", ref.why || "", el("em", "", ` “${ref.q}”`)
  );
}

function svgButton(group, label, pressed, select) {
  group.setAttribute("aria-label", label);
  group.setAttribute("aria-pressed", pressed);
  group.addEventListener("click", select);
  group.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      select();
    }
  });
}

const ARC_COLOR = {
  "抵触": "#b94e2c",
  "限定": "#b87c1e",
  "翻转": "#5c3d99",
  "推进": "#0f5e66",
  "对照": "#2c5d73",
};

/**
 * Act I: Whole-Work Chapter Spine + Curved Cross-Chapter Tension Arcs SVG + Two-Passage Confrontation.
 */
export function renderTensionArcs(container, { chapters, tensionArcs, selectedArcId, selectedChapterKey, onSelectArc, onSelectChapter, openRef, openChapter }) {
  if (!chapters?.length) {
    container.replaceChildren(el("p", "muted", "当前作品暂无章节骨架数据。"));
    return;
  }
  const W = Math.max(760, chapters.length * 108);
  const arcTop = 18;
  const spineY = 178;
  const H = 252;
  const padX = 56;
  const step = chapters.length > 1 ? (W - padX * 2) / (chapters.length - 1) : 0;

  const pos = new Map();
  chapters.forEach((c, i) => pos.set(c.key, { x: padX + i * step, y: spineY, idx: i, c }));

  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, class: "spine-svg" });
  // Base spine line
  svg.append(svgEl("line", { x1: padX, y1: spineY, x2: W - padX, y2: spineY, stroke: "rgba(24,36,41,0.18)", "stroke-width": 2 }));

  const activeArc = tensionArcs.find(a => a.id === selectedArcId) || tensionArcs[0] || null;

  // Draw curved tension arcs overhead
  tensionArcs.forEach((arc, i) => {
    const p1 = pos.get(arc.from?.ch);
    const p2 = pos.get(arc.to?.ch);
    if (!p1 || !p2) return;
    const x1 = p1.x, x2 = p2.x;
    const span = Math.abs(x2 - x1);
    const lift = Math.min(spineY - arcTop - 10, 42 + span * 0.24 + (i % 3) * 14);
    const midX = (x1 + x2) / 2;
    const ctrlY = spineY - lift;
    const isSelected = activeArc && arc.id === activeArc.id;
    const color = ARC_COLOR[arc.kind] || "#0f5e66";

    const g = svgEl("g", { class: "arc-group" + (isSelected ? " is-selected" : ""), role: "button", tabindex: "0" });
    g.append(svgEl("path", {
      d: `M ${x1} ${spineY - 8} Q ${midX} ${ctrlY} ${x2} ${spineY - 8}`,
      fill: "none",
      stroke: color,
      "stroke-width": isSelected ? 3.2 : 1.7,
      "stroke-opacity": isSelected ? 1 : 0.42,
      "stroke-dasharray": arc.kind === "抵触" ? "5 3" : "none",
    }));
    // Label pill at apex
    const apexY = 0.25 * (spineY - 8) + 0.5 * ctrlY + 0.25 * (spineY - 8);
    if (isSelected) {
      const lbl = svgEl("text", { x: midX, y: Math.max(14, apexY - 6), "text-anchor": "middle", fill: color, class: "arc-apex-lbl" });
      lbl.textContent = `${arc.kind} · ${arc.label}`;
      g.append(lbl);
    }
    svgButton(g, arc.title, isSelected, () => onSelectArc(arc.id));
    svg.append(g);
  });

  // Draw chapter pillars along spine
  chapters.forEach((c) => {
    const p = pos.get(c.key);
    const isHit = activeArc && (activeArc.from?.ch === c.key || activeArc.to?.ch === c.key);
    const isChSel = selectedChapterKey === c.key;
    const g = svgEl("g", { class: "spine-ch" + (isHit ? " is-hit" : "") + (isChSel ? " is-sel" : ""), role: "button", tabindex: "0" });
    g.append(svgEl("circle", { cx: p.x, cy: spineY, r: isHit || isChSel ? 8.5 : 6 }));
    const code = svgEl("text", { x: p.x, y: spineY + 24, "text-anchor": "middle", class: "ch-code" });
    code.textContent = c.key.toUpperCase();
    const title = svgEl("text", { x: p.x, y: spineY + 42, "text-anchor": "middle", class: "ch-title" });
    title.textContent = (c.title || "").slice(0, 8);
    g.append(code, title);
    svgButton(g, c.title, isChSel, () => onSelectChapter(c.key));
    svg.append(g);
  });

  // Arc selector pills
  const arcPills = el("div", "arc-pills", ...tensionArcs.map(arc => {
    const b = el("button", "arc-pill" + (activeArc && arc.id === activeArc.id ? " is-active" : ""),
      el("span", "arc-dot", ""),
      el("strong", "", arc.kind),
      " ",
      arc.label
    );
    b.type = "button";
    b.querySelector(".arc-dot").style.background = ARC_COLOR[arc.kind] || "#0f5e66";
    b.onclick = () => onSelectArc(arc.id);
    return b;
  }));

  // Confrontation card for selected arc
  let detailEl = "";
  if (activeArc) {
    detailEl = el("div", "confront-box",
      el("div", "confront-head",
        el("span", "pill", `${activeArc.kind} · ${activeArc.from.ch.toUpperCase()} ↔ ${activeArc.to.ch.toUpperCase()}`),
        el("h4", "", activeArc.title)
      ),
      el("div", "grid-2",
        el("div", "ref-box",
          referenceButton(`前处 · PDF ${activeArc.from.p} ↗`, () => openRef(activeArc.from)),
          activeArc.from.q ? el("blockquote", "mini-quote", `“${activeArc.from.q}”`) : "",
          el("p", "", activeArc.from.why || "")
        ),
        el("div", "ref-box",
          referenceButton(`后处 · PDF ${activeArc.to.p} ↗`, () => openRef(activeArc.to)),
          activeArc.to.q ? el("blockquote", "mini-quote", `“${activeArc.to.q}”`) : "",
          el("p", "", activeArc.to.why || "")
        )
      ),
      activeArc.result ? el("p", "confront-result", el("strong", "", "合读改变了什么："), activeArc.result) : "",
      activeArc.ask ? el("p", "confront-ask", el("strong", "", "仍未解决的追问："), activeArc.ask) : ""
    );
  }

  // Selected chapter card
  const selCh = chapters.find(c => c.key === selectedChapterKey);
  const chBox = selCh ? el("div", "ch-role-strip",
    el("strong", "", `${selCh.key.toUpperCase()} · ${selCh.title}：`),
    selCh.role || "—",
    selCh.doc ? referenceButton("展开本章精读 ↗", () => openChapter(selCh.doc)) : ""
  ) : "";

  container.replaceChildren(
    el("div", "dag-scroller", svg),
    arcPills,
    chBox,
    detailEl
  );
}

/**
 * Act II (Form A): Dual-Track Material Practice vs. Later Narration (e.g. Li Min: 鼎 / 玉 / 地景).
 */
export function renderDualTrackLens(container, { lens, threadIndex, nodeId, onSelectThread, onSelectNode, openRef, renderPlate }) {
  const threads = lens.threads || [];
  if (!threads.length) return;
  const thread = threads[Math.min(threadIndex, threads.length - 1)];
  const nodes = thread.nodes || [];
  const activeNode = nodes.find(n => n.id === nodeId) || nodes[0];

  const tabs = el("div", "subtabs", ...threads.map((t, i) => {
    const b = el("button", "subtab" + (i === threadIndex ? " is-active" : ""), t.label);
    b.type = "button";
    b.onclick = () => onSelectThread(i);
    return b;
  }));

  const lanesWrap = el("div", "dual-lanes");
  (thread.lanes || ["物质实践", "讲述与赋义"]).forEach((laneTitle, laneIdx) => {
    const laneNodes = nodes.filter(n => n.lane === laneIdx);
    const laneRow = el("div", "lane-row",
      el("div", "lane-label", el("span", "pill " + (laneIdx === 0 ? "pill-source" : "pill-rule"), laneTitle)),
      el("div", "lane-cards", ...laneNodes.map(n => {
        const b = el("button", "lane-card" + (activeNode && n.id === activeNode.id ? " is-active" : ""),
          el("span", "lane-when", n.when || ""),
          el("strong", "", n.name || n.id),
          el("span", "lane-cue", n.cue || "")
        );
        b.type = "button";
        b.onclick = () => onSelectNode(n.id);
        return b;
      }))
    );
    lanesWrap.append(laneRow);
  });

  const inspector = activeNode ? el("div", "confront-box",
    el("div", "confront-head",
      el("span", "pill pill-teal", `${thread.lanes?.[activeNode.lane] || ""} · ${activeNode.when || ""}`),
      el("h4", "", `${activeNode.name} — ${activeNode.cue || ""}`)
    ),
    el("div", "grid-3",
      el("div", "ref-box", el("span", "ref-loc", "1 · 实际看到什么（观察）"), activeNode.seen || "—"),
      el("div", "ref-box", el("span", "ref-loc", "2 · 作者怎样解释"), activeNode.read || "—"),
      el("div", "ref-box limit-box", el("span", "ref-loc", "3 · 证据限度（不能多推）"), activeNode.limit || "—")
    ),
    activeNode.refs?.length ? el("div", "ref-inline-list", ...activeNode.refs.map(r => refLine(r, openRef))) : ""
  ) : "";

  const pair = thread.pair ? el("div", "pair-strip",
    el("div", "", el("strong", "", "合读此线："), thread.pair.join),
    el("div", "muted", el("strong", "", "若缺一项："), thread.pair.without),
    el("div", "muted", el("strong", "", "竞争解释与待检验："), `${thread.pair.rival} → ${thread.pair.test}`)
  ) : "";

  container.replaceChildren(
    tabs,
    el("h4", "lens-q", thread.title),
    el("p", "muted", thread.guide || ""),
    lanesWrap,
    thread.fig ? renderPlate(thread.fig) : "",
    inspector,
    pair
  );
}

/**
 * Act II (Form B): Same Cases, Different Questions Reclassification Matrix (e.g. Stromberg Music).
 */
export function renderReclassificationLens(container, { lens, threadIndex, nodeId, onSelectThread, onSelectNode, openRef, renderPlate }) {
  const threads = lens.threads || [];
  const cases = new Map((lens.cases || []).map(c => [c.id, c]));
  if (!threads.length) return;
  const thread = threads[Math.min(threadIndex, threads.length - 1)];
  const nodes = thread.nodes || [];
  const activeNode = nodes.find(n => n.id === nodeId) || nodes[0];

  const tabs = el("div", "subtabs", ...threads.map((t, i) => {
    const b = el("button", "subtab" + (i === threadIndex ? " is-active" : ""), `视角 ${i + 1}：${t.label}`);
    b.type = "button";
    b.onclick = () => onSelectThread(i);
    return b;
  }));

  const cols = el("div", "grid-3");
  (thread.lanes || []).forEach((laneTitle, laneIdx) => {
    const laneNodes = nodes.filter(n => n.lane === laneIdx);
    const col = el("div", "reclass-col",
      el("div", "reclass-head", el("span", "pill pill-teal", laneTitle), el("span", "muted", `${laneNodes.length} 例`)),
      ...laneNodes.map(n => {
        const c = cases.get(n.id) || {};
        const b = el("button", "reclass-card" + (activeNode && n.id === activeNode.id ? " is-active" : ""),
          el("strong", "", c.name || n.id),
          el("span", "lane-when", c.context || ""),
          el("span", "lane-cue", n.cue || "")
        );
        b.type = "button";
        b.onclick = () => onSelectNode(n.id);
        return b;
      })
    );
    cols.append(col);
  });

  const activeCase = cases.get(activeNode?.id) || {};
  const inspector = activeNode ? el("div", "confront-box",
    el("div", "confront-head",
      el("span", "pill pill-teal", `${thread.lanes?.[activeNode.lane] || ""} · ${activeCase.context || ""}`),
      el("h4", "", `${activeCase.name || activeNode.id} — ${activeNode.cue || ""}`)
    ),
    el("div", "grid-3",
      el("div", "ref-box", el("span", "ref-loc", "材料所见"), activeNode.seen || "—"),
      el("div", "ref-box", el("span", "ref-loc", "作者推论"), activeNode.read || "—"),
      el("div", "ref-box limit-box", el("span", "ref-loc", "限度与反例"), activeNode.limit || "—")
    ),
    activeNode.refs?.length ? el("div", "ref-inline-list", ...activeNode.refs.map(r => refLine(r, openRef))) : ""
  ) : "";

  container.replaceChildren(
    tabs,
    el("h4", "lens-q", thread.title),
    cols,
    activeCase.fig ? el("div", "reference-with-plate", renderPlate(activeCase.fig), inspector) : inspector
  );
}

/**
 * Act III (Part B): "只看……" Narrow-Evidence Thought Experiment + Bridge + Transfer Inquiry.
 */
export function renderNarrowProbe(container, { probes, probeIndex, narrowed, onSelectProbe, onToggleNarrow, openRef, renderPlate }) {
  if (!probes?.length) return;
  const item = probes[Math.min(probeIndex, probes.length - 1)];
  const keepSet = new Set(item.probe?.keep || []);

  const tabs = probes.length > 1 ? el("div", "subtabs", ...probes.map((p, i) => {
    const b = el("button", "subtab" + (i === probeIndex ? " is-active" : ""), p.title);
    b.type = "button";
    b.onclick = () => onSelectProbe(i);
    return b;
  })) : "";

  const toggleBtn = el("button", narrowed ? "btn-primary" : "btn-ghost",
    narrowed ? "已缩小视野 · 点击放回全部材料" : `思想实验：${item.probe?.label || "只看局部材料"}`
  );
  toggleBtn.type = "button";
  toggleBtn.onclick = onToggleNarrow;

  const colsGrid = el("div", "probe-cols");
  colsGrid.style.gridTemplateColumns = `repeat(${Math.max(1, (item.columns || []).length)}, minmax(0, 1fr))`;
  for (const col of item.columns || []) {
    const colBox = el("div", "probe-col",
      el("div", "field-head", col.label),
      ...(col.nodes || []).map(n => {
        const dimmed = narrowed && !keepSet.has(n.id);
        return el("div", "probe-node" + (dimmed ? " is-dimmed" : ""),
          el("div", "probe-node-top", el("strong", "", n.label), el("span", "pill", n.kind || "")),
          el("p", "", n.detail || ""),
          el("div", "", ...[...new Set((n.refs || []).map(id => item.refs?.[id]?.p).filter(Boolean))].map(page =>
            referenceButton(`PDF ${page} ↗`, () => openRef((n.refs || []).map(id => item.refs[id]).find(ref => ref?.p === page)))
          ))
        );
      })
    );
    colsGrid.append(colBox);
  }

  const probeExplain = el("div", "confront-box " + (narrowed ? "is-narrow-active" : ""),
    el("strong", "", narrowed ? `缩小到「${item.probe?.label}」后看到的局限：` : "放回全部材料后的完整认识："),
    el("p", "", narrowed ? (item.probe?.narrow || "") : (item.probe?.full || ""))
  );

  const bridge = item.bridge && (item.bridge.before || item.bridge.after) ? el("div", "grid-2",
    el("div", "ref-box", el("span", "ref-loc", "局部怎样改写全篇 · 重读前"), item.bridge.before || "—"),
    el("div", "ref-box", el("span", "ref-loc", "用本节材料重读后（及边界）"), item.bridge.after || "—",
      item.bridge.boundary ? el("div", "d-meta", `仍不能下的结论：${item.bridge.boundary}`) : "")
  ) : "";

  let inquiryBox = "";
  if (item.inquiry?.case) {
    const det = el("details", "transfer-details",
      el("summary", "", `迁移微测：${item.inquiry.case} —— ${item.inquiry.question}`),
      el("p", "", el("strong", "", "示范推演："), item.inquiry.suggestion || ""),
      el("p", "d-meta", el("strong", "", "改判条件："), item.inquiry.overturn || "")
    );
    inquiryBox = det;
  }

  container.replaceChildren(
    tabs,
    el("div", "panel-head",
      el("div", "", el("h4", "", item.title), el("p", "muted", item.lead || "")),
      toggleBtn
    ),
    item.figures?.find(f => f.p === item.figure) ? renderPlate(item.figures.find(f => f.p === item.figure)) : "",
    colsGrid,
    probeExplain,
    bridge,
    inquiryBox
  );
}

/**
 * Interactive Layered Argdown DAG with shared-premise lanes and live 3-state propagation.
 */
export function renderArgumentTree(container, { m, graph, values, focus, off, onPick }) {
  const width = Math.max(660, container.clientWidth || 740);
  const nodes = new Map();
  function rank(id, level) {
    if (nodes.has(id) && nodes.get(id).level >= level) return;
    nodes.set(id, { id, level, left: [], right: [] });
    for (const p of m.parents(id)) rank(p, level + 1);
  }
  rank(graph.root, 0);
  const depth = Math.max(1, ...[...nodes.values()].map(n => n.level));
  const layers = Array.from({ length: depth + 1 }, () => []);
  for (const n of nodes.values()) if (!m.parents(n.id).length) n.level = depth;

  const paths = [];
  function fill(node) {
    if (layers[node.level].includes(node)) return;
    layers[node.level].push(node);
    for (const id of m.parents(node.id)) {
      const from = nodes.get(id);
      if (!from) continue;
      const path = [node];
      for (let lvl = node.level + 1; lvl < from.level; lvl++) {
        const lane = { level: lvl, left: [], right: [] };
        layers[lvl].push(lane);
        path.push(lane);
      }
      path.push(from);
      path.reverse();
      for (let i = 1; i < path.length; i++) {
        path[i].left.push(path[i - 1]);
        path[i - 1].right.push(path[i]);
      }
      paths.push(path);
      fill(from);
    }
  }
  fill(nodes.get(graph.root));

  const rows = Math.max(1, ...layers.map(g => g.length));
  const mean = arr => arr.reduce((v, n) => v + n.y, 0) / arr.length;
  function settle(layer, side, reorder) {
    for (const n of layer) if (n[side].length) n.y = mean(n[side]);
    if (reorder) layer.sort((a, b) => a.y - b.y);
    let low = 0;
    for (const n of layer) { n.y = Math.max(low, n.y); low = n.y + 1; }
    let high = rows - 1;
    for (const n of [...layer].reverse()) { n.y = Math.min(high, n.y); high = n.y - 1; }
  }
  for (const layer of layers) layer.forEach((n, i) => { n.y = (i + 0.5) * rows / layer.length - 0.5; });
  for (let j = 0; j < 5; j++) {
    for (const layer of layers.slice(1)) settle(layer, "right", true);
    for (const layer of layers.slice(0, -1).reverse()) settle(layer, "left", j < 4);
  }

  const cols = 1 + depth / 2;
  const unit = width / cols;
  const pitch = 56;
  const height = Math.max(240, rows * pitch + 24);

  const board = el("div", "dag-board");
  board.style.height = height + "px";
  board.style.minWidth = Math.max(640, width) + "px";

  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, "aria-hidden": "true" });
  board.append(svg);

  const anc = m.ancestors(focus);
  const related = id => anc.has(id) || m.ancestors(id).has(focus);

  for (const n of layers.flat()) {
    const { id, level } = n;
    const isRule = level % 2 === 1;
    n.x = unit * (cols - 0.5 - level / 2);
    n.yPos = (n.y + 0.5) * pitch + 12;
    n.w = isRule ? 0 : Math.min(unit - 44, 196);
    if (!id) continue;

    const item = m.nodes.get(id);
    const val = values.get(id) ?? 2;
    const joint = isRule && m.parents(id).length > 1;
    const cls = ["dag-node", isRule ? "is-rule" : level === depth ? "is-source" : level === 0 ? "is-root" : "is-claim"];
    if (related(id)) cls.push("is-related");
    if (focus === id) cls.push("is-focus");
    if (off.has(id)) cls.push("is-off");
    if (item?.kind === "作者解释") cls.push("is-author");

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = cls.join(" ");
    btn.dataset.value = String(val);
    btn.style.left = n.x + "px";
    btn.style.top = n.yPos + "px";
    if (!isRule) btn.style.width = n.w + "px";
    btn.textContent = isRule ? (val === 0 ? "×" : val === 1 ? "?" : joint ? "＋" : "›") : item.label;
    btn.title = `${item.label} · ${STATUS_LABEL[val]}${isRule ? (joint ? "（联合前提）" : "（单项推法）") : ""}`;
    btn.onclick = () => onPick(id);
    board.append(btn);
  }

  for (const path of paths) {
    const p = path[0], q = path.at(-1);
    let d = `M ${p.x + p.w / 2} ${p.yPos}`;
    for (let i = 1; i < path.length; i++) {
      const a = path[i - 1], b = path[i];
      const sx = a.x + a.w / 2, ex = b.x - b.w / 2;
      const mid = (sx + ex) * 0.5;
      d += ` C ${mid} ${a.yPos} ${mid} ${b.yPos} ${ex} ${b.yPos}`;
      if (!b.id) d += ` H ${b.x + b.w / 2}`;
    }
    const edge = svgEl("path", { d, "data-value": values.get(p.id) ?? 2 });
    if (related(p.id) && related(q.id)) edge.classList.add("is-related");
    svg.append(edge);
  }

  container.replaceChildren(
    el("div", "dag-legend",
      el("span", "", "左：材料与作者解释"),
      el("span", "", "圆点：＋ 联合前提 / › 单项推法"),
      el("span", "", "右：全篇判断 →")
    ),
    el("div", "dag-scroller", board)
  );
}

/**
 * Bret Victor Sensitivity & Fragility Heatmap over ALL single-node interventions.
 */
export function renderSensitivityHeatmap(container, { sensitivity, off, onToggleIntervention, onReset }) {
  if (!sensitivity || !sensitivity.interventions?.length) {
    container.replaceChildren(el("p", "muted", "当前论证图暂无可扫掠的节点。"));
    return;
  }
  const { claimIds, claimLabels, interventions, root } = sensitivity;
  const header = el("div", "panel-head",
    el("div", "",
      el("h4", "", "全局敏感度矩阵（抽象阶梯扫掠）"),
      el("p", "muted", "一次性扫掠拿掉每项材料或暂停每条推法的后果。点击任意一行即刻在推论图上施加该干预。")
    ),
    off.size ? (() => {
      const b = el("button", "btn-ghost", "还原全部条件");
      b.type = "button";
      b.onclick = onReset;
      return b;
    })() : ""
  );

  const table = el("table", "sens-table");
  const thead = table.createTHead().insertRow();
  thead.append(el("th", "", "单项干预（拿掉 / 暂停）"), el("th", "", "波及"));
  for (const cid of claimIds) {
    thead.append(el("th", cid === root ? "is-root-col" : "", claimLabels[cid] || cid));
  }

  const tbody = table.createTBody();
  for (const row of interventions) {
    const tr = tbody.insertRow();
    if (row.collapsesRoot) tr.classList.add("is-critical");
    if (off.has(row.id)) tr.classList.add("is-active-off");
    tr.onclick = () => onToggleIntervention(row.id);

    const badge = el("span", "pill " + (row.type === "rule" ? "pill-rule" : "pill-source"), row.type === "rule" ? "推法" : row.kind);
    const nameTd = el("td", "sens-name", badge, el("span", "", row.label));
    if (row.collapsesRoot) nameTd.append(el("span", "pill pill-crit", "承重支柱"));
    tr.append(nameTd);
    tr.append(el("td", "sens-impact", row.impactCount ? `${row.impactCount} 项` : "0"));

    for (const cid of claimIds) {
      const v = row.states[cid] ?? 2;
      const td = el("td", `sens-cell v-${v}`, v === 0 ? "断" : v === 1 ? "疑" : "稳");
      td.title = `拿掉「${row.label}」后，「${claimLabels[cid]}」→ ${STATUS_LABEL[v]}`;
      tr.append(td);
    }
  }
  container.replaceChildren(header, el("div", "table-scroll", table));
}
