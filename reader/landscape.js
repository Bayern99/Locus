// Curtain-rise Macro Landscape (5 topologies), Semantic Zoom Bar, Rival Switcher, Revision Diff.
import { applyEpistemicLayer, claimedLayer } from "./epistemic.js";
import { mountSandboxExhibit } from "./exhibit-host.js";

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

export function resolveLandscapePlacement(landscape) {
  if (!landscape || landscape.topology === "none" || landscape.placement === "none") return "none";
  if (["curtain", "after_opening", "on_divergence", "collapsible"].includes(landscape.placement)) {
    return landscape.placement;
  }
  return "collapsible";
}

export function renderMacroLandscape(
  host,
  content,
  { onJumpPart, onInspectRef, onOpenFigure, onAskFromHere, resolver, mode = "inline", collapsible = false, defaultOpen = false } = {},
) {
  const land = content?.landscape;
  if (!land || land.topology === "none" || land.placement === "none") return null;

  const nodes = land.nodes || [];
  const edges = land.edges || [];
  const topology = land.topology || "constellation";

  let selectedId = nodes.slice().sort((a, b) => (b.weight || 1) - (a.weight || 1))[0]?.id || "";
  const whisper = el("aside", "lc-whisper");
  const nodeMap = new Map();
  const edgePaths = [];

  function renderWhisper() {
    const node = nodes.find((n) => n.id === selectedId);
    if (!node) {
      whisper.hidden = true;
      return;
    }
    whisper.hidden = false;
    const actions = el("div", "lc-whisper-actions");
    if (Number.isInteger(node.targetPart) && onJumpPart) {
      actions.append(btn(`进入第 ${String(node.targetPart).padStart(2, "0")} 节 →`, () => onJumpPart(node.targetPart), "ed-button"));
    }
    for (const r of [...new Set(node.refs || [])].slice(0, 3)) {
      const label = resolver?.resolveRef?.(r)?.ref?.locator || "依据";
      if (onInspectRef) actions.append(btn(`${label} ↗`, () => onInspectRef(r, node.sublabel || node.label), "ed-cite"));
    }
    if (node.figure && onOpenFigure) {
      actions.append(btn("看原图 ↗", () => onOpenFigure(node.figure), "ed-cite"));
    }
    if (onAskFromHere) {
      actions.append(btn("从这里插问", () => onAskFromHere({ ref: node.refs?.[0] || "", figure: node.figure || "", excerpt: node.label, partIndex: (node.targetPart || 1) - 1 }), "ed-link"));
    }
    whisper.replaceChildren(
      el("div", "lc-whisper-copy", el("strong", "", node.label), node.sublabel ? el("p", "", node.sublabel) : null),
      actions,
    );
  }

  function selectNode(id, jump = false, explicitItem = null) {
    selectedId = id;
    for (const [nid, btnNode] of nodeMap) {
      const connected = nid === id || edges.some((e) => (e.from === id && e.to === nid) || (e.to === id && e.from === nid));
      btnNode.setAttribute("aria-pressed", String(nid === id));
      btnNode.classList.toggle("is-dimmed", Boolean(id) && !connected);
    }
    for (const row of edgePaths) {
      const match = row.from === id || row.to === id;
      row.path.classList.toggle("is-focused", match);
      row.path.classList.toggle("is-dimmed", Boolean(id) && !match);
      row.labelNode?.classList.toggle("is-visible", match);
    }
    if (explicitItem) {
      const actions = el("div", "lc-whisper-actions");
      if (Number.isInteger(explicitItem.targetPart) && onJumpPart) {
        actions.append(btn(`进入第 ${String(explicitItem.targetPart).padStart(2, "0")} 节 →`, () => onJumpPart(explicitItem.targetPart), "ed-button"));
      }
      const itemRefs = explicitItem.refs || (explicitItem.ref ? [explicitItem.ref] : []);
      for (const r of [...new Set(itemRefs)].slice(0, 3)) {
        const label = resolver?.resolveRef?.(r)?.ref?.locator || "依据";
        if (onInspectRef) actions.append(btn(`${label} ↗`, () => onInspectRef(r, explicitItem.detail || explicitItem.summary || explicitItem.label), "ed-cite"));
      }
      if (explicitItem.figure && onOpenFigure) {
        actions.append(btn("看原图 ↗", () => onOpenFigure(explicitItem.figure), "ed-cite"));
      }
      whisper.hidden = false;
      whisper.replaceChildren(
        el("div", "lc-whisper-copy", el("strong", "", explicitItem.label || explicitItem.title || ""), explicitItem.detail || explicitItem.summary || explicitItem.gapText ? el("p", "", explicitItem.detail || explicitItem.summary || explicitItem.gapText) : null),
        actions,
      );
    } else {
      renderWhisper();
    }
    if (jump) {
      const target = explicitItem || nodes.find((n) => n.id === id);
      if (Number.isInteger(target?.targetPart) && onJumpPart) onJumpPart(target.targetPart);
    }
  }

  function makeNodeBtn(node, cls = "lc-node", positioned = true) {
    const b = btn("", () => selectNode(node.id), cls);
    b.dataset.weight = String(Math.min(5, Math.max(1, Number(node.weight || 3))));
    b.dataset.tone = node.tone || "primary";
    applyEpistemicLayer(b, claimedLayer(node.epistemicKind || "editor", node.refs || [], resolver));
    b.append(el("span", "", node.label), node.sublabel ? el("small", "lc-node-sub", node.sublabel) : null);
    if (positioned) {
      const sx = Math.max(10, Math.min(90, Number(node.x ?? 50)));
      const sy = Math.max(14, Math.min(86, Number(node.y ?? 50)));
      b.style.left = `clamp(4.4rem, ${sx}%, calc(100% - 4.4rem))`;
      b.style.top = `${sy}%`;
    }
    b.addEventListener("dblclick", () => selectNode(node.id, true));
    nodeMap.set(node.id, b);
    return b;
  }

  const stageSlot = el("div");

  if (topology === "custom_sandbox" && land.sandbox) {
    mountSandboxExhibit(stageSlot, land, {
      palette: content.palette,
      typography: content.typography,
      resolver,
      onInspectRef,
      onOpenFigure,
      onAskFromHere,
    });
    if (nodes.length) {
      const strip = el("div", "lc-dual-row");
      strip.style.marginTop = "0.9rem";
      for (const n of nodes) strip.append(makeNodeBtn(n, "lc-inline-node", false));
      stageSlot.append(strip);
    }
  } else if (topology === "dual_axis") {
    const dual = el("div", "lc-dual-stage");
    const tracks = Array.isArray(land.tracks) && land.tracks.length
      ? land.tracks
      : [
          {
            label: "第一轴线 · 原境与主线",
            nodes: nodes.filter((n) => (n.y ?? 50) < 50 || ["primary", "origin"].includes(n.tone)),
          },
          {
            label: "第二轴线 · 对照与张力",
            nodes: nodes.filter((n) => (n.y ?? 50) >= 50 && !["primary", "origin"].includes(n.tone)),
          },
        ];
    tracks.forEach((tr, idx) => {
      if (idx === 1 && land.centralTension) {
        dual.append(el("div", "lc-dual-seam", land.centralTension));
      }
      const row = el("div", "lc-dual-row");
      if (Array.isArray(tr.events) && tr.events.length) {
        for (const ev of [...tr.events].sort((a, b) => (a.pos ?? 0) - (b.pos ?? 0))) {
          const b = btn("", () => selectNode(ev.id, false, ev), "lc-inline-node");
          b.dataset.tone = tr.tone || "primary";
          applyEpistemicLayer(b, claimedLayer(ev.epistemicKind || "editor", ev.ref ? [ev.ref] : ev.refs || [], resolver));
          b.append(el("span", "", ev.label), ev.detail ? el("small", "lc-node-sub", ev.detail) : null);
          nodeMap.set(ev.id, b);
          row.append(b);
        }
      } else {
        const list = tr.nodes || (tr.nodeIds || []).map((id) => nodes.find((n) => n.id === id)).filter(Boolean);
        for (const n of list) row.append(makeNodeBtn(n, "lc-inline-node", false));
      }
      dual.append(el("section", "lc-dual-axis", el("div", "lc-dual-axis-label", tr.label || `轴线 ${idx + 1}`), row));
    });
    stageSlot.append(dual);
  } else if (topology === "strata") {
    const strataBox = el("div", "lc-strata-stage");
    const layers = Array.isArray(land.strata) && land.strata.length
      ? land.strata
      : [
          { label: "表层叙事", sub: "后出整合与文本呈现", nodes: nodes.filter((n) => (n.y ?? 50) <= 34) },
          { label: "中间结构", sub: "制度、器组与转折", nodes: nodes.filter((n) => (n.y ?? 50) > 34 && (n.y ?? 50) <= 67) },
          { label: "深层根基与沉默", sub: "原物、断层与未明之处", nodes: nodes.filter((n) => (n.y ?? 50) > 67) },
        ].filter((s) => s.nodes.length);
    for (const layer of layers) {
      const list = layer.nodes || (layer.nodeIds || []).map((id) => nodes.find((n) => n.id === id)).filter(Boolean);
      const matchingByTarget = layer.targetPart ? nodes.filter((n) => n.targetPart === layer.targetPart && !list.includes(n)) : [];
      const stratumItems = [...list, ...matchingByTarget].map((n) => makeNodeBtn(n, "lc-inline-node", false));
      const detailNode = layer.summary
        ? btn("", () => selectNode(layer.id, false, layer), "lc-inline-node")
        : null;
      if (detailNode) {
        detailNode.append(el("strong", "", layer.title || layer.label || ""), el("small", "lc-node-sub", layer.summary));
        applyEpistemicLayer(detailNode, claimedLayer(layer.epistemicKind || "editor", layer.refs || [], resolver));
        nodeMap.set(layer.id, detailNode);
      }
      const band = el(
        "section",
        "lc-stratum-band",
        el(
          "div",
          "lc-stratum-meta",
          el("strong", "", layer.depthLabel || layer.label || ""),
          layer.title && layer.depthLabel ? el("span", "", layer.title) : layer.sub ? el("span", "", layer.sub) : null,
        ),
        el(
          "div",
          "lc-stratum-nodes",
          detailNode,
          ...stratumItems,
          layer.silence ? el("div", "ex-stratum-silence", `沉默/边界：${layer.silence}`) : null,
        ),
      );
      strataBox.append(band);
    }
    stageSlot.append(strataBox);
  } else if (topology === "void_stage") {
    const voidField = el("div", "lc-void-stage");
    const svg = svgEl("svg", { class: "lc-svg", viewBox: "0 0 1000 560", preserveAspectRatio: "none", "aria-hidden": "true" });
    const nodePos = new Map(nodes.map((n) => [n.id, { x: (n.x ?? 50) * 10, y: (n.y ?? 50) * 5.6 }]));
    for (const edge of edges) {
      const a = nodePos.get(edge.from);
      const b = nodePos.get(edge.to);
      if (!a || !b) continue;
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2 - (edge.style === "return" ? 45 : 22);
      const p = svgEl("path", { d: `M ${a.x} ${a.y} Q ${mx} ${my}, ${b.x} ${b.y}`, class: "lc-edge" });
      p.dataset.style = edge.style || "tension";
      svg.append(p);
      let labelNode = null;
      if (edge.label) {
        labelNode = svgEl("text", { x: mx, y: my - 4, "text-anchor": "middle", class: "lc-edge-label" });
        labelNode.textContent = edge.label;
        svg.append(labelNode);
      }
      edgePaths.push({ from: edge.from, to: edge.to, path: p, labelNode });
    }
    voidField.append(svg);

    const spans = Array.isArray(land.voidSpans) && land.voidSpans.length
      ? land.voidSpans
      : [{ x: 32, y: 34, w: 36, h: 32, label: land.centralTension || "留白 · 尚未写明之处" }];
    for (const sp of spans) {
      const box = el(
        "button",
        "lc-void-span",
        el("strong", "", sp.label || ""),
        sp.gapText ? el("small", "lc-node-sub", sp.gapText) : null,
      );
      box.type = "button";
      box.style.left = `${sp.x ?? 30}%`;
      box.style.top = `${sp.y ?? 30}%`;
      box.style.width = `${sp.w ?? 36}%`;
      box.style.height = `${sp.h ?? 32}%`;
      box.addEventListener("click", () => selectNode(sp.id || "void", false, sp));
      voidField.append(box);
    }
    for (const n of nodes) voidField.append(makeNodeBtn(n, "lc-node", true));
    stageSlot.append(voidField);
  } else {
    // constellation (default spatial tension map with curved SVG arcs)
    const field = el("div", "lc-constellation-stage");
    const svg = svgEl("svg", { class: "lc-svg", viewBox: "0 0 1000 560", preserveAspectRatio: "none", "aria-hidden": "true" });
    const nodePos = new Map(nodes.map((n) => [n.id, { x: (n.x ?? 50) * 10, y: (n.y ?? 50) * 5.6 }]));
    for (const edge of edges) {
      const a = nodePos.get(edge.from);
      const b = nodePos.get(edge.to);
      if (!a || !b) continue;
      const mx = (a.x + b.x) / 2;
      const my = (a.y + b.y) / 2 - (edge.style === "return" ? 45 : 22);
      const p = svgEl("path", { d: `M ${a.x} ${a.y} Q ${mx} ${my}, ${b.x} ${b.y}`, class: "lc-edge" });
      p.dataset.style = edge.style || "tension";
      svg.append(p);
      let labelNode = null;
      if (edge.label) {
        labelNode = svgEl("text", { x: mx, y: my - 4, "text-anchor": "middle", class: "lc-edge-label" });
        labelNode.textContent = edge.label;
        svg.append(labelNode);
      }
      edgePaths.push({ from: edge.from, to: edge.to, path: p, labelNode });
    }
    field.append(svg, ...nodes.map((n) => makeNodeBtn(n, "lc-node", true)));
    stageSlot.append(field);
  }

  const kickerText =
    mode === "curtain"
      ? "全篇形状 · 入场全景"
      : mode === "on_divergence"
        ? "全篇形状 · 分歧处回望"
        : "全篇形状";

  const innerContent = el(
    "div",
    "lc-inner",
    el(
      "header",
      "lc-head",
      el(
        "div",
        "lc-head-copy",
        el("div", "lc-kicker", kickerText),
        el("h2", "lc-title", land.title || content.title || "全篇地形"),
        land.subtitle ? el("p", "lc-subtitle", land.subtitle) : null,
      ),
      land.centralTension ? el("div", "lc-tension-pill", land.centralTension) : null,
    ),
    stageSlot,
    whisper,
  );

  let root;
  if (collapsible) {
    root = el(
      "details",
      "lc-collapsible",
      el(
        "summary",
        "lc-collapsible-summary",
        el("span", "lc-kicker", "全篇形状"),
        el("strong", "", land.title || "展开全篇结构地形"),
        land.centralTension ? el("span", "lc-collapsible-hint", land.centralTension) : null,
      ),
      el("div", "lc-collapsible-body", innerContent),
    );
    root.open = Boolean(defaultOpen);
  } else {
    root = el("section", mode === "curtain" ? "lc-curtain is-curtain" : "lc-curtain is-inline", innerContent);
  }
  root.id = "macro-landscape";
  host.append(root);
  if (selectedId) selectNode(selectedId);
  return root;
}

export function renderSemanticZoomBar(
  host,
  {
    onMacro,
    onMeso,
    onMicro,
    active = "meso",
    hasLandscape = true,
    activePartNo = null,
    activePartTitle = "",
    microActive = false,
  } = {},
) {
  const bar = el("nav", "lc-zoom-bar");
  bar.setAttribute("aria-label", "三层尺度缩放");
  const stops = [
    ...(hasLandscape ? [["macro", "远景 · 全篇", onMacro]] : [["macro", "远景 · 开篇", onMacro]]),
    ["meso", "中景 · 正文", onMeso],
    ["micro", "近景 · 原句", onMicro],
  ];
  const buttons = new Map();
  let current = active;
  let partNoState = activePartNo;
  let partTitleState = activePartTitle;
  let microState = Boolean(microActive);

  function updateMicroLabel() {
    const b = buttons.get("micro");
    if (!b) return;
    const pad = partNoState != null ? String(partNoState).padStart(2, "0") : "";
    if (microState && pad) {
      b.textContent = `退回第 ${pad} 节`;
    } else if (pad) {
      b.textContent = `近景 · 第 ${pad} 节`;
    } else {
      b.textContent = "近景 · 原句";
    }
    b.title = partTitleState ? `第 ${pad} 节原句与图版：${partTitleState}` : b.textContent;
    b.setAttribute("aria-label", b.title);
  }

  function setZoom(key, trigger = false) {
    current = key;
    for (const [k, b] of buttons) b.setAttribute("aria-pressed", String(k === key));
    const reader = document.getElementById("reader");
    if (reader) {
      reader.classList.remove("zoom-macro", "zoom-meso", "zoom-micro");
      reader.classList.add(`zoom-${key}`);
    }
    if (trigger) stops.find(([k]) => k === key)?.[2]?.();
  }

  function setActivePart(partNo, partTitle = "") {
    partNoState = partNo;
    partTitleState = partTitle || "";
    updateMicroLabel();
  }

  function setMicroActive(on) {
    microState = Boolean(on);
    updateMicroLabel();
    setZoom(microState ? "micro" : "meso", false);
  }

  for (const [key, label] of stops) {
    const b = btn(label, () => setZoom(key, true), "lc-zoom-btn");
    b.dataset.zoomKey = key;
    buttons.set(key, b);
    bar.append(b);
  }
  updateMicroLabel();
  setZoom(current, false);
  host.append(bar);
  return { bar, setZoom, setActivePart, setMicroActive };
}

export function renderRivalSwitcher(host, content, { activeIndex = 0, lenses = [], onSwitch } = {}) {
  const rivals = Array.isArray(content?.rivalReadings) ? content.rivalReadings : [];
  const lensList = Array.isArray(lenses) ? lenses : [];
  if (!rivals.length && !lensList.length) return null;

  const box = el("section", "lc-rival-box");
  box.setAttribute("aria-label", "对照与竞争读法");

  const tabs = el("div", "lc-rival-tabs");
  const options = [
    {
      label: `主读法 · ${content.title || "第一条路径"}`,
      divergence: content.rivalDivergence || "",
      kind: "main",
    },
    ...rivals.map((r, idx) => ({
      label: `另一种读法${rivals.length > 1 ? " " + (idx + 1) : ""} · ${r.title || "对读版本"}`.trim(),
      divergence: r.rivalDivergence || content.rivalDivergence || "",
      kind: "rival",
    })),
    ...lensList.map((l) => ({
      label: `全篇异读 · ${l.title || "配套异读"}`,
      divergence: l.disagreement || l.relation || "",
      kind: "lens",
    })),
  ];

  options.forEach((opt, idx) => {
    const b = btn(opt.label, () => onSwitch?.(idx), "lc-rival-tab");
    b.setAttribute("aria-pressed", String(idx === activeIndex));
    b.dataset.readingKind = opt.kind;
    tabs.append(b);
  });

  const activeDivRaw = options[activeIndex]?.divergence || rivals[0]?.rivalDivergence || lensList[0]?.disagreement || content.rivalDivergence || "";
  const divItems = Array.isArray(activeDivRaw) ? activeDivRaw : activeDivRaw ? [activeDivRaw] : [];
  let divNode = null;
  if (divItems.length) {
    divNode = el(
      "details",
      "lc-divergence-fold",
      el("summary", "", "查看核心分歧所在"),
      el(
        "div",
        "lc-divergence",
        ...divItems.map((item) => {
          if (typeof item === "string") return el("p", "", item);
          return el(
            "p",
            "",
            [item.area || item.point || item.title, item.divergence || item.summary || item.detail, item.readingA && item.readingB ? `（读法一：${item.readingA} ／ 读法二：${item.readingB}）` : ""]
              .filter(Boolean)
              .join(" · "),
          );
        }),
      ),
    );
  }
  box.append(
    el("div", "lc-rival-head", el("span", "ed-kicker", "势均力敌的读法切换"), tabs),
    divNode,
  );
  host.append(box);
  return box;
}

export function renderRevisionDiff(host, diff, { resolver, onInspectRef } = {}) {
  if (!diff) return null;
  const details = el(
    "details",
    "lc-revision-diff",
    el(
      "summary",
      "",
      `与先前读法相比发生了什么变化${diff.againstTitle ? "（对照：" + diff.againstTitle + "）" : ""}${diff.summary ? " · " + diff.summary : ""}`,
    ),
  );
  if (diff.question) {
    details.append(el("p", "ed-caption", `重编问题：${diff.question}`));
  }
  if (Array.isArray(diff.changes) && diff.changes.length) {
    for (const ch of diff.changes) {
      details.append(
        el(
          "div",
          "lc-revision-holds",
          ch.area ? el("div", "ed-kicker", ch.area) : null,
          el(
            "div",
            "lc-revision-grid",
            ch.before ? el("div", "lc-revision-col", el("div", "ed-kicker", "先前读法"), el("p", "", ch.before)) : null,
            ch.after ? el("div", "lc-revision-col", el("div", "ed-kicker", "本次重编"), el("p", "", ch.after)) : null,
          ),
          ch.why ? el("p", "ed-caption", `变动缘由：${ch.why}`) : null,
        ),
      );
    }
  } else if (diff.before || diff.after) {
    details.append(
      el(
        "div",
        "lc-revision-grid",
        diff.before ? el("div", "lc-revision-col", el("div", "ed-kicker", "先前读法"), el("p", "", diff.before)) : null,
        diff.after ? el("div", "lc-revision-col", el("div", "ed-kicker", "本次重编"), el("p", "", diff.after)) : null,
      ),
    );
  }
  const holdsList = Array.isArray(diff.stillHolds) ? diff.stillHolds : diff.stillHolds ? [diff.stillHolds] : [];
  if (holdsList.length) {
    details.append(
      el(
        "div",
        "lc-revision-holds",
        el("strong", "", "依然成立的基础："),
        el("ul", "", ...holdsList.map((h) => el("li", "", h))),
      ),
    );
  }
  if (Array.isArray(diff.refs) && diff.refs.length && onInspectRef) {
    const strip = el("div", "ed-refs");
    strip.style.marginTop = "0.65rem";
    for (const r of [...new Set(diff.refs)]) {
      const label = resolver?.resolveRef?.(r)?.ref?.locator || r;
      strip.append(btn(label + " ↗", () => onInspectRef(r), "ed-cite"));
    }
    details.append(strip);
  }
  host.append(details);
  return details;
}
