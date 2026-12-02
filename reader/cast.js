import {button} from "./plates.js";

const WIDTH = 560;
const HEIGHT = 218;
const FLOOR = 181;
const CM = 3.65;
const EXTERNAL = {x: WIDTH * .86, y: 27};
const strokes = {
  nest: {color: "#166d66", lift: 23, shift: -6, dash: []},
  body: {color: "#a4482d", lift: 73, shift: 0, dash: [7, 4]},
  tongue: {color: "#4b6194", lift: 83, shift: 6, dash: [2, 5]},
};

function element(tag, cls, label) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (label) node.textContent = label;
  return node;
}

function curve(ctx, style, from, to, emphasis, external = false) {
  const x1 = from.x + style.shift;
  const x2 = to.x + (external ? 0 : style.shift);
  const span = x2 - x1;
  const lift = external ? to.y + 1 : Math.max(12, Math.min(from.y, to.y) - style.lift);
  ctx.globalAlpha = emphasis ? 1 : .52;
  ctx.strokeStyle = ctx.fillStyle = style.color;
  ctx.lineWidth = emphasis ? 2.6 : 1.8;
  ctx.setLineDash(external ? [8, 4, 2, 4] : style.dash);
  ctx.beginPath();
  ctx.moveTo(x1, from.y);
  ctx.bezierCurveTo(x1 + span * .15, lift, x2 - span * .15, lift, x2, to.y);
  ctx.stroke();
  ctx.setLineDash([]);
  for (const [x, y] of [[x1, from.y], [x2, to.y]]) {
    ctx.beginPath();
    ctx.arc(x, y, emphasis ? 3 : 2.4, 0, 2 * Math.PI);
    ctx.fill();
  }
  ctx.globalAlpha = 1;
}

function bellLabel(id) { return id + " 号"; }
function size(bell) { return bell.height.toFixed(1) + " cm"; }

export function drawCast(body, {work, openPage, plain}) {
  const {bells, layers, conflict, refs} = work.lab;
  const positions = new Map(bells.map((bell, i) => [bell.id, {
    x: WIDTH * (i + .5) / bells.length,
    y: FLOOR - bell.height * CM
  }]));
  const active = new Set(layers.map(layer => layer.id));
  let selected = work.lab.focus;
  let variant = conflict.variants[0];

  const shell = element("section", "cast");
  shell.dataset.plain = Boolean(plain);
  shell.style.setProperty("--cast-height", HEIGHT + "px");
  shell.style.setProperty("--cast-floor", FLOOR + "px");
  shell.style.setProperty("--cast-cm", CM + "px");
  shell.style.setProperty("--cast-count", bells.length);

  const toolbar = element("div", "cast-controls");
  toolbar.setAttribute("role", "group");
  toolbar.setAttribute("aria-label", "要叠看的配对关系");
  const switches = layers.map(layer => {
    const control = button(layer.label, () => {
      active.has(layer.id) ? active.delete(layer.id) : active.add(layer.id);
      update();
    }, "cast-layer");
    control.dataset.layer = layer.id;
    control.title = layer.note;
    toolbar.append(control);
    return {layer, control};
  });

  const chart = element("div", "cast-chart");
  const axis = element("div", "cast-axis");
  axis.setAttribute("aria-hidden", "true");
  for (const tick of [0, 10, 20, 30]) {
    const label = element("span", "", tick.toString());
    label.style.top = FLOOR - tick * CM + "px";
    axis.append(label);
  }
  axis.append(element("small", "", "cm"));

  const stage = element("div", "cast-stage");
  const marker = element("span", "cast-external", conflict.label);
  marker.setAttribute("aria-hidden", "true");
  marker.style.left = EXTERNAL.x / WIDTH * 100 + "%";
  const canvas = element("canvas", "cast-lines");
  canvas.setAttribute("aria-hidden", "true");
  canvas.width = WIDTH * 2;
  canvas.height = HEIGHT * 2;
  const ctx = plain ? null : canvas.getContext("2d");
  ctx?.scale(2, 2);

  const objects = element("div", "cast-bells");
  objects.setAttribute("role", "group");
  objects.setAttribute("aria-label", "选择松帆铜铎");
  const picks = bells.map(bell => {
    const pick = button("", () => {
      selected = bell.id;
      update();
    }, "cast-object");
    pick.dataset.bell = bell.id;
    pick.style.setProperty("--bell-height", bell.height * CM + "px");
    pick.toggleAttribute("data-fragment", Boolean(bell.condition));
    pick.setAttribute("aria-label", [bellLabel(bell.id), size(bell), bell.type, bell.condition].filter(Boolean).join("，"));
    const glyph = element("span", "cast-riser");
    glyph.setAttribute("aria-hidden", "true");
    glyph.append(element("span", "cast-loop"), element("span", "cast-silhouette"));
    pick.append(glyph, element("span", "cast-size", bell.height.toFixed(1)),
      element("strong", "cast-id", bellLabel(bell.id)));
    objects.append(pick);
    return {bell, pick};
  });
  stage.append(objects);
  if (ctx) stage.prepend(canvas, marker);
  chart.append(axis, stage);

  const readout = element("div", "cast-readout");
  readout.setAttribute("aria-live", "polite");
  const legend = element("ul", "cast-pairs");
  legend.setAttribute("aria-label", "已开启配对的文字记录");

  const dispute = element("details", "cast-dispute");
  const disclosure = element("summary", "", "核查" + conflict.label + "的器号");
  const choices = element("div", "cast-variants");
  choices.setAttribute("role", "group");
  choices.setAttribute("aria-label", conflict.label + "的记载写法");
  const output = element("p", "cast-variant-text");
  output.setAttribute("aria-live", "polite");
  const coverage = element("div", "cast-coverage");
  coverage.setAttribute("aria-live", "polite");
  const external = layers.find(l=>l.id==="body").external;
  const partners = new Set(external.flatMap(e=>e.bells));
  const source = button("定位原文 ↗", () => {
    const ref = refs.find(ref => ref.use === variant.ref);
    openPage(ref.p, ref.q);
  }, "link cast-source");
  const variantButtons = conflict.variants.map(option => {
    const select = button(option.label, () => {
      variant = option;
      active.add("body");
      update();
    });
    choices.append(select);
    return {option, select};
  });
  dispute.append(disclosure, element("p", "cast-variant-text", conflict.intro), choices,
    output, source, coverage, element("p", "cast-pending", conflict.pending));
  dispute.addEventListener("toggle", () => {
    if (dispute.open) active.add("body");
    update();
  });

  function listed(layer, bell) {
    const siblings = layer.pairs.filter(pair => pair.includes(bell))
      .map(pair => bellLabel(pair.find(id => id !== bell)));
    const external = layer.external?.filter(other => other.bells.includes(bell)).map(other => other.label);
    siblings.push(...(external || []));
    if (layer.id === "body" && dispute.open && variant.bell === bell) siblings.push(conflict.label + "（器号待核）");
    return siblings;
  }

  function update() {
    const shown = layers.filter(layer => active.has(layer.id));
    for (const {layer, control} of switches) control.setAttribute("aria-pressed", active.has(layer.id));
    for (const {bell, pick} of picks) pick.setAttribute("aria-pressed", bell.id === selected);
    for (const {option, select} of variantButtons) select.setAttribute("aria-pressed", option === variant);
    output.textContent = variant.detail;
    const connected = new Set([...partners,variant.bell]);
    const count = element("strong", "", connected.size + " / " + bells.length + " 件");
    const ids = [...connected].sort((a,b)=>a-b).join("、");
    coverage.replaceChildren("有异地铎身同模记录的松帆铎　",count,
      element("p","",ids + " 号。" + (partners.has(variant.bell) ?
        bellLabel(variant.bell) + " 本来就有异地同模器。" : "这条记录增加了一件有异地联系的铎。") +
        "只替换这处器号，松帆与荒神谷的联系始终可见。"));
    const on = bells.find(bell => bell.id === selected);
    const facts = element("div", "cast-facts");
    for (const layer of shown) {
      const names = listed(layer, selected);
      const line = element("span", "cast-fact");
      line.dataset.layer = layer.id;
      line.append(element("b", "", layer.label), document.createTextNode(" " + (names.join("、") || layer.empty)));
      facts.append(line);
    }
    if (!shown.length) facts.append(element("span", "cast-dim", "选择一种配对，也可同时叠看。"));
    readout.replaceChildren(element("strong", "", bellLabel(on.id)),
      element("small", "", [size(on), on.type + " 型", on.condition].filter(Boolean).join(" · ")), facts);

    legend.replaceChildren(...shown.map(layer => {
      const pairs = layer.pairs.map(ids => ids.map(bellLabel).join("与"));
      for (const pair of layer.external || []) pairs.push(pair.bells.map(bellLabel).join("、") + "与" + pair.label);
      if (layer.id === "body" && dispute.open) pairs.push(bellLabel(variant.bell) + "与" + conflict.label + "（器号待核）");
      return element("li", "", layer.label + " · " + pairs.join("、") + "。" + layer.note);
    }));
    if (!ctx) return;
    ctx.clearRect(0, 0, WIDTH, HEIGHT);
    ctx.lineCap = "round";
    for (const emphasize of [false, true]) {
      for (const layer of shown) {
        for (const pair of layer.pairs) {
          if (pair.includes(selected) === emphasize) {
            curve(ctx, strokes[layer.id], positions.get(pair[0]), positions.get(pair[1]), emphasize);
          }
        }
      }
    }
    marker.hidden = !dispute.open || !active.has("body");
    if (!marker.hidden) curve(ctx, strokes.body, positions.get(variant.bell), EXTERNAL, true, true);
  }

  shell.append(toolbar, chart, readout, legend, dispute);
  body.append(shell);
  update();
}
