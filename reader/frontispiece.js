const SVG = "http://www.w3.org/2000/svg";
const WIDTH = 720;
const HEIGHT = 400;
const INK = "#263f3d";
const tones = { ink: INK, teal: "var(--accent, #17655c)", rust: "#a34932", gold: "#89682a", grey: "#68756b" };
let diagramCount = 0;

function html(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function svg(tag, attributes = {}) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function button(className, text, action) {
  const node = html("button", className, text);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

function path(stroke, colour, style) {
  const { brush, d } = stroke;
  const fill = ["body", "solid", "wash"].includes(brush) ? colour : brush === "hatch" ? style.hatch : "none";
  const line = ["solid", "wash"].includes(brush) ? "none" : colour;
  const weight = ["rule", "arrow"].includes(brush) ? 2 : 1.5;
  const node = svg("path", {
    d, fill, stroke: line, "stroke-width": weight, "vector-effect": "non-scaling-stroke",
    "fill-opacity": brush === "body" ? .18 : brush === "wash" ? .10 : 1,
    "stroke-linecap": "round", "stroke-linejoin": "round",
  });
  if (brush === "dash") node.setAttribute("stroke-dasharray", "6 5");
  if (brush === "arrow") node.setAttribute("marker-end", style.arrow);
  return node;
}

function brushes(paper, id) {
  const arrowId = `mp-front-arrow-${id}`;
  const hatchId = `mp-front-hatch-${id}`;
  const defs = svg("defs");
  const marker = svg("marker", {
    id: arrowId, markerWidth: 8, markerHeight: 8, refX: 6, refY: 4,
    orient: "auto", markerUnits: "userSpaceOnUse", viewBox: "0 0 8 8",
  });
  marker.append(svg("path", { d: "M 0 0 L 8 4 L 0 8 Z", fill: INK }));
  const hatch = svg("pattern", { id: hatchId, width: 6, height: 6, patternUnits: "userSpaceOnUse" });
  hatch.append(svg("path", { d: "M 0 6 L 6 0", fill: "none", stroke: "#68756b", opacity: .45 }));
  defs.append(marker, hatch);
  paper.prepend(defs);
  return { arrow: `url(#${arrowId})`, hatch: `url(#${hatchId})` };
}

export function renderFrontispiece(host, art, { parts = [], index = 0, onSelect, onRead, inspect, inline } = {}) {
  if (!art?.frames?.length || art.frames.length !== parts.length) return;
  const serial = ++diagramCount;
  const glyphs = new Map(art.glyphs.map(glyph => [glyph.id, glyph]));
  const objects = new Map();
  const spread = html("section", "mp-frontispiece");
  const figure = html("figure", "mp-front-illustration");
  const plot = svg("svg", {
    viewBox: `0 0 ${WIDTH} ${HEIGHT}`,
    class: "mp-front-paper",
    role: "img",
    "aria-labelledby": `mp-front-description-${serial}`,
  });
  const drawingTitle = svg("title", { id: `mp-front-description-${serial}` });
  drawingTitle.textContent = art.overview;
  const strokes = svg("g", { class: "mp-front-strokes" });
  const actors = svg("g", { class: "mp-front-objects" });
  const pins = svg("g", { class: "mp-front-pins", "aria-hidden": "true" });
  const styles = brushes(plot, serial);
  plot.append(drawingTitle, strokes, actors, pins);
  const legend = html("figcaption", "mp-front-legend");
  legend.append(html("span", "mp-front-label", "全篇示意图"));
  const pinList = html("ol", "mp-front-pin-list");
  legend.append(pinList);
  figure.append(plot, legend);

  const aside = html("aside", "mp-front-reading");
  const readingList = html("ol", "mp-front-steps");
  readingList.setAttribute("aria-label", "全篇研读步骤");
  const annotation = html("p", "mp-front-annotation");
  annotation.setAttribute("aria-live", "polite");
  const currentTitle = html("h2", "mp-front-current");
  const info = html("div", "mp-front-info");
  info.append(currentTitle, annotation);
  const references = html("div", "mp-front-references");
  if (inspect) info.append(references);
  const read = button("mp-front-read", "阅读这一节 →", () => onRead?.(current));
  if (!onRead) read.hidden = true;
  let current = Math.min(Math.max(0, Number.isInteger(index) ? index : 0), parts.length - 1);

  const controls = parts.map((part, i) => {
    const item = html("li");
    const select = button("mp-front-step", "", () => selectFrame(i));
    select.append(html("span", "mp-front-step-number", String(i + 1)), html("span", "", part.title));
    select.addEventListener("keydown", (event) => {
      const next = { ArrowDown: (i + 1) % parts.length, ArrowUp: (i + parts.length - 1) % parts.length,
        Home: 0, End: parts.length - 1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      controls[next].focus();
      selectFrame(next);
    });
    item.append(select);
    readingList.append(item);
    return select;
  });
  const compare=button("mp-front-ref","",()=>selectFrame(current===index?index-1:index));
  if(inline){
    spread.classList.add("mp-inline-art");
    aside.append(inline);
    legend.append(annotation);
    if(index>0) legend.append(compare);
    spread.append(aside,figure);
  }else{
    aside.append(info, readingList, read);
    spread.append(figure, aside);
  }
  host.append(spread);

  function drawActors(marks, animate) {
    const visible = new Set(marks.map(mark => mark.id));
    for (const [id, group] of objects) {
      if (!visible.has(id)) group.style.opacity = 0;
    }
    let next = actors.firstElementChild;
    for (const mark of marks) {
      let group = objects.get(mark.id);
      if (!group) {
        group = svg("g", { class: "mp-front-actor" });
        group.style.opacity = 0;
        for (const shape of glyphs.get(mark.glyph).shapes) group.append(path(shape, "currentColor", styles));
        objects.set(mark.id, group);
        actors.append(group);
      }
      if (group !== next) actors.insertBefore(group, next);
      next = group.nextElementSibling;
      group.style.transform = `translate(${mark.x}px, ${mark.y}px) scale(${mark.w / 100}, ${mark.h / 100})`;
      group.style.color = tones[mark.tone] || INK;
      if (animate && group.style.opacity === "0") {
        requestAnimationFrame(() => { if (art.frames[current].objects.some(row => row.id === mark.id)) group.style.opacity = 1; });
      } else {
        group.style.opacity = 1;
      }
    }
  }

  function draw(animate = false) {
    const frame = art.frames[current];
    strokes.replaceChildren(...frame.strokes.map(stroke => path(stroke, tones[stroke.tone] || INK, styles)));
    drawActors(frame.objects, animate);
    const markers = frame.pins.map(({ x, y }, i) => {
      const dot = svg("g", { class: "mp-front-marker", transform: `translate(${x} ${y})` });
      dot.append(svg("circle", { cx: 0, cy: 0, r: 13 }));
      const number = svg("text", { x: 0, y: 0, "dominant-baseline": "central", "text-anchor": "middle" });
      number.textContent = String(i + 1);
      dot.append(number);
      return dot;
    });
    pins.replaceChildren(...markers);
    if (animate && !matchMedia("(prefers-reduced-motion: reduce)").matches) {
      for (const layer of [strokes, pins]) {
        layer.getAnimations().forEach(a => a.cancel());
        layer.animate([{ opacity: .28 }, { opacity: 1 }], { duration: 300, easing: "ease-out" });
      }
    }
    pinList.replaceChildren(...frame.pins.map(pin => html("li", "", pin.label)));
    currentTitle.textContent = parts[current].title;
    annotation.textContent = (inline&&current!==index?"前图　":"")+frame.caption;
    compare.textContent=current===index?"← 和前一节的图比较":"回到本节的图 →";
    if (inspect) {
      references.replaceChildren(...frame.refs.map((ref, i) =>
        button("mp-front-ref", frame.refs.length === 1 ? "核对图注依据 ↗" : `图注依据 ${i + 1} ↗`, () => inspect(ref))));
    }
    for (const [i, control] of controls.entries()) {
      if (i === current) control.setAttribute("aria-current", "step");
      else control.removeAttribute("aria-current");
    }
    read.setAttribute("aria-label", `阅读这一节 · ${parts[current].title}`);
  }

  function selectFrame(next) {
    if (next === current) return;
    current = next;
    draw(true);
    onSelect?.(next);
  }

  draw();
  return spread;
}
