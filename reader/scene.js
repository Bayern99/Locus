const SVG = "http://www.w3.org/2000/svg";
let sceneCount = 0;

const element = (tag, className, content) => {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (content) node.textContent = content;
  return node;
};
const button = (label, className, action) => {
  const node = element("button", className, label);
  node.type = "button";
  node.onclick = action;
  return node;
};
const svgElement = (tag, attrs = {}) => {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  return node;
};

function cropFor(figure) {
  const box = figure.box;
  return Array.isArray(box) && box.length === 4 && box.every(Number.isFinite)
    && box[0] >= 0 && box[1] >= 0 && box[2] > 0 && box[3] > 0
    && box[0] + box[2] <= 1.000001 && box[1] + box[3] <= 1.000001 ? box : null;
}

function sourcePicture(figure) {
  const thumb = element("span", "mp-scene-thumb");
  thumb.hidden = true;
  const image = element("img");
  image.alt = "";
  image.loading = "lazy";
  image.decoding = "async";
  const crop = cropFor(figure);
  image.addEventListener("load", () => {
    if (crop && image.naturalWidth && image.naturalHeight) {
      const [x, y, w, h] = crop;
      thumb.classList.add("mp-scene-crop");
      thumb.style.setProperty("--mp-crop-ratio", image.naturalWidth * w / (image.naturalHeight * h));
      image.style.width = `${100 / w}%`;
      image.style.height = `${100 / h}%`;
      image.style.left = `${-100 * x / w}%`;
      image.style.top = `${-100 * y / h}%`;
    }
    thumb.hidden = false;
  });
  thumb.append(image);
  image.src = figure.url;
  // A placeholder gives a lazy image layout dimensions while it is loading.
  thumb.hidden = false;
  image.addEventListener("error", () => { thumb.hidden = true; });
  return thumb;
}

function readings(view) {
  const entries = new Map();
  for (const group of view.groups) {
    for (const entry of group.entries) {
      entries.set(entry.item, { group: group.label, reading: entry.reading });
    }
  }
  return entries;
}

function changedItems(items, before, after) {
  const changes = { moved: [], reread: [], added: [], removed: [], same: [] };
  for (const item of items) {
    const a = before.get(item.id);
    const b = after.get(item.id);
    if (!a && !b) continue;
    if (!a) changes.added.push(item.label);
    else if (!b) changes.removed.push(item.label);
    else if (a.group !== b.group) changes.moved.push(item.label);
    else if (a.reading !== b.reading) changes.reread.push(item.label);
    else changes.same.push(item.label);
  }
  return changes;
}

function changedRelations(items, before, after) {
  const keyOf = ({ from, to, label }) => JSON.stringify([from, to, label]);
  const changed = (left, right) => {
    const other = new Set((right.links || []).map(keyOf));
    return (left.links || []).filter((link) => !other.has(keyOf(link))).map(({ from, to, label }) =>
      `${items.get(from)?.label || from} → ${items.get(to)?.label || to}（${label}）`);
  };
  return { added: changed(after, before), removed: changed(before, after) };
}

function cardPositions(cards) {
  const positions = new Map();
  for (const [id, card] of cards) {
    if (card.node.isConnected && !card.node.hidden) {
      positions.set(id, card.node.getBoundingClientRect());
    }
  }
  return positions;
}

function moveCards(cards, previousPositions) {
  const motions = [];
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return motions;
  for (const [id, card] of cards) {
    card.motion?.cancel();
    const before = previousPositions.get(id);
    if (!before || card.node.hidden || !card.node.animate) continue;
    const now = card.node.getBoundingClientRect();
    const x = before.left - now.left;
    const y = before.top - now.top;
    if (Math.abs(x) + Math.abs(y) <= 2) continue;
    card.motion = card.node.animate(
      [{ transform: `translate(${x}px, ${y}px)`, opacity: .55 }, { transform: "none", opacity: 1 }],
      { duration: 310, easing: "cubic-bezier(.18,.69,.31,1)" },
    );
    motions.push(card.motion.finished);
  }
  return motions;
}

function curve(a, b, origin) {
  const ax = a.left - origin.left;
  const ay = a.top - origin.top + a.height / 2;
  const bx = b.left - origin.left;
  const by = b.top - origin.top + b.height / 2;
  if (ax + a.width < bx) {
    const start = ax + a.width;
    const mid = (start + bx) / 2;
    return `M ${start} ${ay} C ${mid} ${ay}, ${mid} ${by}, ${bx - 3} ${by}`;
  }
  if (bx + b.width < ax) {
    const end = bx + b.width;
    const mid = (ax + end) / 2;
    return `M ${ax} ${ay} C ${mid} ${ay}, ${mid} ${by}, ${end + 3} ${by}`;
  }
  const outside = Math.max(4, Math.min(ax, bx) - 15);
  return `M ${ax} ${ay} C ${outside} ${ay}, ${outside} ${by}, ${bx - 3} ${by}`;
}

export function renderScene(host, visual, options = {}) {
  const { figures = {}, inspect, figure, change, state = {} } = options;
  if (!visual || !visual.views?.length || !visual.items?.length) return;
  const count = ++sceneCount;
  const items = new Map(visual.items.map((item) => [item.id, item]));
  const root = element("figure", `mp-scene mp-scene-${visual.form}`);
  const title = element("h3", "mp-scene-title", visual.title);
  title.id = `mp-scene-heading-${count}`;
  root.setAttribute("aria-labelledby", title.id);
  const caption = element("figcaption", "mp-scene-caption");
  caption.append(title);
  if (visual.instruction) caption.append(element("p", "mp-scene-instruction", visual.instruction));
  const controls = element("div", "mp-scene-controls");
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", "切换观察视角");
  const result = element("p", "mp-scene-result");
  result.setAttribute("aria-live", "polite");
  const diagram = element("div", "mp-scene-diagram");
  const layout = element("div", "mp-scene-layout");
  const edgeCanvas = svgElement("svg", { class: "mp-scene-edges", "aria-hidden": "true" });
  const markerId = `mp-scene-arrow-${count}`;
  const defs = svgElement("defs");
  const marker = svgElement("marker", {
    id: markerId, viewBox: "0 0 8 8", refX: 7, refY: 4, markerWidth: 6, markerHeight: 6,
    orient: "auto",
  });
  marker.append(svgElement("path", { d: "M 0 0 L 8 4 L 0 8 z", class: "mp-scene-arrowhead" }));
  defs.append(marker);
  const edgePaths = svgElement("g");
  edgeCanvas.append(defs, edgePaths);
  if (visual.form === "network") diagram.append(edgeCanvas);
  diagram.append(layout);
  const missing = element("div", "mp-scene-absent");
  const relation = element("ul", "mp-scene-relations");
  relation.setAttribute("aria-label", "图中关系");
  const inspector = element("div", "mp-scene-inspector");
  const details = element("div", "mp-scene-inspector-copy");
  details.setAttribute("aria-live", "polite");
  const actions = element("div", "mp-scene-actions");
  inspector.append(details, actions);
  const delta = element("div", "mp-scene-changes");
  root.append(caption, controls, result, diagram, missing, relation, inspector, delta);

  if (!Number.isInteger(state.view) || !visual.views[state.view]) state.view = 0;
  if (!Number.isInteger(state.previous) || !visual.views[state.previous] || state.previous === state.view) {
    state.previous = null;
  }
  if (!items.has(state.item)) state.item = visual.items[0].id;

  let activeRelation = -1;
  const cards = new Map();
  for (const [order, item] of visual.items.entries()) {
    const node = button("", "mp-scene-item", () => selectItem(item.id));
    node.style.setProperty("--identity", String(order % 6));
    const identity = element("span", "mp-scene-item-id", item.label);
    const reading = element("span", "mp-scene-item-reading");
    const category = element("span", "mp-scene-item-category");
    const dot = element("span", "mp-scene-item-dot");
    dot.setAttribute("aria-hidden", "true");
    const group = element("span", "mp-scene-item-head");
    group.append(dot, identity);
    const plate = figures[item.figure];
    if (plate?.url) node.append(sourcePicture(plate));
    node.append(group, reading, category);
    cards.set(item.id, { node, reading, category });
  }

  const tabs = visual.views.map((view, index) => {
    const tab = button(view.label, "mp-scene-view", () => selectView(index));
    controls.append(tab);
    return tab;
  });

  function updateInspector() {
    const item = items.get(state.item);
    const view = visual.views[state.view];
    const current = readings(view).get(state.item);
    const previous = state.previous === null ? null : readings(visual.views[state.previous]).get(state.item);
    const selectedLink = view.links?.[activeRelation];
    details.replaceChildren(element("strong", "", item.label));
    if (item.detail) details.append(element("p", "", item.detail));
    if (current && previous && (current.group !== previous.group || current.reading !== previous.reading)) {
      details.append(
        element("p", "mp-scene-inspector-previous", `${previous.group} · ${previous.reading}`),
        element("p", "mp-scene-inspector-reading", `${current.group} · ${current.reading}`),
      );
    }
    if (!current) details.append(element("p", "mp-scene-inspector-reading", "此对象在当前视角下未列入图中。"));
    actions.replaceChildren();
    if (item.ref && typeof inspect === "function") {
      actions.append(button("查看依据 ↗", "mp-scene-source", () => inspect(item.ref)));
    }
    const plate = figures[item.figure];
    if (plate && typeof figure === "function") {
      actions.append(button("查看原图 ↗", "mp-scene-source", () => figure(item.figure)));
      if (plate.locator) actions.append(element("small", "mp-scene-locator", plate.locator));
    }
    for (const [id, { node }] of cards) {
      node.setAttribute("aria-pressed", String(id === state.item));
      node.classList.toggle("mp-scene-linked", selectedLink?.from === id || selectedLink?.to === id);
    }
    for (const control of missing.querySelectorAll("button")) {
      control.setAttribute("aria-pressed", String(control.dataset.item === state.item));
    }
  }

  function drawEdges() {
    if (visual.form !== "network" || !diagram.isConnected) return;
    const bounds = diagram.getBoundingClientRect();
    const paths = [];
    for (const [index, link] of (visual.views[state.view].links || []).entries()) {
      const a = cards.get(link.from)?.node;
      const b = cards.get(link.to)?.node;
      if (!a || !b || !a.isConnected || !b.isConnected || a.hidden || b.hidden) continue;
      const emphasized = activeRelation === index || (activeRelation < 0 && (link.from === state.item || link.to === state.item));
      paths.push(svgElement("path", {
        d: curve(a.getBoundingClientRect(), b.getBoundingClientRect(), bounds),
        class: emphasized ? "mp-scene-edge mp-scene-edge-focus" : "mp-scene-edge",
        "marker-end": `url(#${markerId})`,
      }));
    }
    edgePaths.replaceChildren(...paths);
  }

  function selectItem(id) {
    state.item = id;
    activeRelation = -1;
    relation.querySelectorAll("button").forEach((control) => control.setAttribute("aria-pressed", "false"));
    updateInspector();
    drawEdges();
    change?.(state);
  }

  function writeDelta(after) {
    if (state.previous === null) {
      delta.hidden = true;
      return;
    }
    delta.hidden = false;
    const previous = visual.views[state.previous];
    const changes = changedItems(visual.items, readings(previous), after);
    const relations = changedRelations(items, previous, visual.views[state.view]);
    changes.linksAdded = relations.added;
    changes.linksRemoved = relations.removed;
    const heading = element("p", "mp-scene-delta-lead", `与「${previous.label}」对照`);
    const list = element("dl", "mp-scene-delta");
    const labels = [
      ["moved", visual.form === "timeline" ? "阶段改变" : "归类改变"],
      ["reread", "解读改变"], ["added", "加入图中"],
      ["removed", "此处未纳入"], ["same", "归类与解读相同"],
      ["linksAdded", "显示关系"], ["linksRemoved", "隐去关系"],
    ];
    for (const [key, label] of labels) {
      if (!changes[key].length) continue;
      const row = element("div", `mp-scene-delta-${key}`);
      row.append(element("dt", "", label), element("dd", "", changes[key].join("、")));
      list.append(row);
    }
    delta.replaceChildren(heading, list);
  }

  function syncLayout(view) {
    const visible = readings(view);
    for (const [id, card] of cards) {
      const entry = visible.get(id);
      card.node.hidden = !entry;
      if (entry) {
        card.reading.textContent = entry.reading;
        card.category.textContent = entry.group;
      } else {
        card.node.remove();
      }
    }
    layout.replaceChildren();
    if (visual.form === "comparison") {
      for (const item of visual.items) {
        if (visible.has(item.id)) layout.append(cards.get(item.id).node);
      }
    } else {
      layout.style.setProperty("--mp-scene-columns", view.groups.length);
      for (const group of view.groups) {
        const lane = element("div", "mp-scene-lane");
        const heading = element("h4", "mp-scene-category-heading", group.label);
        const contents = element("div", "mp-scene-lane-items");
        for (const entry of group.entries) {
          if (cards.has(entry.item)) contents.append(cards.get(entry.item).node);
        }
        lane.append(heading, contents);
        layout.append(lane);
      }
    }
    const absent = visual.items.filter((item) => !visible.has(item.id));
    missing.hidden = absent.length === 0;
    const absentItems = absent.map((item) => {
      const control = button(item.label, "mp-scene-absent-item", () => selectItem(item.id));
      control.dataset.item = item.id;
      return control;
    });
    missing.replaceChildren(element("span", "", "当前视角未列入"), ...absentItems);

    const links = (view.links || []).filter((link) => visible.has(link.from) && visible.has(link.to));
    relation.hidden = links.length === 0;
    relation.replaceChildren(...links.map((link) => {
      const index = view.links.indexOf(link);
      const row = element("li");
      const from = items.get(link.from);
      const to = items.get(link.to);
      const control = button("", "mp-scene-relation", () => {
        const same = activeRelation === index;
        activeRelation = same ? -1 : index;
        relation.querySelectorAll("button").forEach((btn) => btn.setAttribute("aria-pressed", "false"));
        control.setAttribute("aria-pressed", String(!same));
        state.item = link.from;
        updateInspector();
        drawEdges();
        change?.(state);
      });
      control.setAttribute("aria-pressed", "false");
      control.append(element("strong", "", `${from.label} → ${to.label}`), element("span", "", link.label));
      row.append(control);
      return row;
    }));

    updateInspector();
    writeDelta(visible);
  }

  function selectView(index) {
    if (index === state.view) return;
    const positions = cardPositions(cards);
    state.previous = state.view;
    state.view = index;
    activeRelation = -1;
    render();
    const motions = moveCards(cards, positions);
    if (visual.form === "network" && motions.length) Promise.allSettled(motions).then(drawEdges);
    change?.(state);
  }

  function render() {
    const view = visual.views[state.view];
    for (const [index, tab] of tabs.entries()) {
      tab.setAttribute("aria-pressed", String(index === state.view));
    }
    result.textContent = view.result;
    syncLayout(view);
    drawEdges();
  }

  host.append(root);
  render();
  if (visual.form === "network" && typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(() => {
      if (!root.isConnected) observer.disconnect();
      else drawEdges();
    });
    observer.observe(diagram);
  }
  return root;
}
