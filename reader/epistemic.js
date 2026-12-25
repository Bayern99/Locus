// Silent 6-layer epistemology, Near-Zoom Provenance Drawer, and cross-work reference resolution.

export const EPISTEMIC_LAYERS = {
  source: { label: "原文与原版图", short: "原文", color: "#1f5c4d", desc: "原件文本层或印页原图" },
  note: { label: "精读笔记与转述", short: "精读", color: "#53665b", desc: "细读阶段整理的译注与摘要" },
  author: { label: "作者主张", short: "作者", color: "#17655c", desc: "作者在作品中直接提出的论点" },
  editor: { label: "编读推论", short: "编读", color: "#9a6d28", desc: "本次研读对材料的组织与推演" },
  reader: { label: "读者个人判断", short: "读者", color: "#564c82", desc: "读者留下的笔记、反驳与追查" },
  hypothesis: { label: "假想情境", short: "假想", color: "#99402b", desc: "用于区分可能性的假想或反事实推演" },
};

const REF_KIND_TO_LAYER = {
  source: "source",
  note: "note",
  map: "note",
  chapter: "note",
  synthesis: "note",
  contradictions: "note",
  atlas: "editor",
  author: "author",
  editor: "editor",
  reader: "reader",
  hypothesis: "hypothesis",
};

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

export function normalizeLayer(kind) {
  if (!kind) return "editor";
  if (Object.hasOwn(EPISTEMIC_LAYERS, kind)) return kind;
  return REF_KIND_TO_LAYER[kind] || "editor";
}

/**
 * The layer a claim may display, given the references it cites. Generated content can name a
 * layer, but it can never raise its own standing: "source" needs a cited source passage, and a
 * claim resting only on the reader's own analysis shows as the reader's.
 */
export function claimedLayer(claimed, refs = [], resolver = null) {
  const layer = normalizeLayer(claimed);
  if (!resolver?.resolveRef) return layer;
  const tokens = (Array.isArray(refs) ? refs : [refs]).filter((r) => typeof r === "string" && r);
  const rows = tokens.map((r) => resolver.resolveRef(r)?.ref).filter(Boolean);
  const kinds = rows.map((r) => r.layer || normalizeLayer(r.kind));
  if (layer === "source" && !kinds.includes("source")) return kinds.find((k) => k !== "reader") || (kinds.length ? "reader" : "editor");
  if (["source", "note", "author"].includes(layer) && kinds.length && kinds.every((k) => k === "reader")) return "reader";
  return layer;
}

export function applyEpistemicLayer(node, kind, customLabel = "") {
  const layer = normalizeLayer(kind);
  const info = EPISTEMIC_LAYERS[layer];
  node.classList.add("ep-layer-host");
  node.dataset.epistemic = layer;
  if (!node.querySelector(":scope > .ep-layer-tag")) {
    node.prepend(el("span", "ep-layer-tag", customLabel || info.label));
  }
  return node;
}

export function renderEpistemicLegend() {
  return el(
    "aside",
    "ep-xray-legend",
    el("strong", "", "六层出处透视："),
    ...Object.entries(EPISTEMIC_LAYERS).map(([key, meta]) =>
      el(
        "span",
        "ep-xray-legend-item",
        (() => {
          const dot = el("span", "ep-xray-swatch");
          dot.style.background = meta.color;
          return dot;
        })(),
        el("span", "", `${meta.short}（${meta.desc}）`),
      ),
    ),
  );
}

export function createReferenceResolver(folio = null, books = null) {
  const bookMap = new Map();
  if (folio?.id) bookMap.set(folio.id, folio);
  if (books && typeof books === "object") {
    for (const [wid, b] of Object.entries(books)) {
      if (b) bookMap.set(wid, b);
    }
  }

  function resolveRef(token) {
    if (!token || typeof token !== "string") return null;
    if (folio?.references?.[token]) {
      return { workId: folio.id || "", book: folio, refId: token, ref: folio.references[token] };
    }
    const colon = token.indexOf(":");
    if (colon > 0) {
      const workId = token.slice(0, colon);
      const refId = token.slice(colon + 1);
      const book = bookMap.get(workId);
      if (book?.references?.[refId]) {
        return { workId, book, refId, ref: book.references[refId], crossRef: token };
      }
    }
    for (const [workId, book] of bookMap) {
      if (book?.references?.[token]) {
        return { workId, book, refId: token, ref: book.references[token] };
      }
    }
    return null;
  }

  function resolveFigure(token) {
    if (!token || typeof token !== "string") return null;
    if (folio?.figures?.[token]) {
      return { workId: folio.id || "", book: folio, figId: token, figure: folio.figures[token] };
    }
    const colon = token.indexOf(":");
    if (colon > 0) {
      const workId = token.slice(0, colon);
      const figId = token.slice(colon + 1);
      const book = bookMap.get(workId);
      if (book?.figures?.[figId]) {
        return { workId, book, figId, figure: book.figures[figId], crossFig: token };
      }
    }
    for (const [workId, book] of bookMap) {
      if (book?.figures?.[token]) {
        return { workId, book, figId: token, figure: book.figures[token] };
      }
    }
    return null;
  }

  function pairedRefs(resolved) {
    if (!resolved?.book?.references || !resolved.ref) return [];
    const { ref, refId, book, workId } = resolved;
    const sids = new Set(ref.sectionIds || []);
    const targetKind = ref.kind === "source" ? "note" : ref.kind === "note" ? "source" : null;
    if (!targetKind) return [];
    const hits = [];
    for (const [id, row] of Object.entries(book.references)) {
      if (id === refId || row.kind !== targetKind) continue;
      const samePage = ref.page && row.page && ref.page === row.page;
      const sameSection = (row.sectionIds || []).some((sid) => sids.has(sid));
      if (samePage || sameSection) {
        hits.push({ workId, refId: id, ref: row, token: workId && workId !== folio?.id ? `${workId}:${id}` : id });
      }
      if (hits.length >= 2) break;
    }
    return hits;
  }

  function matchingFigures(resolved) {
    if (!resolved?.book?.figures || !resolved.ref) return [];
    const { ref, book, workId } = resolved;
    const sids = new Set(ref.sectionIds || []);
    const out = [];
    for (const [fid, fig] of Object.entries(book.figures)) {
      if ((ref.page && fig.page === ref.page) || (fig.sectionIds || []).some((sid) => sids.has(sid))) {
        out.push({ workId, figId: fid, figure: fig, token: workId && workId !== folio?.id ? `${workId}:${fid}` : fid });
      }
      if (out.length >= 2) break;
    }
    return out;
  }

  return { resolveRef, resolveFigure, pairedRefs, matchingFigures, bookMap };
}

export function renderBoundaryNote(note, resolver, onInspect) {
  if (!note) return null;
  const text = typeof note === "string" ? note : note.text || "";
  const refs = typeof note === "object" && Array.isArray(note.refs) ? note.refs : [];
  if (!text.trim() && !refs.length) return null;
  const aside = el(
    "aside",
    "ep-boundary",
    el("div", "ep-boundary-head", typeof note === "object" && note.title ? note.title : "材料边界"),
    text ? el("p", "", text) : null,
  );
  applyEpistemicLayer(aside, "editor", "材料边界 · 编读说明");
  if (refs.length && onInspect) {
    const strip = el("div", "ed-refs");
    for (const r of [...new Set(refs)]) {
      const res = resolver?.resolveRef?.(r);
      const label = res?.ref?.locator || r;
      strip.append(btn(label + " ↗", () => onInspect(r, text), "ed-cite"));
    }
    aside.append(strip);
  }
  return aside;
}

export function renderGeneratedAsset(asset, { scope = "work", ident = "", resolver, onInspect } = {}) {
  if (!asset) return null;
  const figure = el("figure", "ep-ai-figure");
  figure.dataset.assetProvenance = asset.provenance || "generated-illustration";
  applyEpistemicLayer(figure, "hypothesis", "AI 示意插图 · 非史料依据");

  figure.append(el("span", "ep-ai-badge", "AI 示意插图 · 非史料依据"));

  if (asset.assetName || asset.url) {
    const img = el("img");
    img.loading = "lazy";
    img.decoding = "async";
    img.alt = asset.caption || "AI 示意插图";
    img.src =
      asset.url ||
      `/api/studio/asset?${new URLSearchParams({ scope, id: ident, file: asset.assetName })}`;
    img.addEventListener("error", () => {
      img.hidden = true;
    });
    figure.append(img);
  }

  const cap = el("figcaption", "", asset.caption || asset.promptSummary || "");
  if (Array.isArray(asset.refs) && asset.refs.length && onInspect) {
    const refs = el("div", "ed-refs");
    for (const r of [...new Set(asset.refs)]) {
      const label = resolver?.resolveRef?.(r)?.ref?.locator || r;
      refs.append(btn(label + " ↗", () => onInspect(r), "ed-cite"));
    }
    cap.append(refs);
  }
  figure.append(cap);
  return figure;
}

function quoteMatcher(excerpt) {
  const tokens = typeof excerpt === "string" && excerpt.trim() ? excerpt.trim().slice(0, 1200).split(/\s+/) : [];
  if (!tokens.length) return null;
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  try {
    return new RegExp(tokens.map(esc).join("\\s+"), "iu");
  } catch {
    return null;
  }
}

function appendHighlighted(target, text, matcher) {
  const match = matcher?.exec(text);
  if (!match) {
    target.append(text);
    return;
  }
  target.append(text.slice(0, match.index), el("mark", "", match[0]), text.slice(match.index + match[0].length));
}

function renderSafeText(raw, excerpt) {
  const box = el("div", "ep-drawer-passage");
  const matcher = quoteMatcher(excerpt);
  for (const para of String(raw || "").split(/\n{2,}/)) {
    const trimmed = para.trim();
    if (!trimmed) continue;
    const p = el("p");
    appendHighlighted(p, trimmed, matcher);
    box.append(p);
  }
  return box;
}

function renderPlateBlock(figureRow, figId, { onOpenDeskFigure, onAsk } = {}) {
  if (!figureRow?.url) return null;
  const wrap = el("div", "ep-plate-viewer");
  const stage = el("div", "ep-plate-stage");
  const img = el("img");
  img.src = figureRow.url;
  img.alt = figureRow.text || figureRow.locator || "原书图版";
  img.decoding = "async";

  const validBox =
    Array.isArray(figureRow.box) &&
    figureRow.box.length === 4 &&
    figureRow.box.every(Number.isFinite) &&
    figureRow.box[2] > 0 &&
    figureRow.box[3] > 0;

  let cropped = validBox;
  let zoom = 1;

  const holder = el("div", cropped ? "ep-plate-crop" : "ep-plate-full", img);
  stage.append(holder);

  function syncLayout() {
    if (cropped && validBox) {
      const [x, y, w, h] = figureRow.box;
      holder.className = "ep-plate-crop";
      holder.style.width = `${100 * zoom}%`;
      holder.style.aspectRatio = img.naturalWidth && img.naturalHeight
        ? `${img.naturalWidth * w} / ${img.naturalHeight * h}`
        : `${w} / ${h}`;
      Object.assign(img.style, {
        width: `${100 / w}%`,
        height: `${100 / h}%`,
        left: `${(-100 * x) / w}%`,
        top: `${(-100 * y) / h}%`,
      });
    } else {
      holder.className = "ep-plate-full";
      holder.style.aspectRatio = "";
      holder.style.width = `${100 * zoom}%`;
      img.removeAttribute("style");
    }
  }

  img.addEventListener("load", syncLayout);
  syncLayout();

  const zoomButtons = [1, 1.5, 2].map((level) => {
    const b = btn(`${level}×`, () => {
      zoom = level;
      zoomButtons.forEach((x, idx) => x.setAttribute("aria-pressed", String([1, 1.5, 2][idx] === zoom)));
      syncLayout();
    });
    b.setAttribute("aria-pressed", String(level === 1));
    return b;
  });

  const controls = el("div", "ep-plate-controls", el("div", "ep-plate-zoom", ...zoomButtons));
  if (validBox) {
    const modeBtn = btn("看同版整页", () => {
      cropped = !cropped;
      modeBtn.textContent = cropped ? "看同版整页" : "回看裁剪局部";
      syncLayout();
    }, "ep-drawer-btn");
    controls.append(modeBtn);
  }
  if (onOpenDeskFigure && figId) {
    controls.append(btn("在图版目录查看 ↗", () => onOpenDeskFigure(figId), "ep-drawer-btn"));
  }
  if (onAsk && figId) {
    controls.append(btn("从这幅图插问", () => onAsk({ figure: figId }), "ep-drawer-btn"));
  }

  wrap.append(
    stage,
    figureRow.text ? el("p", "ed-caption", `${figureRow.locator ? figureRow.locator + " · " : ""}${figureRow.text}`) : null,
    controls,
  );
  return wrap;
}

export function createProvenanceDrawer({
  folio = null,
  books = null,
  desk = null,
  onAsk = null,
  bookmarks = null,
  pin = null,
  recordsFor = null,
  revisit = null,
} = {}) {
  const resolver = createReferenceResolver(folio, books);
  const dialog = el("dialog", "ep-drawer");
  dialog.setAttribute("aria-label", "近景出处抽屉");
  const head = el("header", "ep-drawer-head");
  const body = el("div", "ep-drawer-body");
  const foot = el("footer", "ep-drawer-foot");
  dialog.append(head, body, foot);
  document.body.append(dialog);

  let opener = null;
  dialog.addEventListener("close", () => {
    if (opener?.isConnected && document.activeElement === document.body) {
      opener.focus({ preventScroll: true });
    }
    opener = null;
  });

  function close() {
    if (dialog.open) dialog.close();
  }

  function show() {
    if (!dialog.open) {
      opener = document.activeElement;
      dialog.showModal();
    }
  }

  function destroy() {
    close();
    dialog.remove();
  }

  function inspect(refToken, excerpt = "", meta = {}) {
    const resolved = resolver.resolveRef(refToken);
    if (!resolved) {
      desk?.inspect?.(refToken, excerpt);
      return;
    }
    const { workId, book, refId, ref } = resolved;
    // The drawer shows what the cited passage really is; callers cannot relabel it.
    const layer = ref.layer || normalizeLayer(ref.kind);
    const layerInfo = EPISTEMIC_LAYERS[layer];
    const badge = el("span", "ep-badge", layerInfo.label);
    badge.dataset.layer = layer;

    head.replaceChildren(
      el(
        "div",
        "",
        el("div", "ep-drawer-kicker", badge, el("span", "ep-drawer-locator", ref.locator || refId)),
        el("h2", "", book?.title || "出处详情"),
      ),
      btn("关闭", close, "ep-drawer-close"),
    );

    const sections = [];
    if (excerpt && excerpt.trim()) {
      sections.push(el("blockquote", "ep-drawer-quote", excerpt));
    }

    sections.push(
      el(
        "section",
        "",
        el("h3", "", `${layerInfo.short}原文 / 档案段落`),
        renderSafeText(ref.text || ref.quote || "", excerpt || ref.quote || ""),
      ),
    );

    const paired = resolver.pairedRefs(resolved);
    if (paired.length) {
      sections.push(
        el(
          "section",
          "ep-drawer-section",
          el("h3", "", ref.kind === "source" ? "对应的精读笔记" : "对应的原件文本"),
          ...paired.map((p) =>
            el(
              "div",
              "",
              el("div", "ep-drawer-locator", p.ref.locator || p.refId),
              renderSafeText((p.ref.text || "").slice(0, 600) + ((p.ref.text || "").length > 600 ? "…" : ""), ""),
              btn("打开这一段 →", () => inspect(p.token, "", meta), "ed-cite"),
            ),
          ),
        ),
      );
    }

    const explicitFig = meta.figureId ? resolver.resolveFigure(meta.figureId) : null;
    const figs = explicitFig ? [explicitFig] : resolver.matchingFigures(resolved);
    if (figs.length) {
      sections.push(
        el(
          "section",
          "ep-drawer-section",
          el("h3", "", "原书图版"),
          ...figs.map((item) =>
            renderPlateBlock(item.figure, item.figId, {
              onOpenDeskFigure: desk && item.workId === folio?.id ? (fid) => { close(); desk.figure(fid); } : null,
              onAsk: onAsk ? (extra) => { close(); onAsk({ ref: refToken, workId, partIndex: meta.partIndex, ...extra }); } : null,
            }),
          ),
        ),
      );
    } else if (ref.imageUrl) {
      sections.push(
        el(
          "section",
          "ep-drawer-section",
          el("h3", "", "同版原页图像"),
          renderPlateBlock({ url: ref.imageUrl, locator: ref.locator, text: ref.locator }),
        ),
      );
    }

    const personal = book?.id === folio?.id ? recordsFor?.(refId) : null;
    if (personal?.length) {
      sections.push(
        el(
          "section",
          "ep-drawer-section",
          el("h3", "", "你记录过的判断"),
          el("p", "", personal[0].thought || ""),
          revisit ? btn("在「我的思路」中回看 ↗", () => { close(); revisit(refId); }, "ep-drawer-btn") : null,
        ),
      );
    }

    body.replaceChildren(...sections.filter(Boolean));

    const footLeft = el("div", "ed-actions");
    if (pin && bookmarks && book?.id === folio?.id) {
      const label = () => (bookmarks().includes(refId) ? "移出我的对读" : "加入我的对读");
      const pinBtn = btn(label(), () => {
        if (!pin(refId)) {
          pinBtn.textContent = "最多保存四处对读";
          return;
        }
        pinBtn.textContent = label();
      }, "ep-drawer-btn");
      footLeft.append(pinBtn);
    }
    if (desk && book?.id === folio?.id) {
      footLeft.append(
        btn("完整资料库定位 ↗", () => {
          close();
          desk.inspect(refId, excerpt);
        }, "ep-drawer-btn"),
      );
    }

    const askBtn = onAsk
      ? btn("从这里插问", () => {
          close();
          onAsk({
            ref: refToken,
            excerpt: excerpt || ref.quote || (ref.text || "").slice(0, 180),
            workId,
            partIndex: meta.partIndex,
          });
        }, "ep-drawer-ask")
      : null;

    foot.replaceChildren(footLeft, askBtn);
    show();
  }

  function openFigure(figToken, meta = {}) {
    const resolved = resolver.resolveFigure(figToken);
    if (!resolved) {
      desk?.figure?.(figToken);
      return;
    }
    const { workId, book, figId, figure } = resolved;
    const badge = el("span", "ep-badge", EPISTEMIC_LAYERS.source.label);
    badge.dataset.layer = "source";

    head.replaceChildren(
      el(
        "div",
        "",
        el("div", "ep-drawer-kicker", badge, el("span", "ep-drawer-locator", figure.locator || figId)),
        el("h2", "", book?.title || "原书图版"),
      ),
      btn("关闭", close, "ep-drawer-close"),
    );

    const block = renderPlateBlock(figure, figId, {
      onOpenDeskFigure: desk && workId === folio?.id ? (fid) => { close(); desk.figure(fid); } : null,
    });
    body.replaceChildren(block || el("p", "ed-caption", "此图版当前仅保存题注定位，未附图像文件。"));

    const footLeft = el("div", "ed-actions");
    if (desk && workId === folio?.id) {
      footLeft.append(btn("在图版目录查看 ↗", () => { close(); desk.figure(figId); }, "ep-drawer-btn"));
    }
    const askBtn = onAsk
      ? btn("从这幅图插问", () => {
          close();
          onAsk({
            figure: figToken,
            ref: meta.ref || "",
            excerpt: figure.text || figure.locator || "",
            workId,
            partIndex: meta.partIndex,
          });
        }, "ep-drawer-ask")
      : null;
    foot.replaceChildren(footLeft, askBtn);
    show();
  }

  return { inspect, openFigure, close, destroy, resolver };
}
