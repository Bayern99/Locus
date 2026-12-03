import {renderFrontispiece} from "./frontispiece.js";

const voices = {
  source: "据原文或图版",
  author: "书中解释",
  editor: "编读推论",
  hypothesis: "假想作比较",
};
const SVG = "http://www.w3.org/2000/svg";
let stageCount = 0;

function el(tag, cls = "", ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.append(...children.filter(child => child != null));
  return node;
}

function button(label, action, cls = "mp-lens-link") {
  const node = el("button", cls, label);
  node.type = "button";
  node.onclick = action;
  return node;
}

function svg(tag, attributes) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function citations(refs, {inspect, references} = {}) {
  const items = [...new Set(refs)];
  if (!inspect || !items.length) return null;
  return el("div", "mp-lens-refs", ...items.map((ref, index) => {
    const location = references?.[ref]?.locator;
    const label = location || (items.length === 1 ? "查依据" : "依据 " + (index + 1));
    return button(label, () => inspect(ref));
  }));
}

function sourceFigure(key, {figures, figure}) {
  const asset = figures?.[key];
  if (!asset?.url) return null;
  const crop = el("span", "mp-lens-crop");
  const img = el("img");
  img.alt = asset.text || "原书图版";
  img.loading = "lazy";
  img.decoding = "async";
  if (asset.box?.length === 4) {
    img.addEventListener("load", () => {
      const [x, y, w, h] = asset.box;
      if (!w || !h || !img.naturalWidth || !img.naturalHeight) return;
      crop.classList.add("mp-lens-cropped");
      crop.style.aspectRatio = img.naturalWidth * w / (img.naturalHeight * h);
      Object.assign(img.style, {
        width: (100 / w) + "%",
        height: (100 / h) + "%",
        left: (-100 * x / w) + "%",
        top: (-100 * y / h) + "%",
      });
    });
  }
  const label = "打开原图" + (asset.locator ? " · " + asset.locator : "");
  const art = figure ? button("", () => figure(key), "mp-lens-picture") : el("div", "mp-lens-picture");
  art.append(crop);
  if (figure) art.setAttribute("aria-label", label);
  img.addEventListener("error", () => {art.hidden = true;});
  crop.append(img);
  img.src = asset.url;
  return art;
}

function referencedFrame(key, {art, parts}) {
  const index = Number(key) - 1, prior = art?.frames?.[index];
  if (!prior || !parts?.[index]) return null;
  const temp = el("div");
  const frame = {...prior, step: 1, pins: []};
  renderFrontispiece(temp, {...art, overview: prior.caption, frames: [frame]}, {parts: [parts[index]]});
  const svg = temp.querySelector("svg.mp-front-paper");
  return svg ? el("div", "mp-lens-picture mp-lens-drawing", svg) : null;
}

function panelView(panel, options) {
  const image = panel.asset.kind === "figure" ? sourceFigure(panel.asset.key, options) :
    panel.asset.kind === "frame" ? referencedFrame(panel.asset.key, options) : null;
  const style = "mp-lens-panel mp-lens-panel-" + panel.status;
  const caption = voices[panel.status] + (image && panel.asset.kind === "frame" ? " · 原读法示意图" : "");
  return el("li", style,
    el("div", "mp-lens-panel-heading", el("span", "mp-lens-panel-label", panel.label), el("span", "mp-lens-voice", caption)),
    image,
    el("strong", "mp-lens-focus", panel.focus),
    el("p", "mp-lens-detail", panel.detail),
    citations(panel.refs, options));
}

function stageView(stage, options, reading) {
  if (!stage?.states?.length) return null;
  const marker = "mp-lens-arrow-" + (++stageCount);
  const field = el("div", "mp-lens-field");
  field.setAttribute("aria-hidden", "true");
  const backdrop = el("div", "mp-lens-backdrop");
  const paths = svg("g", {});
  const diagram = svg("svg", {viewBox: "0 0 100 100", preserveAspectRatio: "none"});
  const defs = svg("defs", {});
  const arrow = svg("marker", {id: marker, markerWidth: 6, markerHeight: 6, refX: 5, refY: 3, orient: "auto"});
  arrow.append(svg("path", {d: "M0 0 L6 3 L0 6 Z"}));
  defs.append(arrow);
  diagram.append(defs, paths);
  const marks = new Map(stage.marks.map(({id, label, tone}) => {
    const cls = "mp-lens-mark mp-lens-mark-" + tone;
    return [id, el("span", cls, label)];
  }));
  const frames = new Map();
  const drawnLinks = new Map();
  field.append(backdrop, diagram, ...marks.values());
  const readout = el("div", "mp-lens-readout");
  readout.setAttribute("aria-live", "polite");
  const tabs = stage.states.map((state, index) => button(state.label, () => show(index), "mp-lens-link mp-lens-state"));
  const controls = el("div", "mp-lens-states", ...tabs);
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", stage.title);
  for (const [index, tab] of tabs.entries()) {
    tab.addEventListener("keydown", event => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const next = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
      tabs[next].focus();
      show(next);
    });
  }
  function show(index) {
    const state = stage.states[index];
    const positions = new Map(state.marks.map(mark => [mark.id, mark]));
    for (const [id, node] of marks.entries()) {
      const point = positions.get(id);
      if (point) {
        node.style.left = point.x + "%";
        node.style.top = point.y + "%";
      }
      node.classList.toggle("mp-lens-mark-present", Boolean(point));
    }
    if (state.frame && !frames.has(state.frame)) frames.set(state.frame, referencedFrame(state.frame, options));
    const frame = frames.get(state.frame);
    if (frame !== backdrop.firstChild) backdrop.replaceChildren(...(frame ? [frame] : []));
    field.classList.toggle("mp-lens-field-with-art", Boolean(frame));
    const visibleLinks = new Set();
    const relations = [];
    for (const link of state.links) {
      const a = positions.get(link.from), b = positions.get(link.to);
      if (!a || !b) continue;
      const dx = b.x - a.x, dy = b.y - a.y;
      const fraction = Math.min(.42, 10 / Math.max(1, Math.hypot(dx, dy)));
      const key = JSON.stringify([link.from, link.to, link.label]);
      visibleLinks.add(key);
      if (!drawnLinks.has(key)) {
        const line = svg("line", {"vector-effect": "non-scaling-stroke", "marker-end": "url(#" + marker + ")"});
        drawnLinks.set(key, line);
        paths.append(line);
      }
      const line = drawnLinks.get(key);
      const position = {
        x1: a.x + dx * fraction,
        x2: b.x - dx * fraction,
        y1: a.y + dy * fraction,
        y2: b.y - dy * fraction,
      };
      for (const [name, value] of Object.entries(position)) line.setAttribute(name, value);
      relations.push(el("li", "", marks.get(link.from).textContent + " → " +
        marks.get(link.to).textContent + " · " + link.label));
    }
    for (const [key, line] of drawnLinks) {
      if (visibleLinks.has(key)) continue;
      line.remove();
      drawnLinks.delete(key);
    }
    for (const [i, tab] of tabs.entries()) tab.setAttribute("aria-pressed", String(i === index));
    readout.replaceChildren(el("p", "", state.caption));
    if (relations.length) readout.append(el("ul", "", ...relations));
    if (reading.selected !== index) {
      reading.selected = index;
      options.change?.();
    }
  }
  const wrap = el("div", "mp-lens-stage", el("p", "mp-lens-stage-title", stage.title), controls, field, readout);
  const initial = Number.isInteger(reading.selected) && stage.states[reading.selected] ? reading.selected : 0;
  reading.selected = initial;
  show(initial);
  return wrap;
}

function visualView(visual, options, reading) {
  const panels = el("ol", "mp-lens-panels mp-lens-" + visual.form,
    ...visual.panels.map(panel => panelView(panel, options)));
  return el("figure", "mp-lens-visual", el("figcaption", "", visual.title), stageView(visual.stage, options, reading), panels);
}

function paragraphView(paragraph, options) {
  return el("div", "mp-lens-paragraph",
    el("p", "mp-lens-prose", paragraph.text),
    el("div", "mp-lens-provenance",
      el("span", "mp-lens-voice", voices[paragraph.voice]), citations(paragraph.refs, options)));
}

function movementState(state, lensId, step) {
  if (!state) return {};
  if (!Object.hasOwn(state, lensId) || !Array.isArray(state[lensId])) {
    Object.defineProperty(state, lensId, {value: [], configurable: true, enumerable: true, writable: true});
  }
  const entries = state[lensId];
  if (!entries[step] || typeof entries[step] !== "object" || Array.isArray(entries[step])) entries[step] = {};
  return entries[step];
}

function reflection(lens, movement, lensIndex, options, reading) {
  if (!options.onSave && !options.onExplore) return null;
  const field = el("textarea", "mp-lens-answer");
  field.value = typeof reading.draft === "string" ? reading.draft : "";
  field.placeholder = "哪里改变了你的理解？还缺什么依据？";
  const label = el("label", "mp-lens-answer-label", "这一步怎样改变了我的理解", field);
  const refs = [...new Set([
    ...movement.paragraphs.flatMap(paragraph => paragraph.refs),
    ...movement.visual.panels.flatMap(panel => panel.refs),
  ])];
  const context = () => {
    const state = movement.visual.stage?.states?.[reading.selected];
    return "异读《" + lens.title + "》 · " + movement.title +
      (state ? " · 图中选择「" + state.label + "」 · " + state.caption : "");
  };
  function draft() {
    const text = field.value.trim();
    if (!text) field.focus();
    return text;
  }
  field.addEventListener("input", () => {
    reading.draft = field.value;
    options.change?.();
  });
  const actions = el("div", "mp-lens-reflection-actions",
    options.onSave ? button("保存这次看法", () => {
      const text = draft();
      if (text) options.onSave(text, refs, context(), lensIndex);
    }) : null,
    options.onExplore ? button("带着当前图和看法重读全篇 ↗", () => {
      const question = draft();
      if (question) options.onExplore({question, refs, context: context()}, lensIndex);
    }) : null);
  return el("details", "mp-lens-reflection", el("summary", "", "我的看法"), label, actions);
}

function movementView(lens, movement, index, step, options) {
  const [lead, ...remaining] = movement.paragraphs;
  const reading = movementState(options.state, lens.id, step);
  const section = el("section", "mp-lens-movement",
    el("h3", "", movement.title),
    paragraphView(lead, options),
    visualView(movement.visual, options, reading),
    ...remaining.map(paragraph => paragraphView(paragraph, options)),
    el("p", "mp-lens-turn", movement.visual.turn),
    reflection(lens, movement, index, options, reading));
  section.id = "lens-" + index + "-" + step;
  return section;
}

function lensView(lens, index, options) {
  const intro = el("header", "mp-lens-intro",
    el("h2", "", lens.title),
    el("p", "mp-lens-question", lens.question),
    el("p", "mp-lens-relation", lens.relation),
    el("p", "mp-lens-prose", lens.opening));
  const ending = el("section", "mp-lens-return",
    el("h3", "", "回到开篇"),
    el("p", "mp-lens-prose", lens.returnTo),
    el("div", "mp-lens-limits",
      el("section", "", el("h4", "", "仍可分歧"), el("p", "", lens.disagreement)),
      el("section", "", el("h4", "", "待解"), el("p", "", lens.open))));
  const directions = el("section", "mp-lens-directions",
    el("h3", "", "从这里再读"),
    ...lens.directions.map(trail => {
      const title = options.onExplore && trail.refs.length ?
        button(trail.title + " ↗", () => options.onExplore(trail, index)) : el("strong", "", trail.title);
      return el("div", "mp-lens-direction", title, el("p", "", trail.question), citations(trail.refs, options));
    }),
    options.onMethod ? button("试用主读法的方法演练 ↗", options.onMethod, "mp-lens-link mp-lens-method") : null);
  return el("article", "mp-lens-article", intro,
    ...lens.movements.map((movement, step) => movementView(lens, movement, index, step, options)), ending, directions);
}

export function renderLenses(host, lenses, options = {}) {
  if (!Array.isArray(lenses) || !lenses.length) return null;
  const root = el("section", "mp-lenses");
  root.id = "lenses";
  root.setAttribute("aria-label", "全篇异读");
  const kicker = el("p", "mp-lens-kicker", options.attached?
    "全篇异读　·　据已有精读与图读另编":"全篇异读　·　模型编创与复核");
  const content = el("div");
  const tabs = lenses.map((lens, i) => button(lens.title, () => display(i), "mp-lens-link mp-lens-tab"));
  const menu = tabs.length > 1 ? el("nav", "mp-lens-tabs", ...tabs) : null;
  if (menu) menu.setAttribute("aria-label", "选择全篇读法");
  function display(index) {
    for (const [i, tab] of tabs.entries()) tab.setAttribute("aria-pressed", String(index === i));
    content.replaceChildren(lensView(lenses[index], index, options));
  }
  root.append(kicker);
  if (menu) root.append(menu);
  root.append(content);
  host.append(root);
  const initial = Number.isInteger(options.initialIndex) && lenses[options.initialIndex] ? options.initialIndex : 0;
  display(initial);
  return root;
}
