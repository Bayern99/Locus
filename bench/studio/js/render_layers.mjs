// Render real exhibits with a tiny DOM shim and report the provenance layer each node shows.
// Run: node bench/studio/js/render_layers.mjs <path to reader/exhibits.js>
class Node {
  constructor(tag) {
    this.tagName = String(tag).toUpperCase();
    this.children = [];
    this.dataset = {};
    this.style = {};
    this.attributes = {};
    this.className = "";
    this.textContent = "";
    this.parentNode = null;
    const cls = new Set();
    this.classList = {
      add: (...c) => c.forEach((x) => cls.add(x)),
      remove: (...c) => c.forEach((x) => cls.delete(x)),
      toggle: (c, on) => ((on ?? !cls.has(c)) ? cls.add(c) : cls.delete(c)),
      contains: (c) => cls.has(c),
    };
  }
  append(...xs) {
    for (const x of xs) {
      if (x == null || x === false) continue;
      const n = typeof x === "object" ? x : Object.assign(new Node("#text"), { textContent: String(x) });
      n.parentNode = this;
      this.children.push(n);
    }
  }
  prepend(...xs) { const before = this.children; this.children = []; this.append(...xs); this.children.push(...before); }
  replaceChildren(...xs) { this.children = []; this.append(...xs); }
  appendChild(x) { this.append(x); return x; }
  remove() { if (this.parentNode) this.parentNode.children = this.parentNode.children.filter((c) => c !== this); }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return this.attributes[k] ?? null; }
  removeAttribute(k) { delete this.attributes[k]; }
  addEventListener() {}
  removeEventListener() {}
  querySelector() { return null; }
  querySelectorAll() { return []; }
  get childElementCount() { return this.children.length; }
  get isConnected() { return true; }
  focus() {}
  scrollIntoView() {}
  getBoundingClientRect() { return { width: 0, height: 0, top: 0, left: 0 }; }
}
globalThis.document = {
  createElement: (t) => new Node(t),
  createElementNS: (_, t) => new Node(t),
  createTextNode: (t) => Object.assign(new Node("#text"), { textContent: String(t) }),
  body: new Node("body"),
  documentElement: new Node("html"),
  activeElement: null,
};
globalThis.window = globalThis;
globalThis.CustomEvent = class { constructor(n, o) { this.type = n; this.detail = o?.detail; } };
globalThis.requestAnimationFrame = (f) => f();
globalThis.ResizeObserver = class { observe() {} disconnect() {} };
globalThis.IntersectionObserver = class { observe() {} disconnect() {} };

const target = process.argv[2];
const { renderExhibit } = await import(new URL("file://" + target));

const refs = { s1: { kind: "source", locator: "PDF p. 1" }, n1: { kind: "note", locator: "精读" },
               r1: { kind: "note", layer: "reader", locator: "读者分析" } };
const resolver = { resolveRef: (t) => (refs[t] ? { ref: refs[t], refId: t } : null), resolveFigure: () => null };

function layers(root) {
  const out = [];
  const walk = (n) => { if (n.dataset?.epistemic) out.push(n.dataset.epistemic); n.children?.forEach(walk); };
  walk(root);
  return out;
}

const results = {};
const swap = renderExhibit(new Node("div"), {
  kind: "assemblage_swap", title: "t",
  data: { anchor: { label: "锚点", detail: "d", ref: "r1" },
          contexts: [{ id: "c1", label: "语境", neighbors: [{ id: "x", label: "邻", ref: "r1", epistemicKind: "reader" }],
                       shiftedReading: "s", refs: [] }] },
}, { resolver });
results.assemblageAnchorReader = layers(swap);

const neg = renderExhibit(new Node("div"), {
  kind: "negative_space_plate", title: "t",
  data: { lines: [{ id: "l1", text: "甲 {{g1}} 乙",
                    gaps: [{ id: "g1", placeholder: "□", reveal: "显", ref: "r1", epistemicKind: "reader", note: "" }] }],
          states: [{ label: "未显", revealedGapIds: [], caption: "" }] },
}, { resolver });
results.negativeGapReader = layers(neg);

const swapSource = renderExhibit(new Node("div"), {
  kind: "assemblage_swap", title: "t",
  data: { anchor: { label: "锚点", detail: "d", ref: "s1" }, contexts: [] },
}, { resolver });
results.assemblageAnchorSource = layers(swapSource);

console.log(JSON.stringify(results));
