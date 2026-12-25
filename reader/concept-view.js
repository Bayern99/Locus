// Concept Cross-Work Theatre (/studio?concept=<slug>)
import {
  applyEpistemicLayer,
  renderBoundaryNote,
  renderEpistemicLegend,
  renderGeneratedAsset,
} from "./epistemic.js";
import { renderExhibit } from "./exhibits.js";
import { loadProbes, renderPartProbes } from "./interject.js";
import {
  renderMacroLandscape,
  renderRevisionDiff,
  renderRivalSwitcher,
  renderSemanticZoomBar,
  resolveLandscapePlacement,
} from "./landscape.js";

const SHIFT_OP_LABELS = {
  anchor: "锚定",
  split: "拆分",
  narrow: "收窄",
  reframe: "重框",
  collide: "碰撞",
  boundary: "划界",
  return_reread: "回读",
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

function anchor(label, href, cls = "ed-link") {
  const a = el("a", cls, label);
  a.href = href;
  return a;
}

function makeThumb(figToken, resolver, onOpenFigure) {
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
  if (onOpenFigure) {
    const b = btn("", () => onOpenFigure(figToken), "ex-btn-inline");
    b.style.display = "block";
    b.append(wrap);
    return b;
  }
  return wrap;
}

function refStrip(refs, resolver, onInspectRef) {
  const list = [...new Set((refs || []).filter(Boolean))];
  if (!list.length || !onInspectRef) return null;
  return el(
    "span",
    "ed-refs",
    ...list.map((r) => {
      const res = resolver?.resolveRef?.(r);
      const bookPrefix = res?.workId ? `${res.book?.title?.slice(0, 8) || res.workId} · ` : "";
      const label = (res?.ref?.locator ? bookPrefix + res.ref.locator : r) + " ↗";
      return btn(label, () => onInspectRef(r, ""), "ed-cite");
    }),
  );
}

export function renderConceptTheatre(
  host,
  {
    slug,
    edition,
    content,
    books = {},
    probes: serverProbes = [],
    resolver,
    xray = false,
    rivalIndex = 0,
    onSwitchRival,
    onInspectRef,
    onOpenFigure,
    onInterject,
    onOpenWholeJob,
  } = {},
) {
  host.replaceChildren();
  const activeReading =
    rivalIndex > 0 && content.rivalReadings?.[rivalIndex - 1]
      ? { ...content, ...content.rivalReadings[rivalIndex - 1] }
      : content;

  const placement = resolveLandscapePlacement(activeReading.landscape);
  const hasLandscape = placement !== "none";
  let landscapeEl = null;
  const mountLandscape = (mode, collapsible = false) => {
    if (!hasLandscape || landscapeEl) return null;
    landscapeEl = renderMacroLandscape(host, activeReading, {
      resolver,
      mode,
      collapsible,
      defaultOpen: false,
      onInspectRef,
      onOpenFigure,
      onAskFromHere: (ctx) => onInterject?.({ scope: "concept", ident: slug, edition: edition?.id || "", ...ctx }),
      onJumpPart: (partNo) => {
        document.getElementById(`concept-shift-${partNo}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
      },
    });
    return landscapeEl;
  };

  // 1. Curtain-rise Macro Landscape (only when explicitly placement === "curtain")
  if (placement === "curtain") {
    mountLandscape("curtain", false);
  }

  // 2. Semantic Zoom Bar (tracks active shift dynamically)
  const shifts = activeReading.shifts || activeReading.movements || activeReading.parts || [];
  let activeShiftIndex = 0;
  let microActive = false;
  const movementsRoot = el("div", "cv-movements");
  const header = el(
    "header",
    "ed-title",
    el("div", "ed-kicker", `跨书 Concept 剧场 · ${activeReading.concept || content.concept || slug}`),
    el("h1", "", activeReading.title || content.title || slug),
    activeReading.question ? el("p", "ed-deck", activeReading.question) : null,
  );

  const zoomBar = renderSemanticZoomBar(host, {
    active: "meso",
    hasLandscape,
    activePartNo: shifts.length ? 1 : null,
    activePartTitle: shifts[0]?.title || shifts[0]?.heading || "",
    onMacro: () => {
      microActive = false;
      zoomBar.setMicroActive(false);
      if (landscapeEl) {
        if (landscapeEl.tagName === "DETAILS") landscapeEl.open = true;
        landscapeEl.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        header.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
    onMeso: () => {
      microActive = false;
      zoomBar.setMicroActive(false);
      host.querySelectorAll(".cv-shift.is-micro-focused").forEach((n) => n.classList.remove("is-micro-focused"));
      movementsRoot.scrollIntoView({ behavior: "smooth", block: "start" });
    },
    onMicro: () => {
      const targetSec = document.getElementById(`concept-shift-${activeShiftIndex + 1}`);
      if (!targetSec) return;
      microActive = !microActive;
      host.querySelectorAll(".cv-shift.is-micro-focused").forEach((n) => n.classList.remove("is-micro-focused"));
      zoomBar.setMicroActive(microActive);
      if (microActive) {
        targetSec.classList.add("is-micro-focused");
        const focusEl = targetSec.querySelector(".ed-quote, .ex-frame") || targetSec;
        focusEl.scrollIntoView({ behavior: "smooth", block: "center" });
      } else {
        targetSec.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
  });

  if (xray) host.append(renderEpistemicLegend());

  // 3. Revision Diff & Header + Opening FIRST
  renderRevisionDiff(host, content.revisionDiff, { resolver, onInspectRef });

  // 4. Header & Opening
  host.append(header);

  if (activeReading.opening || activeReading.throughline) {
    const intro = el("article", "ed-column");
    if (activeReading.opening) {
      const p = el("p", "ed-prose", activeReading.opening);
      applyEpistemicLayer(p, "editor");
      intro.append(p);
    }
    if (activeReading.throughline) {
      const p2 = el("p", "ed-prose", activeReading.throughline);
      applyEpistemicLayer(p2, "editor");
      intro.append(p2);
    }
    host.append(intro);
  }

  renderRivalSwitcher(host, content, { activeIndex: rivalIndex, onSwitch: onSwitchRival });

  if (placement === "after_opening") {
    mountLandscape("inline", false);
  } else if (placement === "collapsible") {
    mountLandscape("inline", true);
  }

  // 5. Quiet Selection Dossier summary (invited vs excluded works)
  const dossier = content.selectionDossier || activeReading.selectionDossier;
  const selectedWorks = dossier?.selectedWorks || dossier?.invited || [];
  const excludedWorks = dossier?.excludedWorks || dossier?.excluded || [];
  if (dossier && (selectedWorks.length || excludedWorks.length)) {
    const invitedText = selectedWorks
      .map((w) => (typeof w === "string" ? books[w]?.title || w : `${w.title || w.workId}（${w.role || w.reason || w.why || "纳入"}）`))
      .join("；");
    const excludedFold = el(
      "details",
      "ed-fold ed-column",
      el("summary", "", `跨书遴选说明 · 邀入 ${selectedWorks.length} 部，未纳入 ${excludedWorks.length} 部`),
      dossier.scopeDecision ? el("p", "ed-caption", `研究范围判断：${dossier.scopeDecision}`) : null,
      invitedText ? el("p", "ed-caption", `纳入作品：${invitedText}`) : null,
      ...excludedWorks.map((ex) =>
        el("p", "ed-caption", `未纳入《${ex.title || ex.workId || ""}》：${ex.reason || ex.why || ""}`),
      ),
    );
    host.append(excludedFold);
  }

  // 6. Typed shifts[] / movements / parts
  const localProbes = loadProbes("concept", slug, edition?.id || "");
  const probes = [
    ...localProbes,
    ...(Array.isArray(serverProbes) ? serverProbes : []).filter(
      (sp) => !localProbes.some((lp) => lp.id === sp.id || (lp.question === sp.question && Number(lp.part) === Number(sp.part))),
    ),
  ];
  host.append(movementsRoot);
  const afterPartNum = Number.isInteger(activeReading.landscape?.afterPart) ? activeReading.landscape.afterPart : 1;

  shifts.forEach((step, idx) => {
    const partNo = idx + 1;
    const section = el("section", "cv-shift");
    section.id = `concept-shift-${partNo}`;
    section.dataset.partIndex = String(idx);

    const opLabel = SHIFT_OP_LABELS[step.operation] || step.operation || `第 ${String(partNo).padStart(2, "0")} 幕`;
    const workTitle = step.workTitle || (step.workId ? books[step.workId]?.title || step.workId : "");
    const primaryRef = step.ref || step.refs?.[0] || step.quotation?.ref || step.paragraphs?.[0]?.refs?.[0] || "";
    if (primaryRef) section.dataset.primaryRef = primaryRef;

    const shiftHead = el(
      "header",
      "ed-column",
      el("div", "ed-kicker", [opLabel, workTitle].filter(Boolean).join(" · ")),
      el("h2", "", step.title || step.heading || step.label || `${opLabel} · ${workTitle}`),
      step.pivot || step.tension ? el("p", "ed-deck", step.pivot || step.tension) : null,
    );
    section.append(shiftHead);

    const paras = Array.isArray(step.paragraphs)
      ? step.paragraphs
      : step.detail || step.meaning || step.text
        ? [{ text: step.detail || step.meaning || step.text, refs: step.refs || (step.ref ? [step.ref] : []), voice: step.voice || step.epistemicKind }]
        : [];

    for (const p of paras) {
      const text = typeof p === "string" ? p : p.text || "";
      const refs = typeof p === "object" ? p.refs || (p.ref ? [p.ref] : []) : [];
      const wrap = el("div", "ed-column ed-pass", el("p", "ed-prose", text), refStrip(refs, resolver, onInspectRef));
      applyEpistemicLayer(wrap, (typeof p === "object" && (p.voice || p.epistemicKind)) || step.voice || step.epistemicKind || "editor");
      section.append(wrap);
    }

    const quoteObj = step.quotation || (step.excerpt ? { excerpt: step.excerpt, ref: step.ref } : null);
    if (quoteObj?.excerpt) {
      const qResolved = quoteObj.ref ? resolver?.resolveRef?.(quoteObj.ref) : null;
      const isSource = qResolved?.ref?.kind === "source";
      const qKicker = workTitle
        ? isSource
          ? `引自《${workTitle}》原文`
          : `引自《${workTitle}》精读笔记`
        : isSource
          ? "原书原文"
          : "精读摘录";
      const qBlock = el(
        "blockquote",
        isSource ? "ed-quote ed-column" : "ed-note ed-column",
        el("div", "ed-kicker", qKicker),
        el("p", "ed-excerpt", quoteObj.excerpt),
        quoteObj.translation ? el("p", "ed-prose", quoteObj.translation) : null,
        refStrip([quoteObj.ref], resolver, onInspectRef),
      );
      applyEpistemicLayer(qBlock, isSource ? "source" : "note");
      section.append(qBlock);
    }

    if (step.exhibit) {
      renderExhibit(section, step.exhibit, {
        palette: content.palette,
        typography: content.typography,
        resolver,
        onInspectRef,
        onOpenFigure,
        onAskFromHere: (extra) =>
          onInterject?.({
            scope: "concept",
            ident: slug,
            edition: edition?.id || "",
            part: partNo,
            ref: extra?.ref || primaryRef,
            figure: extra?.figure || "",
            excerpt: extra?.excerpt || step.title || "",
          }),
      });
    }

    if (step.boundaryNote || step.boundary) {
      const bNode = renderBoundaryNote(step.boundaryNote || step.boundary, resolver, onInspectRef);
      if (bNode) section.append(bNode);
    }

    const probeSlot = el("div", "ij-probe-slot");
    const refreshProbes = () => {
      renderPartProbes(probeSlot, loadProbes("concept", slug, edition?.id || ""), partNo, {
        resolver,
        onInspectRef,
        onEscalateWhole: (pr) =>
          onInterject?.({
            scope: "concept",
            ident: slug,
            edition: edition?.id || "",
            part: partNo,
            ref: pr.ref || primaryRef,
            excerpt: pr.excerpt || "",
            seed: pr.question,
          }),
      });
    };

    const actionBar = el(
      "div",
      "ed-column ed-actions",
      btn(
        "从这里插问",
        () =>
          onInterject?.({
            scope: "concept",
            ident: slug,
            edition: edition?.id || "",
            part: partNo,
            ref: primaryRef,
            excerpt: quoteObj?.excerpt || paras[0]?.text?.slice(0, 180) || step.title || "",
            onProbeAttached: refreshProbes,
            onWholeStarted: onOpenWholeJob,
          }),
        "ij-trigger",
      ),
      step.workId ? anchor(`打开《${workTitle || step.workId}》→`, `/studio?${new URLSearchParams({ id: step.workId })}`) : null,
    );

    section.append(actionBar, probeSlot);
    renderPartProbes(probeSlot, probes, partNo, {
      resolver,
      onInspectRef,
      onEscalateWhole: (pr) =>
        onInterject?.({
          scope: "concept",
          ident: slug,
          edition: edition?.id || "",
          part: partNo,
          ref: pr.ref || primaryRef,
          excerpt: pr.excerpt || "",
          seed: pr.question,
        }),
    });
    section.addEventListener("pointerdown", () => {
      activeShiftIndex = idx;
      zoomBar.setActivePart(partNo, step.title || step.heading || "");
    });
    movementsRoot.append(section);
    if (placement === "on_divergence" && partNo === afterPartNum) {
      mountLandscape("on_divergence", false);
      if (landscapeEl) movementsRoot.append(landscapeEl);
    }
  });

  if (placement === "on_divergence" && !landscapeEl) {
    mountLandscape("on_divergence", false);
  }

  if (typeof IntersectionObserver === "function") {
    const obs = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (!visible.length) return;
        const idx = Number(visible[0].target.dataset.partIndex);
        if (Number.isInteger(idx) && shifts[idx]) {
          activeShiftIndex = idx;
          zoomBar.setActivePart(idx + 1, shifts[idx].title || shifts[idx].heading || "");
        }
      },
      { rootMargin: "-18% 0px -55% 0px", threshold: [0.1, 0.35, 0.6] },
    );
    movementsRoot.querySelectorAll(".cv-shift").forEach((sec) => obs.observe(sec));
  }

  // 7. Optional generated illustrations & overarching boundaries
  for (const asset of content.assets || []) {
    const figNode = renderGeneratedAsset(asset, { scope: "concept", ident: slug, resolver, onInspect: onInspectRef });
    if (figNode) host.append(figNode);
  }

  if (Array.isArray(activeReading.boundaries || content.boundaries)) {
    for (const b of activeReading.boundaries || content.boundaries || []) {
      const bNode = renderBoundaryNote(
        {
          title: `材料边界 · ${b.label || ""}`,
          text: [b.gap, b.neededEvidence ? `待补充的检验：${b.neededEvidence}` : ""].filter(Boolean).join("\n"),
          refs: b.refs || [],
        },
        resolver,
        onInspectRef,
      );
      if (bNode) host.append(bNode);
    }
  }

  // 8. Return Trip ("带着变化回到第一部作品重读")
  const ret = activeReading.returnTrip || content.returnTrip;
  if (ret) {
    const workId = ret.workId || "";
    const workTitle = ret.workTitle || books[workId]?.title || workId || "第一部作品";
    const partHash = ret.part ? `p${ret.part}` : "";

    // Strictly separate sourceRef (原文/原诗) vs noteRef (精读笔记) — NEVER label note as 原句!
    let sourceRef = ret.sourceRef || "";
    let sourceExcerpt = ret.sourceExcerpt || "";
    let noteRef = ret.noteRef || "";
    let noteExcerpt = ret.noteExcerpt || "";

    if (!sourceRef && !noteRef && ret.ref) {
      const resolvedLegacy = resolver?.resolveRef?.(ret.ref);
      if (resolvedLegacy?.ref?.kind === "source") {
        sourceRef = ret.ref;
        sourceExcerpt = ret.excerpt || resolvedLegacy.ref.text || "";
      } else {
        noteRef = ret.ref;
        noteExcerpt = ret.excerpt || resolvedLegacy?.ref?.text || "";
      }
    } else if (sourceRef && !sourceExcerpt) {
      sourceExcerpt = resolver?.resolveRef?.(sourceRef)?.ref?.text || "";
    }
    if (noteRef && !noteExcerpt) {
      noteExcerpt = resolver?.resolveRef?.(noteRef)?.ref?.text || "";
    }

    const sourceResolved = sourceRef ? resolver?.resolveRef?.(sourceRef) : null;
    const noteResolved = noteRef ? resolver?.resolveRef?.(noteRef) : null;
    const sourceIsActuallySource = !sourceResolved || sourceResolved.ref?.kind === "source";
    if (sourceRef && !sourceIsActuallySource && !noteRef) {
      noteRef = sourceRef;
      noteExcerpt = sourceExcerpt || sourceResolved.ref?.text || "";
      sourceRef = "";
      sourceExcerpt = "";
    }

    const jumpParams = new URLSearchParams({ id: workId, fromConcept: slug });
    const primaryTargetRef = sourceRef || ret.ref || noteRef || "";
    if (primaryTargetRef) jumpParams.set("ref", primaryTargetRef);
    const jumpUrl = workId ? `/studio?${jumpParams.toString()}${partHash ? "#" + partHash : ""}` : "/studio";

    const sourceBlock = sourceExcerpt
      ? (() => {
          const loc = sourceResolved?.ref?.locator || (sourceRef ? "" : ret.locator || "");
          const q = el(
            "blockquote",
            "ed-quote cv-return-source",
            el("div", "ed-kicker", loc ? `《${workTitle}》原文 / 原诗 · ${loc}` : `《${workTitle}》原文 / 原诗`),
            el("p", "ed-excerpt", sourceExcerpt),
            sourceRef ? refStrip([sourceRef], resolver, onInspectRef) : null,
          );
          applyEpistemicLayer(q, "source");
          return q;
        })()
      : null;

    const noteBlock = noteExcerpt
      ? (() => {
          const loc = noteResolved?.ref?.locator || (!sourceRef ? ret.locator || "" : "");
          const n = el(
            "blockquote",
            "ed-note cv-return-note",
            el("div", "ed-kicker", loc ? `《${workTitle}》精读笔记 · ${loc}` : `《${workTitle}》精读笔记`),
            el("p", "ed-prose", noteExcerpt),
            noteRef ? refStrip([noteRef], resolver, onInspectRef) : null,
          );
          applyEpistemicLayer(n, "note");
          return n;
        })()
      : null;

    const triggerBlock = ret.triggerDetail
      ? (() => {
          const t = el(
            "aside",
            "cv-return-trigger",
            el("div", "ed-kicker", "另一部作品带来的触发细节"),
            el("p", "ed-prose", ret.triggerDetail),
          );
          applyEpistemicLayer(t, "editor");
          return t;
        })()
      : null;

    const isNoShift = ret.shiftOutcome === "no_shift";
    const outcomeLabels = {
      reframed: "理解重框 · 返回重读",
      narrowed: "边界收窄 · 返回重读",
      dissolved: "表面类比解除 · 返回重读",
      no_shift: "到此为止 · 未构成实质改写",
    };

    const comparisonBlock = isNoShift
      ? el(
          "aside",
          "ep-boundary",
          el("div", "ep-boundary-head", "到此为止 · 不勉强建立跨作改写"),
          el("p", "", ret.whyChanged || ret.summary || "两部作品的对照未实质改变对起点原句的理解，因此如实止步，不强制写回。"),
        )
      : el(
          "div",
          "ed-twins",
          el(
            "section",
            "",
            el("div", "ed-kicker", "初读时看到的"),
            el("p", "ed-prose", ret.beforeReading || ""),
          ),
          el(
            "section",
            "",
            el("div", "ed-kicker", "概念穿梭后再读"),
            el("p", "ed-prose", ret.afterReading || ""),
          ),
        );

    const reopenedList = Array.isArray(ret.reopenedPremises) && ret.reopenedPremises.length
      ? el(
          "div",
          "cv-return-reopened",
          el("div", "ed-kicker", "需要重开检验的前提"),
          el("ul", "", ...ret.reopenedPremises.map((item) => el("li", "", item))),
        )
      : null;

    const allRefs = [...new Set([sourceRef, noteRef, ...(ret.refs || []), ret.ref].filter(Boolean))];
    const returnCard = el(
      "section",
      "ed-column cv-return",
      el("div", "ed-kicker", outcomeLabels[ret.shiftOutcome] || "带着变化回到起点"),
      el("h2", "", isNoShift ? `对照《${workTitle}》后的止步说明` : `带着变化回到《${workTitle}》重读`),
      ret.summary || ret.insight || ret.whyChanged ? el("p", "ed-deck", ret.summary || ret.insight || ret.whyChanged) : null,
      sourceBlock,
      noteBlock,
      triggerBlock,
      comparisonBlock,
      reopenedList,
      ret.figure ? makeThumb(ret.figure, resolver, onOpenFigure) : null,
      el(
        "div",
        "ed-actions",
        refStrip(allRefs, resolver, onInspectRef),
        !isNoShift && workId ? anchor(`回到《${workTitle}》这一处重读 →`, jumpUrl, "ed-button") : null,
      ),
    );
    applyEpistemicLayer(returnCard, "editor");
    host.append(returnCard);
  }

  return host;
}
