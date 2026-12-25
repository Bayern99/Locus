// Interactive renderers for all 8 declarative Locus v2 exhibits + custom_sandbox host.
import { applyEpistemicLayer, claimedLayer, EPISTEMIC_LAYERS, normalizeLayer } from "./epistemic.js";
import { mountSandboxExhibit } from "./exhibit-host.js";
import { renderScene } from "./scene.js";

const KIND_TITLES = {
  aligned_timelines: "平行脉络对照",
  negative_space_plate: "留白与缺席显影",
  assemblage_swap: "同物异境置换",
  counterfactual_stage: "反事实情境舞台",
  plate_dissection: "原版图解剖",
  stratigraphy_layers: "地层与文本层析",
  spatial_constellation: "关系星丛重排",
  concept_drift: "概念漂移轨迹",
  quote_pair: "两处原文并读",
  plate_focus: "原图与局部对读",
  custom_sandbox: "定制互动图台",
};

const BACKSTAGE_JARGON_RE =
  /(?:固定底图|第三状态|第二状态|第一状态|侧栏并置|图台结构|图台约束|不另套|非史料|仅供阅读示意|\b[RF]\d{1,3}\b|\b[nsmfc][a-f0-9]{12}\b)/;

function isBackstageText(str) {
  const s = String(str || "").trim();
  if (!s) return false;
  return s.length > 72 || BACKSTAGE_JARGON_RE.test(s);
}

function appendHighlightedWord(target, text, focusWord) {
  const raw = String(text || "");
  const kw = String(focusWord || "").trim();
  if (!kw) {
    target.append(raw);
    return;
  }
  const esc = kw.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp(esc, "gi");
  let last = 0;
  let m;
  while ((m = re.exec(raw)) !== null) {
    if (m.index > last) target.append(raw.slice(last, m.index));
    target.append(el("mark", "ex-qp-focus", m[0]));
    last = m.index + m[0].length;
    if (m[0].length === 0) break;
  }
  if (last < raw.length) target.append(raw.slice(last));
}

const DRIFT_OPS = {
  anchor: "锚定",
  split: "拆分",
  narrow: "收窄",
  reframe: "重框",
  collide: "碰撞",
  boundary: "划界",
  return_reread: "回读",
};

const SVG = "http://www.w3.org/2000/svg";

function el(tag, cls = "", ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.append(...children.filter((c) => c != null && c !== false));
  return node;
}

function btn(label, fn, cls = "") {
  const b = el("button", cls, label);
  b.type = "button";
  b.addEventListener("click", fn);
  return b;
}

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

function makeThumb(figToken, resolver, onFigure) {
  const res = resolver?.resolveFigure?.(figToken);
  if (!res?.figure?.url) return null;
  const fig = res.figure;
  const wrap = el("span", "ex-thumb-crop");
  const img = el("img");
  img.loading = "lazy";
  img.decoding = "async";
  img.alt = fig.text || fig.locator || "原书图版";
  const validBox =
    Array.isArray(fig.box) &&
    fig.box.length === 4 &&
    fig.box.every(Number.isFinite) &&
    fig.box[2] > 0 &&
    fig.box[3] > 0;
  img.addEventListener("load", () => {
    if (validBox && img.naturalWidth && img.naturalHeight) {
      const [x, y, w, h] = fig.box;
      wrap.classList.add("is-cropped");
      wrap.style.aspectRatio = `${(img.naturalWidth * w) / (img.naturalHeight * h)}`;
      Object.assign(img.style, {
        width: `${100 / w}%`,
        height: `${100 / h}%`,
        left: `${(-100 * x) / w}%`,
        top: `${(-100 * y) / h}%`,
      });
    }
  });
  img.addEventListener("error", () => {
    wrap.hidden = true;
  });
  img.src = fig.url;
  wrap.append(img);
  if (onFigure) {
    const trigger = btn("", () => onFigure(figToken), "ex-btn-inline");
    trigger.style.display = "block";
    trigger.style.textDecoration = "none";
    trigger.setAttribute("aria-label", `查看原图 ${fig.locator || ""}`);
    trigger.append(wrap);
    return trigger;
  }
  return wrap;
}

function inspectBar({ title, detail, extra, ref, figure, epistemicKind, resolver, onInspectRef, onOpenFigure, onAskFromHere }) {
  const box = el("aside", "ex-inspect-bar");
  const layer = claimedLayer(epistemicKind, ref ? [ref] : [], resolver);
  box.dataset.epistemic = layer;
  const layerMeta = EPISTEMIC_LAYERS[layer];
  const actions = el("div", "ex-inspect-actions");
  if (ref && onInspectRef) {
    actions.append(btn("核对出处 ↗", () => onInspectRef(ref, detail || title || ""), "ex-btn-inline"));
  }
  if (figure && onOpenFigure) {
    actions.append(btn("打开原版图 ↗", () => onOpenFigure(figure), "ex-btn-inline"));
  }
  if (onAskFromHere) {
    actions.append(btn("从这里插问", () => onAskFromHere({ ref, figure, excerpt: detail || title || "" }), "ex-btn-inline"));
  }
  box.append(
    el("div", "ex-inspect-head", el("strong", "", title || ""), el("small", "", layerMeta.label)),
    detail ? el("p", "", detail) : null,
    extra ? el("p", "ed-caption", extra) : null,
    actions.childElementCount ? actions : null,
  );
  return box;
}

// 1. aligned_timelines
function renderAlignedTimelines(stage, data, ctx) {
  const tracks = data.tracks || [];
  const alignments = data.alignments || [];
  const eventMap = new Map();
  for (const t of tracks) {
    for (const ev of t.events || []) {
      eventMap.set(`${t.id}:${ev.id}`, { track: t, ev });
      if (!eventMap.has(ev.id)) eventMap.set(ev.id, { track: t, ev });
    }
  }

  let selectedKey = null;
  const firstTrack = tracks[0];
  if (firstTrack?.events?.[0]) selectedKey = `${firstTrack.id}:${firstTrack.events[0].id}`;

  const wrap = el("div", "ex-timelines-stage");
  const inner = el("div", "ex-timelines-inner");
  const svg = svgEl("svg", { class: "ex-timelines-svg", "aria-hidden": "true" });
  const cursor = el("div", "ex-timeline-cursor");
  cursor.hidden = true;
  inner.append(svg, cursor);
  wrap.append(inner);

  const inspectSlot = el("div");
  const nodeButtons = new Map();

  for (const track of tracks) {
    const lane = el("div", "ex-timeline-lane");
    const events = [...(track.events || [])].sort((a, b) => (a.pos ?? 0) - (b.pos ?? 0));
    let prevPos = -999;
    let row = 0;
    const rows = events.map((ev) => {
      const pos = Math.max(5, Math.min(95, Number(ev.pos ?? 50)));
      if (pos - prevPos < 16) row = (row + 1) % 2;
      else row = 0;
      prevPos = pos;
      return { ev, pos, row };
    });
    const hasTwoRows = rows.some((r) => r.row === 1);
    if (hasTwoRows) lane.style.minHeight = "5.8rem";

    for (const { ev, pos, row: r } of rows) {
      const key = `${track.id}:${ev.id}`;
      const b = btn(ev.label, () => selectEvent(key), "ex-timeline-event");
      if (pos <= 12) {
        b.style.left = `${Math.max(1, pos)}%`;
        b.style.transform = "translate(0%, -50%)";
      } else if (pos >= 88) {
        b.style.left = `${Math.min(99, pos)}%`;
        b.style.transform = "translate(-100%, -50%)";
      } else {
        b.style.left = `clamp(4.6rem, ${pos}%, calc(100% - 4.6rem))`;
        b.style.transform = "translate(-50%, -50%)";
      }
      b.style.top = hasTwoRows ? (r === 0 ? "30%" : "74%") : "50%";
      b.dataset.track = track.id;
      b.dataset.event = ev.id;
      applyEpistemicLayer(b, claimedLayer(ev.epistemicKind || "editor", ev.ref ? [ev.ref] : [], ctx.resolver));
      b.addEventListener("mouseenter", () => highlightCursor(pos, key));
      lane.append(b);
      nodeButtons.set(key, { btn: b, pos, track, ev });
    }
    inner.append(el("div", "ex-timeline-track", el("div", "ex-timeline-label", track.label), lane));
  }

  function relatedKeys(key) {
    const hit = nodeButtons.get(key);
    if (!hit) return new Set();
    const set = new Set([key]);
    for (const a of alignments) {
      const fk = `${a.fromTrack}:${a.fromEvent}`;
      const tk = `${a.toTrack}:${a.toEvent}`;
      if (fk === key || a.fromEvent === hit.ev.id) set.add(tk);
      if (tk === key || a.toEvent === hit.ev.id) set.add(fk);
    }
    return set;
  }

  function drawAlignments() {
    if (!inner.isConnected) return;
    const origin = inner.getBoundingClientRect();
    const paths = [];
    const rels = relatedKeys(selectedKey);
    for (const a of alignments) {
      const from = nodeButtons.get(`${a.fromTrack}:${a.fromEvent}`) || [...nodeButtons.values()].find((x) => x.ev.id === a.fromEvent);
      const to = nodeButtons.get(`${a.toTrack}:${a.toEvent}`) || [...nodeButtons.values()].find((x) => x.ev.id === a.toEvent);
      if (!from || !to) continue;
      const r1 = from.btn.getBoundingClientRect();
      const r2 = to.btn.getBoundingClientRect();
      const x1 = r1.left + r1.width / 2 - origin.left;
      const y1 = r1.top + r1.height / 2 - origin.top;
      const x2 = r2.left + r2.width / 2 - origin.left;
      const y2 = r2.top + r2.height / 2 - origin.top;
      const midY = (y1 + y2) / 2;
      const active = rels.has(`${from.track.id}:${from.ev.id}`) && rels.has(`${to.track.id}:${to.ev.id}`);
      paths.push(
        svgEl("path", {
          d: `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`,
          class: active ? "ex-timeline-edge is-active" : "ex-timeline-edge",
        }),
      );
    }
    svg.replaceChildren(...paths);
  }

  function highlightCursor(pos, hoverKey) {
    const activeItem = nodeButtons.get(hoverKey || selectedKey);
    if (activeItem?.btn && inner.isConnected) {
      const innerRect = inner.getBoundingClientRect();
      const btnRect = activeItem.btn.getBoundingClientRect();
      if (btnRect.width > 0) {
        cursor.style.left = `${btnRect.left + btnRect.width / 2 - innerRect.left}px`;
        cursor.hidden = false;
      }
    } else {
      const firstLane = inner.querySelector(".ex-timeline-lane");
      if (firstLane && inner.isConnected) {
        const innerRect = inner.getBoundingClientRect();
        const laneRect = firstLane.getBoundingClientRect();
        const px = laneRect.left - innerRect.left + (laneRect.width * pos) / 100;
        cursor.style.left = `${px}px`;
        cursor.hidden = false;
      }
    }
    const rels = relatedKeys(hoverKey || selectedKey);
    for (const [k, item] of nodeButtons) {
      item.btn.classList.toggle("is-aligned", rels.has(k) && k !== selectedKey);
    }
  }

  function selectEvent(key) {
    selectedKey = key;
    const item = nodeButtons.get(key);
    if (!item) return;
    const rels = relatedKeys(key);
    for (const [k, row] of nodeButtons) {
      row.btn.setAttribute("aria-pressed", String(k === key));
      row.btn.classList.toggle("is-aligned", rels.has(k) && k !== key);
    }
    const matchingAligns = alignments.filter(
      (a) =>
        `${a.fromTrack}:${a.fromEvent}` === key ||
        `${a.toTrack}:${a.toEvent}` === key ||
        a.fromEvent === item.ev.id ||
        a.toEvent === item.ev.id,
    );
    const alignSummary = matchingAligns
      .map((a) => `${a.relation || "对照"}：${a.note || ""}`)
      .filter(Boolean)
      .join(" ｜ ");
    inspectSlot.replaceChildren(
      inspectBar({
        title: `${item.track.label} · ${item.ev.label}`,
        detail: item.ev.detail,
        extra: alignSummary,
        ref: item.ev.ref,
        figure: item.ev.figure,
        epistemicKind: item.ev.epistemicKind,
        ...ctx,
      }),
    );
    highlightCursor(item.pos, key);
    drawAlignments();
  }

  stage.append(wrap, inspectSlot);
  if (selectedKey) requestAnimationFrame(() => selectEvent(selectedKey));
  if (typeof ResizeObserver === "function") {
    const obs = new ResizeObserver(() => {
      if (!inner.isConnected) obs.disconnect();
      else drawAlignments();
    });
    obs.observe(inner);
  }
}

// 2. negative_space_plate
function renderNegativeSpacePlate(stage, data, ctx) {
  const lines = data.lines || [];
  const states = data.states || [];
  let activeStateIdx = 0;
  let activeGap = null;

  const tabs = el("div", "ex-state-tabs");
  const caption = el("p", "ex-state-caption");
  caption.setAttribute("aria-live", "polite");
  const plate = el("div", "ex-neg-plate");
  const inspectSlot = el("div");

  function renderPlate() {
    const st = states[activeStateIdx] || { revealedGapIds: [], caption: "" };
    const revealed = new Set(st.revealedGapIds || []);
    caption.textContent = st.caption || "";
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === activeStateIdx)));

    plate.replaceChildren();
    const escRe = (s) => String(s).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    for (const line of lines) {
      const p = el("p", "ex-neg-line");
      const gaps = line.gaps || [];
      const textStr = String(line.text || "");
      const usedGaps = new Set();
      const parts = [];

      const tokenToGap = new Map();
      for (const gap of gaps) {
        if (gap.id) {
          for (const tok of [`{{${gap.id}}}`, `【${gap.id}】`, `[${gap.id}]`]) {
            if (!tokenToGap.has(tok)) tokenToGap.set(tok, gap);
          }
        }
        if (gap.placeholder && !tokenToGap.has(gap.placeholder)) {
          tokenToGap.set(gap.placeholder, gap);
        }
      }

      if (tokenToGap.size) {
        const sortedTokens = [...tokenToGap.keys()].sort((a, b) => b.length - a.length);
        const combinedRe = new RegExp(sortedTokens.map(escRe).join("|"), "g");
        let lastIndex = 0;
        let match;
        while ((match = combinedRe.exec(textStr)) !== null) {
          if (match.index > lastIndex) parts.push(textStr.slice(lastIndex, match.index));
          const gap = tokenToGap.get(match[0]);
          if (gap) {
            parts.push(gap);
            usedGaps.add(gap.id);
          } else {
            parts.push(match[0]);
          }
          lastIndex = match.index + match[0].length;
        }
        if (lastIndex < textStr.length) parts.push(textStr.slice(lastIndex));
      } else if (textStr) {
        parts.push(textStr);
      }

      for (const gap of gaps) {
        if (!usedGaps.has(gap.id)) parts.push(gap);
      }

      for (const chunk of parts) {
        if (typeof chunk === "string") {
          p.append(chunk);
        } else {
          const isRev = revealed.has(chunk.id);
          const label = isRev ? chunk.reveal : chunk.placeholder || "[未明]";
          const b = btn(label, () => {
            activeGap = chunk;
            renderPlate();
          }, isRev ? "ex-neg-gap is-revealed" : "ex-neg-gap");
          b.setAttribute("aria-pressed", String(activeGap?.id === chunk.id));
          // Before reveal the placeholder stands for the cited passage; after reveal, for the reveal's claim.
          applyEpistemicLayer(b, claimedLayer(isRev ? chunk.epistemicKind || "editor" : "source", chunk.ref ? [chunk.ref] : [], ctx.resolver));
          p.append(b);
        }
      }
      plate.append(p);
    }

    if (activeGap) {
      const isRev = revealed.has(activeGap.id);
      inspectSlot.replaceChildren(
        inspectBar({
          title: isRev ? `显影：${activeGap.reveal}` : `留白处：${activeGap.placeholder || "未写明"}`,
          detail: activeGap.note || "",
          ref: activeGap.ref,
          epistemicKind: activeGap.epistemicKind,
          ...ctx,
        }),
      );
    } else {
      inspectSlot.replaceChildren();
    }
  }

  states.forEach((st, idx) => {
    tabs.append(
      btn(st.label, () => {
        activeStateIdx = idx;
        renderPlate();
      }, "ex-state-tab"),
    );
  });

  stage.append(tabs, caption, plate, inspectSlot);
  renderPlate();
}

// 3. assemblage_swap
function renderAssemblageSwap(stage, data, ctx) {
  const anchor = data.anchor || {};
  const contexts = data.contexts || [];
  let activeIdx = 0;

  const tabs = el("div", "ex-state-tabs");
  const caption = el("p", "ex-state-caption");
  caption.setAttribute("aria-live", "polite");
  const grid = el("div", "ex-assemblage-grid");
  const shiftSlot = el("div");

  const anchorCard = el(
    "article",
    "ex-anchor-card",
    el("div", "ex-anchor-tag", "固定锚点（不变材料）"),
    anchor.figure ? makeThumb(anchor.figure, ctx.resolver, ctx.onOpenFigure) : null,
    el("h4", "", anchor.label || ""),
    anchor.detail ? el("p", "", anchor.detail) : null,
    el(
      "div",
      "ex-inspect-actions",
      anchor.ref ? btn("查锚点出处 ↗", () => ctx.onInspectRef?.(anchor.ref, anchor.detail || anchor.label), "ex-btn-inline") : null,
      ctx.onAskFromHere
        ? btn("从锚点插问", () => ctx.onAskFromHere({ ref: anchor.ref, figure: anchor.figure, excerpt: anchor.detail }), "ex-btn-inline")
        : null,
    ),
  );
  applyEpistemicLayer(anchorCard, claimedLayer(anchor.epistemicKind || "source", anchor.ref ? [anchor.ref] : [], ctx.resolver));

  const neighborsBox = el("div", "ex-assemblage-neighbors");
  grid.append(anchorCard, neighborsBox);

  function renderContext() {
    const c = contexts[activeIdx];
    if (!c) return;
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === activeIdx)));
    caption.textContent = c.caption || "";

    neighborsBox.replaceChildren(
      ...(c.neighbors || []).map((n) => {
        const card = el(
          "article",
          "ex-neighbor-card",
          n.figure ? makeThumb(n.figure, ctx.resolver, ctx.onOpenFigure) : null,
          el("span", "ex-neighbor-role", n.role || ""),
          el("strong", "", n.label || ""),
          el(
            "div",
            "ex-inspect-actions",
            n.ref ? btn("出处 ↗", () => ctx.onInspectRef?.(n.ref, n.label), "ex-btn-inline") : null,
            ctx.onAskFromHere ? btn("插问", () => ctx.onAskFromHere({ ref: n.ref, figure: n.figure, excerpt: n.label }), "ex-btn-inline") : null,
          ),
        );
        applyEpistemicLayer(card, claimedLayer(n.epistemicKind || "editor", n.ref ? [n.ref] : [], ctx.resolver));
        return card;
      }),
    );

    shiftSlot.replaceChildren(
      c.claimShift
        ? el("div", "ex-claim-shift", el("strong", "", "语境置换带来的判断变化："), el("p", "", c.claimShift))
        : null,
      c.boundary
        ? el("div", "ex-claim-boundary", el("strong", "", "材料边界："), c.boundary)
        : null,
    );
  }

  contexts.forEach((c, idx) => {
    tabs.append(
      btn(c.label, () => {
        activeIdx = idx;
        renderContext();
      }, "ex-state-tab"),
    );
  });

  stage.append(tabs, caption, grid, shiftSlot);
  renderContext();
}

// 4. counterfactual_stage
function renderCounterfactualStage(stage, data, ctx) {
  const marksDef = data.marks || [];
  const scenarios = data.scenarios || [];
  let activeIdx = 0;

  const tabs = el("div", "ex-state-tabs");
  const caption = el("p", "ex-state-caption");
  caption.setAttribute("aria-live", "polite");
  const field = el("div", "ex-cf-stage");
  const svg = svgEl("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", "aria-hidden": "true" });
  const defs = svgEl("defs");
  const arrowId = `ex-cf-arrow-${Math.random().toString(36).slice(2, 8)}`;
  const marker = svgEl("marker", { id: arrowId, markerWidth: 6, markerHeight: 6, refX: 5, refY: 3, orient: "auto" });
  marker.append(svgEl("path", { d: "M0 0 L6 3 L0 6 Z", fill: "currentColor" }));
  defs.append(marker);
  const pathsGroup = svgEl("g");
  svg.append(defs, pathsGroup);
  field.append(svg);

  const markNodes = new Map();
  for (const m of marksDef) {
    const node = el("span", "ex-cf-mark is-absent", m.label);
    node.dataset.tone = m.tone || "primary";
    field.append(node);
    markNodes.set(m.id, node);
  }

  const testSlot = el("div");

  function renderScenario() {
    const sc = scenarios[activeIdx];
    if (!sc) return;
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === activeIdx)));
    caption.textContent = sc.caption || "";
    const posMap = new Map((sc.marks || []).map((m) => [m.id, m]));
    for (const [id, node] of markNodes) {
      const p = posMap.get(id);
      if (p) {
        const safeX = Math.max(10, Math.min(90, Number(p.x ?? 50)));
        const safeY = Math.max(14, Math.min(86, Number(p.y ?? 50)));
        node.style.left = `clamp(3.6rem, ${safeX}%, calc(100% - 3.6rem))`;
        node.style.top = `${safeY}%`;
        node.classList.remove("is-absent");
      } else {
        node.classList.add("is-absent");
      }
    }
    const lines = [];
    for (const lk of sc.links || []) {
      const a = posMap.get(lk.from);
      const b = posMap.get(lk.to);
      if (!a || !b) continue;
      const line = svgEl("line", {
        x1: a.x,
        y1: a.y,
        x2: b.x,
        y2: b.y,
        stroke: lk.kind === "tension" || lk.kind === "contrast" ? "var(--ex-counter)" : "var(--ex-accent)",
        "stroke-width": 1.6,
        "vector-effect": "non-scaling-stroke",
        "marker-end": `url(#${arrowId})`,
      });
      if (lk.kind === "hypothetical" || lk.kind === "silent" || lk.kind === "contrast") {
        line.setAttribute("stroke-dasharray", "5 4");
      }
      pathsGroup.append(line);
      lines.push(line);
    }
    pathsGroup.replaceChildren(...lines);

    testSlot.replaceChildren(
      sc.testNeeded
        ? el(
            "div",
            "ex-cf-test",
            el("strong", "", "检验 / 区分该假想情境所需的观察："),
            el("p", "", sc.testNeeded),
          )
        : null,
    );
  }

  scenarios.forEach((sc, idx) => {
    tabs.append(
      btn(sc.label, () => {
        activeIdx = idx;
        renderScenario();
      }, "ex-state-tab"),
    );
  });

  applyEpistemicLayer(field, "hypothesis", "假想推演舞台");
  stage.append(tabs, caption, field, testSlot);
  renderScenario();
}

// 5. plate_dissection
function renderPlateDissection(stage, data, ctx) {
  const hotspots = data.hotspots || [];
  let activeSpot = hotspots[0] || null;
  const figRes = data.figure ? ctx.resolver?.resolveFigure?.(data.figure) : null;
  const fig = figRes?.figure;

  const grid = el("div", "ex-dissect-grid");
  const canvas = el("div", "ex-dissect-canvas");
  const crop = el("div", "ex-dissect-crop");
  canvas.append(crop);

  if (fig?.url) {
    const img = el("img");
    img.src = fig.url;
    img.alt = data.caption || fig.text || "原书图版解剖";
    const validBox =
      Array.isArray(fig.box) &&
      fig.box.length === 4 &&
      fig.box.every(Number.isFinite) &&
      fig.box[2] > 0 &&
      fig.box[3] > 0;
    img.addEventListener("load", () => {
      if (validBox && img.naturalWidth && img.naturalHeight) {
        const [bx, by, bw, bh] = fig.box;
        crop.classList.add("is-cropped");
        crop.style.aspectRatio = `${(img.naturalWidth * bw) / (img.naturalHeight * bh)}`;
        Object.assign(img.style, {
          width: `${100 / bw}%`,
          height: `${100 / bh}%`,
          left: `${(-100 * bx) / bw}%`,
          top: `${(-100 * by) / bh}%`,
        });
      }
    });
    crop.append(img);
  } else {
    crop.style.aspectRatio = "4 / 3";
    crop.append(el("p", "ed-caption", data.caption || "图版示意区（本地未附原图页时按归一化坐标标示细节）"));
    crop.style.padding = "1.5rem";
  }

  const spotButtons = [];
  const listSlot = el("div", "ex-hotspot-list");
  const inspectSlot = el("div");

  function selectSpot(spot) {
    activeSpot = spot;
    spotButtons.forEach(({ id, boxBtn, listBtn }) => {
      const on = id === spot?.id;
      boxBtn.setAttribute("aria-pressed", String(on));
      listBtn.setAttribute("aria-pressed", String(on));
    });
    if (spot) {
      inspectSlot.replaceChildren(
        inspectBar({
          title: spot.label,
          detail: spot.observation,
          extra: spot.tension ? `张力与疑点：${spot.tension}` : "",
          ref: spot.ref,
          figure: data.figure,
          epistemicKind: spot.epistemicKind,
          ...ctx,
        }),
      );
    }
  }

  hotspots.forEach((h, idx) => {
    const boxBtn = btn("", () => selectSpot(h), "ex-hotspot");
    boxBtn.style.left = `${(h.x || 0) * 100}%`;
    boxBtn.style.top = `${(h.y || 0) * 100}%`;
    boxBtn.style.width = `${Math.max(4, (h.w || 0.1) * 100)}%`;
    boxBtn.style.height = `${Math.max(4, (h.h || 0.1) * 100)}%`;
    boxBtn.setAttribute("aria-label", `${idx + 1}. ${h.label}`);
    boxBtn.append(el("span", "ex-hotspot-pin", String(idx + 1)));
    crop.append(boxBtn);

    const listBtn = btn(`${idx + 1}. ${h.label}`, () => selectSpot(h), "ex-hotspot-btn");
    listSlot.append(listBtn);
    spotButtons.push({ id: h.id, boxBtn, listBtn });
  });

  const side = el("div", "", data.caption ? el("p", "ed-caption", data.caption) : null, listSlot, inspectSlot);
  grid.append(canvas, side);
  stage.append(grid);
  if (activeSpot) selectSpot(activeSpot);
}

// 6. stratigraphy_layers
function renderStratigraphyLayers(stage, data, ctx) {
  const layers = data.layers || [];
  let expandAll = false;
  const opened = new Set(layers[0] ? [layers[0].id] : []);

  const toolbar = el("div", "ed-actions");
  toolbar.style.marginBottom = "0.75rem";
  const toggleAllBtn = btn("全部展开各层", () => {
    expandAll = !expandAll;
    toggleAllBtn.textContent = expandAll ? "只看当前展开层" : "全部展开各层";
    renderLayers();
  }, "ex-btn-inline");
  toolbar.append(toggleAllBtn);

  const stack = el("div", "ex-strata-stack");

  function renderLayers() {
    stack.replaceChildren();
    for (const layer of layers) {
      const isOpen = expandAll || opened.has(layer.id);
      const card = el("article", "ex-stratum");
      applyEpistemicLayer(card, claimedLayer(layer.epistemicKind || "editor", layer.refs || (layer.ref ? [layer.ref] : []), ctx.resolver));

      const depth = el("div", "ex-stratum-depth", layer.depthLabel || "");
      const body = el("div", "ex-stratum-body");
      const toggle = btn(layer.title || "", () => {
        if (opened.has(layer.id)) opened.delete(layer.id);
        else opened.add(layer.id);
        renderLayers();
      }, "ex-stratum-toggle");
      toggle.setAttribute("aria-expanded", String(isOpen));
      toggle.append(el("span", "", isOpen ? "－" : "＋"));
      body.append(toggle);

      if (isOpen) {
        const content = el("div", "ex-stratum-content");
        if (layer.summary) content.append(el("p", "", layer.summary));
        if (layer.items?.length) {
          content.append(
            el(
              "ul",
              "ex-stratum-items",
              ...layer.items.map((item) =>
                el(
                  "li",
                  "ex-stratum-item",
                  el("strong", "", item.label || ""),
                  item.detail ? el("p", "", item.detail) : null,
                  el(
                    "div",
                    "ex-inspect-actions",
                    item.ref ? btn("核对出处 ↗", () => ctx.onInspectRef?.(item.ref, item.detail || item.label), "ex-btn-inline") : null,
                    ctx.onAskFromHere
                      ? btn("从这一层插问", () => ctx.onAskFromHere({ ref: item.ref, excerpt: item.detail || item.label }), "ex-btn-inline")
                      : null,
                  ),
                ),
              ),
            ),
          );
        }
        if (layer.silence) {
          content.append(el("div", "ex-stratum-silence", el("strong", "", "材料沉默处："), layer.silence));
        }
        body.append(content);
      }

      card.append(depth, body);
      stack.append(card);
    }
  }

  stage.append(toolbar, stack);
  renderLayers();
}

// 7. spatial_constellation
function renderSpatialConstellation(stage, data, ctx) {
  // Reuse scene.js when shape matches or provide smooth FLIP constellation renderer
  const items = new Map((data.items || []).map((i) => [i.id, i]));
  const views = data.views || [];
  let viewIdx = 0;
  let selectedId = data.items?.[0]?.id || "";

  const tabs = el("div", "ex-state-tabs");
  const result = el("p", "ex-state-caption");
  result.setAttribute("aria-live", "polite");
  const grid = el("div", "ex-const-groups");
  const inspectSlot = el("div");

  function renderView() {
    const view = views[viewIdx];
    if (!view) return;
    [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === viewIdx)));
    result.textContent = view.result || "";

    const prevRects = new Map();
    for (const node of grid.querySelectorAll("[data-item-id]")) {
      prevRects.set(node.dataset.itemId, node.getBoundingClientRect());
    }

    grid.replaceChildren();
    for (const grp of view.groups || []) {
      const box = el("section", "ex-const-group", el("h4", "", grp.label || ""));
      for (const entry of grp.entries || []) {
        const item = items.get(entry.item);
        if (!item) continue;
        const card = btn("", () => {
          selectedId = item.id;
          renderInspect();
          for (const n of grid.querySelectorAll("[data-item-id]")) {
            n.setAttribute("aria-pressed", String(n.dataset.itemId === selectedId));
          }
        }, "ex-const-card");
        card.dataset.itemId = item.id;
        card.setAttribute("aria-pressed", String(item.id === selectedId));
        if (item.figure) {
          const thumb = makeThumb(item.figure, ctx.resolver, null);
          if (thumb) card.append(thumb);
        }
        card.append(el("strong", "", item.label), entry.reading ? el("small", "", entry.reading) : null);
        box.append(card);
      }
      grid.append(box);
    }

    // FLIP animation
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) {
      for (const node of grid.querySelectorAll("[data-item-id]")) {
        const before = prevRects.get(node.dataset.itemId);
        if (!before || !node.animate) continue;
        const now = node.getBoundingClientRect();
        const dx = before.left - now.left;
        const dy = before.top - now.top;
        if (Math.abs(dx) + Math.abs(dy) > 2) {
          node.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], {
            duration: 300,
            easing: "cubic-bezier(.2,.7,.3,1)",
          });
        }
      }
    }

    renderInspect();
  }

  function renderInspect() {
    const item = items.get(selectedId);
    if (!item) return;
    const view = views[viewIdx];
    const linksText = (view?.links || [])
      .filter((l) => l.from === item.id || l.to === item.id)
      .map((l) => `${items.get(l.from)?.label || l.from} → ${items.get(l.to)?.label || l.to}（${l.label}）`)
      .join(" ｜ ");
    inspectSlot.replaceChildren(
      inspectBar({
        title: item.label,
        detail: item.detail,
        extra: linksText,
        ref: item.ref,
        figure: item.figure,
        epistemicKind: "editor",
        ...ctx,
      }),
    );
  }

  views.forEach((v, i) => {
    tabs.append(
      btn(v.label, () => {
        viewIdx = i;
        renderView();
      }, "ex-state-tab"),
    );
  });

  stage.append(tabs, result, grid, inspectSlot);
  renderView();
}

// 8. concept_drift
function renderConceptDrift(stage, data, ctx) {
  const stops = data.stops || [];
  let activeIdx = 0;

  const track = el("div", "ex-drift-track");
  const detailSlot = el("div");

  function renderStop() {
    const stop = stops[activeIdx];
    if (!stop) return;
    [...track.querySelectorAll(".ex-drift-stop-btn")].forEach((b, i) =>
      b.setAttribute("aria-pressed", String(i === activeIdx)),
    );
    const layer = claimedLayer(stop.epistemicKind, stop.refs || (stop.ref ? [stop.ref] : []), ctx.resolver);
    const box = el("article", "ex-drift-detail");
    applyEpistemicLayer(box, layer);
    box.append(
      el(
        "div",
        "ex-inspect-head",
        el("strong", "", `${stop.workTitle || stop.workId || ""} · ${DRIFT_OPS[stop.operation] || stop.operation || ""}`),
        el("small", "", EPISTEMIC_LAYERS[layer].label),
      ),
      stop.meaning ? el("p", "", stop.meaning) : null,
      stop.excerpt ? el("blockquote", "ed-quote", stop.excerpt) : null,
      stop.tension ? el("p", "ed-caption", `此处张力：${stop.tension}`) : null,
      el(
        "div",
        "ex-inspect-actions",
        stop.ref ? btn("核对出处 ↗", () => ctx.onInspectRef?.(stop.ref, stop.excerpt || stop.meaning), "ex-btn-inline") : null,
        stop.workId
          ? el("a", "ex-btn-inline", "打开该作品 →", (() => {
              // handled below
            })())
          : null,
        ctx.onAskFromHere
          ? btn("从这里插问", () => ctx.onAskFromHere({ ref: stop.ref, excerpt: stop.excerpt || stop.meaning }), "ex-btn-inline")
          : null,
      ),
    );
    const link = box.querySelector("a.ex-btn-inline");
    if (link && stop.workId) link.href = `/studio?${new URLSearchParams({ id: stop.workId })}`;
    detailSlot.replaceChildren(box);
  }

  stops.forEach((stop, i) => {
    if (i > 0) track.append(el("span", "ex-drift-op", `→ ${DRIFT_OPS[stop.operation] || stop.operation || "转折"}`));
    const b = btn("", () => {
      activeIdx = i;
      renderStop();
    }, "ex-drift-stop-btn");
    b.append(
      el("small", "", stop.workTitle || stop.workId || `第 ${i + 1} 站`),
      el("strong", "", DRIFT_OPS[stop.operation] || stop.operation || ""),
    );
    track.append(b);
  });

  stage.append(track, detailSlot);
  renderStop();
}

// 9. quote_pair — side-by-side quote comparison highlighting focusWord & per-side provenance
function renderQuotePair(stage, data, ctx) {
  const pairs = Array.isArray(data.pairs) ? data.pairs : [];
  if (!pairs.length) {
    stage.append(el("p", "ed-caption", "暂无可并读的对照原句。"));
    return;
  }
  let activeIdx = 0;
  const tabs = pairs.length > 1 ? el("div", "ex-state-tabs") : null;
  const pairSlot = el("div", "ex-qp-slot");

  function renderSide(side, focusWord, fallbackLabel) {
    if (!side) return null;
    const resolved = side.ref ? ctx.resolver?.resolveRef?.(side.ref) : null;
    const layer = side.ref
      ? claimedLayer(side.epistemicKind || resolved?.ref?.layer || resolved?.ref?.kind, [side.ref], ctx.resolver)
      : normalizeLayer(side.epistemicKind || "editor");
    const locator = resolved?.ref?.locator || "";
    const quoteP = el("p", "ex-qp-excerpt");
    appendHighlightedWord(quoteP, side.excerpt || resolved?.ref?.text || "", focusWord);

    const actions = el("div", "ex-inspect-actions");
    if (side.ref && ctx.onInspectRef) {
      actions.append(
        btn(locator ? `${locator} ↗` : "核对出处 ↗", () => ctx.onInspectRef(side.ref, side.excerpt || ""), "ex-btn-inline"),
      );
    }
    if (ctx.onAskFromHere) {
      actions.append(
        btn("从此处插问", () => ctx.onAskFromHere({ ref: side.ref || "", excerpt: side.excerpt || "" }), "ex-btn-inline"),
      );
    }

    const col = el(
      "article",
      "ex-qp-side",
      el(
        "div",
        "ex-qp-side-head",
        el("strong", "", side.label || fallbackLabel),
        el("small", "ex-qp-layer", EPISTEMIC_LAYERS[layer].short),
      ),
      quoteP,
      actions.childElementCount ? actions : null,
    );
    applyEpistemicLayer(col, layer);
    return col;
  }

  function draw() {
    const pair = pairs[activeIdx];
    if (!pair) return;
    if (tabs) [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === activeIdx)));
    const grid = el(
      "div",
      "ex-qp-grid",
      renderSide(pair.left, pair.focusWord, "第一处"),
      renderSide(pair.right, pair.focusWord, "第二处"),
    );
    const meta = [];
    if (pair.focusWord) {
      meta.push(el("span", "ex-qp-chip", `对照关键词：${pair.focusWord}`));
    }
    const contrast = pair.contrast ? el("p", "ex-qp-contrast", pair.contrast) : null;
    pairSlot.replaceChildren(
      meta.length ? el("div", "ex-qp-meta", ...meta) : null,
      grid,
      contrast,
    );
  }

  if (tabs) {
    pairs.forEach((p, idx) => {
      const label = p.focusWord || p.left?.label || `对照 ${idx + 1}`;
      tabs.append(
        btn(label, () => {
          activeIdx = idx;
          draw();
        }, "ex-state-tab"),
      );
    });
    stage.append(tabs);
  }
  stage.append(pairSlot);
  draw();
}

// 10. plate_focus — clean original plate with crop/full toggle, lightbox & clickable focus callouts
function renderPlateFocus(stage, data, ctx) {
  const figRes = data.figure ? ctx.resolver?.resolveFigure?.(data.figure) : null;
  const fig = figRes?.figure;
  const callouts = Array.isArray(data.callouts) ? data.callouts : [];
  let activeIdx = 0;
  let cropped = Boolean(
    Array.isArray(fig?.box) &&
      fig.box.length === 4 &&
      fig.box.every(Number.isFinite) &&
      fig.box[2] > 0 &&
      fig.box[3] > 0,
  );

  const validBox = (box) =>
    Array.isArray(box) && box.length === 4 && box.every(Number.isFinite) && box[2] > 0 && box[3] > 0;

  const grid = el("div", callouts.length ? "ex-pf-grid" : "ex-pf-grid is-plate-only");
  const mediaCol = el("div", "ex-pf-media");
  const frame = el("div", "ex-pf-crop");
  const overlayLayer = el("div", "ex-pf-overlays");
  let imgEl = null;

  function syncCrop() {
    if (!imgEl || !fig?.url) return;
    const activeCallout = callouts[activeIdx];
    const targetBox = cropped && validBox(activeCallout?.box) ? activeCallout.box : cropped && validBox(fig.box) ? fig.box : null;
    if (targetBox && imgEl.naturalWidth && imgEl.naturalHeight) {
      const [bx, by, bw, bh] = targetBox;
      frame.classList.add("is-cropped");
      frame.style.aspectRatio = `${(imgEl.naturalWidth * bw) / (imgEl.naturalHeight * bh)}`;
      Object.assign(imgEl.style, {
        width: `${100 / bw}%`,
        height: `${100 / bh}%`,
        left: `${(-100 * bx) / bw}%`,
        top: `${(-100 * by) / bh}%`,
      });
    } else {
      frame.classList.remove("is-cropped");
      frame.style.aspectRatio = "";
      imgEl.removeAttribute("style");
    }
    overlayLayer.hidden = Boolean(targetBox && targetBox !== fig.box);
  }

  if (fig?.url) {
    imgEl = el("img");
    imgEl.src = fig.url;
    imgEl.loading = "lazy";
    imgEl.decoding = "async";
    imgEl.alt = data.caption || fig.text || fig.locator || "原书图版";
    imgEl.addEventListener("load", syncCrop);
    imgEl.addEventListener("click", () => data.figure && ctx.onOpenFigure?.(data.figure));
    frame.append(imgEl, overlayLayer);
  } else {
    frame.append(el("p", "ed-caption", data.caption || "原图文件未附，保留图版题注与观察要点。"));
  }

  const plateTools = el("div", "ex-pf-tools");
  const hasAnyBox = validBox(fig?.box) || callouts.some((c) => validBox(c.box));
  if (fig?.url && hasAnyBox) {
    const toggleBtn = btn(cropped ? "看同版整页" : "看裁切局部", () => {
      cropped = !cropped;
      toggleBtn.textContent = cropped ? "看同版整页" : "看裁切局部";
      syncCrop();
    }, "ex-btn-inline");
    plateTools.append(toggleBtn);
  }
  if (data.figure && ctx.onOpenFigure) {
    plateTools.append(btn("高清原图灯箱 ↗", () => ctx.onOpenFigure(data.figure), "ex-btn-inline"));
  }

  mediaCol.append(
    frame,
    data.caption || fig?.locator ? el("p", "ed-caption ex-pf-caption", [fig?.locator, data.caption || fig?.text].filter(Boolean).join(" · ")) : null,
    plateTools.childElementCount ? plateTools : null,
  );
  grid.append(mediaCol);

  if (callouts.length) {
    const sideCol = el("div", "ex-pf-side");
    const list = el("div", "ex-pf-list");
    const detailSlot = el("div");
    const buttons = [];
    const pinButtons = [];

    function selectCallout(idx) {
      activeIdx = idx;
      buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === idx)));
      pinButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === idx)));
      const c = callouts[idx];
      if (c) {
        detailSlot.replaceChildren(
          inspectBar({
            title: c.label,
            detail: c.detail || "",
            ref: c.ref,
            figure: data.figure,
            epistemicKind: c.epistemicKind || "source",
            ...ctx,
          }),
        );
      }
      syncCrop();
    }

    callouts.forEach((c, idx) => {
      const b = btn(`${idx + 1}. ${c.label}`, () => selectCallout(idx), "ex-hotspot-btn");
      list.append(b);
      buttons.push(b);

      if (validBox(c.box)) {
        const pin = btn("", () => selectCallout(idx), "ex-hotspot");
        pin.style.left = `${c.box[0] * 100}%`;
        pin.style.top = `${c.box[1] * 100}%`;
        pin.style.width = `${Math.max(4, c.box[2] * 100)}%`;
        pin.style.height = `${Math.max(4, c.box[3] * 100)}%`;
        pin.setAttribute("aria-label", `${idx + 1}. ${c.label}`);
        pin.append(el("span", "ex-hotspot-pin", String(idx + 1)));
        overlayLayer.append(pin);
        pinButtons.push(pin);
      }
    });

    sideCol.append(list, detailSlot);
    grid.append(sideCol);
    selectCallout(0);
  }

  stage.append(grid);
}

const EXPANDABLE_KINDS = new Set([
  "aligned_timelines",
  "plate_dissection",
  "plate_focus",
  "counterfactual_stage",
  "assemblage_swap",
  "spatial_constellation",
  "stratigraphy_layers",
]);

function renderStageByKind(stage, exhibit, options, ctx) {
  const data = exhibit.data || {};
  if (exhibit.kind === "custom_sandbox" && exhibit.sandbox) {
    mountSandboxExhibit(stage, exhibit, {
      palette: options.palette,
      typography: options.typography,
      resolver: options.resolver,
      onInspectRef: options.onInspectRef,
      onOpenFigure: options.onOpenFigure,
      onAskFromHere: options.onAskFromHere,
      onStateChange: options.onStateChange,
      state: options.state,
    });
  } else if (exhibit.kind === "aligned_timelines") renderAlignedTimelines(stage, data, ctx);
  else if (exhibit.kind === "negative_space_plate") renderNegativeSpacePlate(stage, data, ctx);
  else if (exhibit.kind === "assemblage_swap") renderAssemblageSwap(stage, data, ctx);
  else if (exhibit.kind === "counterfactual_stage") renderCounterfactualStage(stage, data, ctx);
  else if (exhibit.kind === "plate_dissection") renderPlateDissection(stage, data, ctx);
  else if (exhibit.kind === "stratigraphy_layers") renderStratigraphyLayers(stage, data, ctx);
  else if (exhibit.kind === "spatial_constellation") renderSpatialConstellation(stage, data, ctx);
  else if (exhibit.kind === "concept_drift") renderConceptDrift(stage, data, ctx);
  else if (exhibit.kind === "quote_pair") renderQuotePair(stage, data, ctx);
  else if (exhibit.kind === "plate_focus") renderPlateFocus(stage, data, ctx);
  else stage.append(el("p", "ed-caption", exhibit.prompt || exhibit.instruction || "暂不支持的展演类型。"));
}

function openExhibitModal(exhibit, options, ctx) {
  const opener = document.activeElement;
  const dlg = el("dialog", "ed-modal ex-expand-modal");
  const closeBtn = btn("关闭", () => dlg.close(), "ep-drawer-close");
  const body = el("div", "ed-body");
  const modalStage = el("div", "ex-stage");
  renderStageByKind(modalStage, exhibit, { ...options, compact: false }, ctx);
  body.append(modalStage);
  dlg.append(el("header", "", el("h2", "", exhibit.title || KIND_TITLES[exhibit.kind] || "图台全幅查看"), closeBtn), body);
  dlg.addEventListener("close", () => {
    dlg.remove();
    if (opener?.isConnected) opener.focus({ preventScroll: true });
  });
  document.body.append(dlg);
  dlg.showModal();
}

export function renderExhibit(host, exhibit, options = {}) {
  if (!exhibit || exhibit.kind === "none") return null;
  // Fallback seamlessly to v1 scene.js if legacy visual shape is passed
  if (!exhibit.kind && exhibit.views && exhibit.items) {
    return renderScene(host, exhibit, {
      figures: options.figures || {},
      inspect: options.onInspectRef,
      figure: options.onOpenFigure,
      state: options.state,
      change: options.onStateChange,
    });
  }

  const root = el("figure", options.compact ? "ex-frame is-compact" : "ex-frame");
  root.dataset.exhibitKind = exhibit.kind || "";

  const rawPrompt = String(exhibit.prompt || "").trim();
  const rawInstruction = String(exhibit.instruction || "").trim();
  const rawEpistemic = String(exhibit.epistemicNote || "").trim();
  const inlinePrompt = rawPrompt || (rawInstruction && !isBackstageText(rawInstruction) ? rawInstruction : "");
  const foldInstruction = rawInstruction && rawInstruction !== inlinePrompt ? rawInstruction : "";

  const headActions = el("div", "ex-head-actions");
  const ctx = {
    resolver: options.resolver,
    onInspectRef: options.onInspectRef,
    onOpenFigure: options.onOpenFigure,
    onAskFromHere: options.onAskFromHere,
  };
  if (EXPANDABLE_KINDS.has(exhibit.kind)) {
    headActions.append(btn("全幅展开 ⤢", () => openExhibitModal(exhibit, options, ctx), "ex-btn-inline"));
  }
  if (options.onAskFromHere) {
    headActions.append(btn("从图台插问", () => options.onAskFromHere({ excerpt: exhibit.title || "" }), "ex-btn-inline"));
  }

  const head = el(
    "header",
    "ex-head",
    el(
      "div",
      "ex-head-copy",
      el("div", "ex-kind-kicker", KIND_TITLES[exhibit.kind] || "视觉对照"),
      exhibit.title ? el("h3", "ex-title", exhibit.title) : null,
      inlinePrompt ? el("p", "ex-prompt", inlinePrompt) : null,
    ),
    headActions.childElementCount ? headActions : null,
  );
  const stage = el("div", "ex-stage");
  renderStageByKind(stage, exhibit, options, ctx);

  let backstageFold = null;
  if (foldInstruction || rawEpistemic) {
    backstageFold = el(
      "details",
      "ex-backstage-fold",
      el("summary", "", "图台说明与证据界限"),
      foldInstruction ? el("p", "ex-backstage-text", foldInstruction) : null,
      rawEpistemic ? el("p", "ex-backstage-text", rawEpistemic) : null,
    );
  }

  root.append(head, stage, backstageFold);
  host.append(root);
  return root;
}
