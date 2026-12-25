// Editorial Workshop Mode: Dossier, Visual Conception & Audit, Side-by-Side Compare, Reasoning, Pi Model Console.
import {
  applyEpistemicLayer,
  renderBoundaryNote,
  renderEpistemicLegend,
  renderGeneratedAsset,
} from "./epistemic.js";
import { renderExperiment } from "./experiment.js";
import { renderMyArgument } from "./my-argument.js";
import { renderReason } from "./rehearse.js";
import { renderRoutes } from "./routes.js";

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

function showScreenshotModal(src, title) {
  const dlg = el("dialog", "ed-modal");
  dlg.style.width = "min(960px, 95vw)";
  const img = el("img");
  img.src = src;
  img.alt = title || "实渲截图";
  img.style.width = "100%";
  img.style.height = "auto";
  dlg.append(el("header", "", el("h2", "", title || "视觉自检截图"), btn("关闭", () => dlg.close())), el("div", "ed-body", img));
  dlg.addEventListener("close", () => dlg.remove());
  document.body.append(dlg);
  dlg.showModal();
}

function renderPaletteSwatches(palette) {
  if (!palette || typeof palette !== "object") return null;
  const labels = {
    paper: "纸底",
    paperAlt: "副纸",
    ink: "主墨",
    inkMuted: "浅墨",
    accent: "主色",
    counter: "对峙色",
    voidTone: "留白底",
  };
  return el(
    "div",
    "wp-swatches",
    ...Object.entries(labels)
      .filter(([k]) => palette[k])
      .map(([k, name]) => {
        const chip = el("span", "wp-swatch-chip");
        chip.style.background = palette[k];
        return el("span", "wp-swatch", chip, el("span", "", `${name} ${palette[k]}`));
      }),
  );
}

// 1. Dossier Tab (选题与淘汰档案 + 透视六层出处全文检视)
function renderDossierTab(panel, { scope, ident, content, activeReading, advisories = [], resolver, xray, onInspectRef, onDownloadArgdown }) {
  const reading = activeReading || content;
  const dossier = content.editorialDossier || content.selectionDossier || {};
  const candidates = dossier.candidates || dossier.selectedWorks || dossier.invited || [];
  const rejected = dossier.rejected || dossier.excludedWorks || dossier.excluded || [];
  const trace = dossier.toolTrace || [];

  if (Array.isArray(advisories) && advisories.length) {
    const advCard = el(
      "section",
      "wp-card wp-advisories",
      el("h2", "", `编辑复读提示（${advisories.length} 条 · 供编读复查，不打断正文）`),
      el(
        "ul",
        "wp-trace-list",
        ...advisories.map((a) => {
          const prefix = [
            a.area || "",
            Number.isInteger(a.partIndex) ? `第 ${String(a.partIndex).padStart(2, "0")} 节` : "",
          ]
            .filter(Boolean)
            .join(" · ");
          return el(
            "li",
            "wp-trace-item wp-advisory-item",
            prefix ? el("strong", "", `${prefix}：`) : null,
            a.message || String(a),
          );
        }),
      ),
    );
    panel.append(advCard);
  }

  const card = el(
    "section",
    "wp-card",
    el("h2", "", "选题、邀入与淘汰档案"),
    dossier.decision || dossier.scopeDecision
      ? el("p", "ed-caption", `裁决模式：${dossier.decision || dossier.scopeDecision}`)
      : null,
    dossier.selectionReason || dossier.rationale || dossier.summary
      ? el("p", "", dossier.selectionReason || dossier.rationale || dossier.summary)
      : null,
  );

  if (!candidates.length && !rejected.length && !trace.length) {
    card.append(el("p", "ed-caption", "当前版本（如早期 v1 读法）未附独立淘汰记录，下方保留通读线索与审校记录。"));
  }

  if (candidates.length || rejected.length) {
    const cols = el(
      "div",
      "wp-grid-2",
      el(
        "div",
        "",
        el("h3", "", scope === "concept" ? "邀入作品 / 候选线" : "候选主题与入选角度"),
        ...(candidates.length
          ? candidates.map((c) => {
              const status = typeof c === "object" ? c.status : "";
              const isRejected = status === "rejected";
              const pillLabel = status === "rival" ? "势均力敌" : isRejected ? "未入选" : "入选";
              return el(
                "article",
                `wp-proposal ${isRejected ? "" : "is-selected"}`,
                el("span", `wp-pill ${isRejected ? "is-rejected" : "is-chosen"}`, pillLabel),
                el("strong", "", typeof c === "string" ? c : c.title || c.question || c.workTitle || c.workId || c.id || ""),
                typeof c === "object" && c.entryKind ? el("small", "", `切入类型：${c.entryKind}`) : null,
                typeof c === "object" && (c.appeal || c.role) ? el("p", "", c.appeal || c.role) : null,
                typeof c === "object" && (c.verification || c.why || c.reason || c.rationale || c.pitch)
                  ? el("p", "ed-caption", c.verification || c.why || c.reason || c.rationale || c.pitch)
                  : null,
                typeof c === "object" && c.counterEvidence ? el("p", "ed-caption", `反例核查：${c.counterEvidence}`) : null,
              );
            })
          : [el("p", "ed-caption", "无记录")]),
      ),
      el(
        "div",
        "",
        el("h3", "", scope === "concept" ? "未纳入作品" : "淘汰角度与原因"),
        ...(rejected.length
          ? rejected.map((r) =>
              el(
                "article",
                "wp-proposal",
                el("span", "wp-pill is-rejected", "淘汰"),
                el("strong", "", typeof r === "string" ? r : r.title || r.workTitle || r.workId || r.id || ""),
                typeof r === "object" && (r.reason || r.why || r.rationale || r.whyRejected)
                  ? el("p", "", r.reason || r.why || r.rationale || r.whyRejected)
                  : null,
              ),
            )
          : [el("p", "ed-caption", "无淘汰条目")]),
      ),
    );
    card.append(cols);
  }

  if (trace.length) {
    card.append(
      el("h3", "", "编辑与检索轨迹"),
      el(
        "ul",
        "wp-trace-list",
        ...trace.map((t) =>
          el(
            "li",
            "wp-trace-item",
            typeof t === "string"
              ? t
              : [t.step || t.tool || t.action, t.summary || t.note || t.query || t.detail].filter(Boolean).join(" · "),
          ),
        ),
      ),
    );
  }
  panel.append(card);

  // Generated assets audit
  if (content.assets?.length) {
    const assetCard = el("section", "wp-card", el("h2", "", "辅助生成图版（明确非史料依据）"));
    for (const a of content.assets) {
      assetCard.append(renderGeneratedAsset(a, { scope, ident, resolver, onInspect: onInspectRef }));
    }
    panel.append(assetCard);
  }

  // Review & Survey
  if (content.review || content.survey?.length) {
    const revCard = el("section", "wp-card", el("h2", "", "审校与通读底稿"));
    if (content.review?.note) revCard.append(el("p", "", content.review.note));
    for (const edit of content.review?.edits || []) {
      revCard.append(el("div", "ed-record", el("p", "", `原稿：${edit.before}`), el("p", "", `改稿：${edit.text}`), el("small", "", edit.reason)));
    }
    if (content.survey?.length) {
      revCard.append(
        el(
          "details",
          "ed-fold",
          el("summary", "", `分批通读线索（${content.survey.length} 条）`),
          ...content.survey.map((s) => el("div", "ed-record", el("p", "", s.thought))),
        ),
      );
    }
    panel.append(revCard);
  }

  // 6-layer X-ray full prose audit
  const parts = reading.parts || reading.shifts || reading.movements || content.parts || [];
  if (parts.length) {
    const xrayCard = el(
      "section",
      "wp-card",
      el("h2", "", xray ? "六层出处透视（当前已开启）" : "各节段落与六层出处预览"),
      renderEpistemicLegend(),
    );
    parts.forEach((p, idx) => {
      const box = el("article", "ed-record", el("h3", "", `${String(idx + 1).padStart(2, "0")} · ${p.title || p.heading || p.label || ""}`));
      for (const para of p.paragraphs || []) {
        const text = typeof para === "string" ? para : para.text || "";
        const refs = typeof para === "object" ? para.refs || [] : [];
        const node = el("div", "ed-pass", el("p", "ed-prose", text));
        applyEpistemicLayer(node, (typeof para === "object" && (para.voice || para.epistemicKind)) || "editor");
        if (refs.length && onInspectRef) {
          node.append(
            el(
              "span",
              "ed-refs",
              ...refs.map((r) => btn((resolver?.resolveRef?.(r)?.ref?.locator || r) + " ↗", () => onInspectRef(r), "ed-cite")),
            ),
          );
        }
        box.append(node);
      }
      if (p.quotation?.excerpt) {
        const q = el("blockquote", "ed-quote", p.quotation.excerpt);
        applyEpistemicLayer(q, "source");
        box.append(q);
      }
      if (p.boundaryNote || p.boundary) {
        box.append(renderBoundaryNote(p.boundaryNote || p.boundary, resolver, onInspectRef));
      }
      if (p.challenge?.hypothesis) {
        const h = el("p", "ed-prose", `模型猜想：${p.challenge.hypothesis}`);
        applyEpistemicLayer(h, "hypothesis");
        box.append(h);
      }
      if (onDownloadArgdown && p.graph?.root) {
        box.append(btn("导出本节 Argdown", () => onDownloadArgdown(idx + 1), "ed-link"));
      }
      xrayCard.append(box);
    });
    panel.append(xrayCard);
  }
}

// 2. Visual Conception & Chrome Audit Tab (视觉构思与实渲自检)
function renderVisualsTab(panel, { scope, ident, content }) {
  const vc = content.visualConception || {};
  const audit = content.visualAudit || {};

  const vcCard = el(
    "section",
    "wp-card",
    el("h2", "", "视觉构思与方案比较"),
    vc.centralRelation ? el("p", "", el("strong", "", "核心必见关系："), vc.centralRelation) : null,
    content.palette ? el("div", "", el("small", "", `版式：${content.typography || "editorial-serif"}`), renderPaletteSwatches(content.palette)) : null,
  );

  if (Array.isArray(vc.proposals) && vc.proposals.length) {
    vcCard.append(
      el(
        "div",
        "wp-proposals",
        ...vc.proposals.map((prop) =>
          el(
            "article",
            `wp-proposal ${prop.selected ? "is-selected" : ""}`,
            el("span", `wp-pill ${prop.selected ? "is-chosen" : "is-rejected"}`, prop.selected ? "最终采纳" : "未采纳"),
            el("h3", "", prop.title || prop.id || "构思方案"),
            prop.metaphor ? el("p", "", `视觉隐喻：${prop.metaphor}`) : null,
            prop.topology ? el("small", "", `地形拓扑：${prop.topology} · 排版：${prop.typography || ""}`) : null,
            prop.strength ? el("p", "ed-caption", `长处：${prop.strength}`) : null,
            prop.whyChosenOrRejected ? el("p", "", el("strong", "", prop.selected ? "采纳理由：" : "淘汰原因："), prop.whyChosenOrRejected) : null,
            renderPaletteSwatches(prop.palette),
          ),
        ),
      ),
    );
  } else {
    vcCard.append(el("p", "ed-caption", "此版本未附多方案构思记录（v1 版本采用经典扉页与图台布局）。"));
  }
  panel.append(vcCard);

  const auditCard = el(
    "section",
    "wp-card",
    el("h2", "", "实渲自检记录"),
    el(
      "p",
      "",
      `检验方式：${audit.method === "chrome" ? "无头 Chrome 实渲截图检查" : audit.method || "结构几何校验"} · 结论：${audit.verdict || "已通过"}`,
    ),
    audit.note ? el("p", "", audit.note) : null,
  );

  const shots = audit.screenshots || [];
  if (shots.length) {
    const grid = el("div", "wp-shots");
    for (const s of shots) {
      const rawFile = typeof s === "string" ? s : s.assetName || s.file || s.path || "";
      const filename = rawFile.split("/").pop();
      const label = (typeof s === "object" && (s.label || s.title)) || filename || "实渲截图";
      if (!filename) {
        grid.append(el("figure", "wp-shot", el("p", "ed-caption", `截图文件名缺失（${label}）`), el("figcaption", "ed-caption", label)));
        continue;
      }
      const src = `/api/studio/asset?${new URLSearchParams({ scope, id: ident, file: filename })}`;
      const img = el("img");
      img.src = src;
      img.alt = label;
      img.addEventListener("click", () => showScreenshotModal(src, img.alt));
      img.addEventListener("error", () => {
        img.replaceWith(el("p", "ed-caption", `截图文件不可读（${filename}）`));
      });
      grid.append(
        el(
          "figure",
          "wp-shot",
          img,
          el("figcaption", "ed-caption", label),
        ),
      );
    }
    auditCard.append(grid);
  }
  if (Array.isArray(audit.rounds) && audit.rounds.length) {
    auditCard.append(
      el(
        "details",
        "ed-fold",
        el("summary", "", `自检轮次记录（${audit.rounds.length} 轮）`),
        ...audit.rounds.map((r, i) =>
          el("div", "ed-record", el("strong", "", `第 ${i + 1} 轮 · ${r.verdict || ""}`), el("p", "", r.note || JSON.stringify(r))),
        ),
      ),
    );
  }
  panel.append(auditCard);
}

// 3. Side-by-Side Comparison Tab (v2 vs d9c8902 v1 AND atlas/lenses/)
function renderCompareTab(panel, { scope, ident, edition, content, versions = [], lenses = [], folio, apiCall, renderNotebook, desk, personalReadings, openPersonalNotes, routeFn, onCompose }) {
  const card = el("section", "wp-card", el("h2", "", "新旧读法与异读并置对照"));

  const choices = [
    ...(versions || []).map((v) => ({
      value: `ed:${v.id}`,
      kind: "edition",
      id: v.id,
      label: `${v.title || "读法"}（${v.id === edition?.id ? "当前 · " : ""}${v.id.slice(0, 8)}）`,
    })),
    ...(lenses || []).map((l, idx) => ({
      value: `lens:${idx}`,
      kind: "lens",
      index: idx,
      label: `精选图读异读 · ${l.title}`,
    })),
  ];

  const selectA = el("select");
  const selectB = el("select");
  for (const ch of choices) {
    selectA.append(new Option(ch.label, ch.value));
    selectB.append(new Option(ch.label, ch.value));
  }
  if (choices.some((c) => c.value === `ed:${edition?.id}`)) selectA.value = `ed:${edition.id}`;
  const defaultB = choices.find((c) => c.value !== selectA.value);
  if (defaultB) selectB.value = defaultB.value;

  const out = el("div");
  const status = el("p", "ed-caption");

  function renderLensComparison(leftContent, lens, leftLabel) {
    const leftParts = leftContent.parts || leftContent.movements || [];
    const rightMoves = lens.movements || [];
    const leftRefs = new Set(leftParts.flatMap((p) => (p.paragraphs || []).flatMap((x) => x.refs || [])));
    const rightRefs = new Set(rightMoves.flatMap((m) => (m.paragraphs || []).flatMap((x) => x.refs || [])));
    const shared = [...leftRefs].filter((r) => rightRefs.has(r));

    return el(
      "div",
      "wp-card",
      el(
        "div",
        "ed-comparison-columns",
        el(
          "article",
          "ed-comparison-reading",
          el("small", "", leftLabel),
          el("h3", "", leftContent.title),
          el("p", "ed-deck", leftContent.question || ""),
          el("p", "ed-prose", leftContent.opening || ""),
          el("p", "ed-caption", `共 ${leftParts.length} 节 · schemaVersion ${leftContent.schemaVersion || 1}`),
        ),
        el(
          "article",
          "ed-comparison-reading",
          el("small", "", "atlas/lenses 异读"),
          el("h3", "", lens.title),
          el("p", "ed-deck", lens.question || ""),
          el("p", "ed-prose", lens.opening || ""),
          el("p", "ed-caption", `共 ${rightMoves.length} 幕 · 核心张力：${lens.disagreement || lens.relation || ""}`),
        ),
      ),
      el("p", "ed-caption", `两者共同引用 ${shared.length} 条原档依据。`),
    );
  }

  function renderClientStructuralDiff(aRow, bRow) {
    const a = aRow?.content || {};
    const b = bRow?.content || {};
    const aParts = a.parts || a.shifts || [];
    const bParts = b.parts || b.shifts || [];
    const maxLen = Math.max(aParts.length, bParts.length);
    const rows = [];
    for (let i = 0; i < maxLen; i++) {
      const pa = aParts[i];
      const pb = bParts[i];
      rows.push(
        el(
          "div",
          "ed-record",
          el(
            "div",
            "wp-grid-2",
            el(
              "div",
              "",
              el("small", "", `读法 A 第 ${i + 1} 节`),
              el("strong", "", pa ? pa.title || pa.label : "（无对应节）"),
              pa ? el("p", "ed-caption", `图台：${pa.exhibit?.kind || pa.visual?.form || "无"}`) : null,
            ),
            el(
              "div",
              "",
              el("small", "", `读法 B 第 ${i + 1} 节`),
              el("strong", "", pb ? pb.title || pb.label : "（无对应节）"),
              pb ? el("p", "ed-caption", `图台：${pb.exhibit?.kind || pb.visual?.form || "无"}`) : null,
            ),
          ),
        ),
      );
    }

    return el(
      "div",
      "wp-card",
      el("h3", "", "结构与视觉对照"),
      el(
        "div",
        "wp-grid-2",
        el(
          "div",
          "",
          el("small", "", `A · schemaVersion ${a.schemaVersion || 1} · 拓扑 ${a.landscape?.topology || "v1 扉页"}`),
          renderPaletteSwatches(a.palette),
        ),
        el(
          "div",
          "",
          el("small", "", `B · schemaVersion ${b.schemaVersion || 1} · 拓扑 ${b.landscape?.topology || "v1 扉页"}`),
          renderPaletteSwatches(b.palette),
        ),
      ),
      ...rows,
    );
  }

  async function runCompare() {
    if (choices.length < 2) {
      status.textContent = "目前只有一份读法，再生成对照版本或异读后即可并置比较。";
      return;
    }
    const pickA = choices.find((c) => c.value === selectA.value);
    const pickB = choices.find((c) => c.value === selectB.value);
    if (!pickA || !pickB || pickA.value === pickB.value) {
      status.textContent = "请选择两份不同的读法。";
      return;
    }
    status.textContent = "正在加载两份读法并对照结构…";
    out.replaceChildren();
    try {
      if (pickA.kind === "lens" || pickB.kind === "lens") {
        const lensChoice = pickA.kind === "lens" ? pickA : pickB;
        const edChoice = pickA.kind === "edition" ? pickA : pickB;
        let edContent = content;
        if (edChoice?.kind === "edition" && edChoice.id !== edition?.id) {
          const loaded = await apiCall(`edition?${new URLSearchParams({ id: ident, edition: edChoice.id })}`);
          edContent = loaded.edition?.content || content;
        }
        status.textContent = "";
        out.append(renderLensComparison(edContent, lenses[lensChoice.index], edChoice?.label || content.title));
        return;
      }

      // Two editions: use /api/studio/compare + load both JSONs for rich v2/v1 structural diff
      const [cmp, resA, resB] = await Promise.all([
        scope === "work"
          ? apiCall(`compare?${new URLSearchParams({ id: ident, edition: pickB.id, against: pickA.id })}`).catch(() => null)
          : Promise.resolve(null),
        pickA.id === edition?.id
          ? Promise.resolve({ edition: { id: edition.id, content } })
          : apiCall(`${scope === "concept" ? "concept" : "edition"}?${new URLSearchParams({ [scope === "concept" ? "slug" : "id"]: ident, edition: pickA.id })}`),
        pickB.id === edition?.id
          ? Promise.resolve({ edition: { id: edition.id, content } })
          : apiCall(`${scope === "concept" ? "concept" : "edition"}?${new URLSearchParams({ [scope === "concept" ? "slug" : "id"]: ident, edition: pickB.id })}`),
      ]);
      status.textContent = "";

      const edA = resA.edition || resA.concept || { id: pickA.id, content: resA.content || content };
      const edB = resB.edition || resB.concept || { id: pickB.id, content: resB.content || content };
      out.append(
        el(
          "div",
          "ed-comparison-columns",
          el(
            "article",
            "ed-comparison-reading",
            el("small", "", `版本 A · ${pickA.id.slice(0, 10)}`),
            el("h3", "", edA.content.title),
            el("p", "ed-deck", edA.content.question || ""),
            el("p", "ed-prose", edA.content.opening || ""),
            routeFn ? anchor("打开这一版 →", routeFn(ident, pickA.id)) : null,
          ),
          el(
            "article",
            "ed-comparison-reading",
            el("small", "", `版本 B · ${pickB.id.slice(0, 10)}`),
            el("h3", "", edB.content.title),
            el("p", "ed-deck", edB.content.question || ""),
            el("p", "ed-prose", edB.content.opening || ""),
            routeFn ? anchor("打开这一版 →", routeFn(ident, pickB.id)) : null,
          ),
        ),
      );
      if (cmp) {
        out.append(
          el(
            "p",
            "ed-caption",
            `材料对比：共用 ${cmp.materials?.shared?.length || 0} 段 · B 新增 ${cmp.materials?.added?.length || 0} 段 · 仅见于 A ${cmp.materials?.removed?.length || 0} 段`,
          ),
        );
      }
      out.append(renderClientStructuralDiff(edA, edB));
    } catch (e) {
      status.textContent = e.message || "对照失败";
    }
  }

  card.append(
    el(
      "div",
      "wp-compare-bar",
      el("label", "ed-label", "左栏读法", selectA),
      el("label", "ed-label", "右栏读法", selectB),
      btn("开始并置对照", runCompare, "ed-button"),
    ),
    status,
    out,
  );
  panel.append(card);
  if (choices.length >= 2) runCompare();

  // Optional full notebook index
  if (scope === "work" && renderNotebook && folio) {
    const nbFold = el("details", "ed-fold", el("summary", "", "展开全部作品底稿线索索引（notebook）"));
    const nbHost = el("div");
    nbFold.append(nbHost);
    nbFold.addEventListener("toggle", () => {
      if (!nbFold.open || nbHost.childElementCount) return;
      renderNotebook(nbHost, {
        folio,
        edition: edition?.id || "",
        main: content,
        lenses,
        studyLens: (index) => onCompose?.({ whole: true, lens: index, seed: lenses[index].open }),
        load: () => apiCall(`notebook?${new URLSearchParams({ id: ident, ...(edition?.id && { edition: edition.id }) })}`),
        personal: personalReadings ? personalReadings() : [],
        personalNotes: openPersonalNotes,
        read: (token, hash) => routeFn?.(ident, token, hash) || "/studio",
        openReading: routeFn?.(ident, edition?.id || "") || "/studio",
        compare: (token) => apiCall(`compare?${new URLSearchParams({ id: ident, edition: edition?.id || "", against: token })}`),
        compareAgain: edition?.id ? (token) => onCompose?.({ whole: true, against: token }) : null,
        browse: (sid) => desk?.browse?.(sid),
        inspect: (r) => desk?.inspect?.(r),
        explore: (entry) => onCompose?.({ whole: true, entry: entry.id, ref: entry.refs?.[0], seed: entry.question || entry.text }),
      });
    });
    panel.append(nbFold);
  }
}

// 4. Reasoning & Experiment Tab (rehearse.js, my-argument.js, experiment.js, routes.js, lenses.js, notebook)
function renderReasoningTab(
  panel,
  {
    scope,
    content,
    activeReading = null,
    activeReadingLabel = "",
    rivalIndex = 0,
    focusPartIndex = 0,
    getPartState = null,
    folio,
    session,
    lenses = [],
    saveState,
    saveRecord,
    onCompose,
    onInspectRef,
    onOpenFigure,
    onBrowseSection,
    onTransfer,
    onDownloadArgdown,
    openPersonalNotes,
    renderLensesFn,
  },
) {
  const reading = activeReading || content;
  const isLensReading = Boolean(reading?._isLens);
  const readingParts = reading.parts || reading.movements || [];
  const subtabs = el("div", "wp-subtabs");
  const stage = el("div", "wp-card");
  let active = isLensReading && lenses.length ? "lenses" : "reason";

  const tools = [
    ["reason", "逐节论证检验"],
    ["mine", "我的推论"],
    ["lab", "假想方法演练"],
    ["routes", "沿原书再读矩阵"],
    ["lenses", "全篇异读对照"],
  ];

  function partStateFor(idx) {
    if (getPartState) return getPartState(idx);
    return (session.parts[idx] ??= { visual: {}, reason: {}, draft: "", revise: "", trial: "" });
  }

  function drawTool() {
    stage.replaceChildren();
    [...subtabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(tools[i][0] === active)));
    const parts = readingParts.length ? readingParts : content.parts || [];

    if (active === "reason") {
      if (activeReadingLabel) {
        stage.append(el("p", "ed-caption", `当前检验读法：${activeReadingLabel}`));
      }
      const withGraphIndices = parts.map((p, idx) => (p.graph?.root ? idx : -1)).filter((idx) => idx >= 0);
      if (!withGraphIndices.length) {
        const focusedPart = parts[focusPartIndex] || parts[0];
        stage.append(
          el(
            "p",
            "ed-caption",
            rivalIndex > 0
              ? `当前读法「${reading.title || activeReadingLabel}」未附独立 Argdown 推论图，下方显示第 ${String((focusPartIndex || 0) + 1).padStart(2, "0")} 节的论证段落与出处核对。`
              : "当前读法未包含可交互 Argdown 推论图。",
          ),
        );
        if (focusedPart) {
          const summaryBox = el(
            "article",
            "ed-record",
            el("h3", "", `${String((focusPartIndex || 0) + 1).padStart(2, "0")} · ${focusedPart.title || ""}`),
            focusedPart.pivot ? el("p", "ed-deck", focusedPart.pivot) : null,
            ...(focusedPart.paragraphs || []).map((para) => {
              const text = typeof para === "string" ? para : para.text || "";
              const refs = typeof para === "object" ? para.refs || [] : [];
              return el(
                "div",
                "ed-pass",
                el("p", "ed-prose", text),
                refs.length && onInspectRef
                  ? el(
                      "span",
                      "ed-refs",
                      ...refs.map((r) => btn(`${folio?.references?.[r]?.locator || r} ↗`, () => onInspectRef(r), "ed-cite")),
                    )
                  : null,
              );
            }),
          );
          stage.append(summaryBox);
        }
        return;
      }
      const sel = el("select");
      parts.forEach((p, idx) => {
        if (p.graph?.root) sel.append(new Option(`${String(idx + 1).padStart(2, "0")} · ${p.title || ""}`, String(idx)));
      });
      const preferred = withGraphIndices.includes(focusPartIndex)
        ? focusPartIndex
        : withGraphIndices.reduce((best, cur) =>
            Math.abs(cur - focusPartIndex) < Math.abs(best - focusPartIndex) ? cur : best,
          );
      sel.value = String(preferred);

      const box = el("div");
      const drawPart = () => {
        const idx = Number(sel.value);
        const s = partStateFor(idx);
        box.replaceChildren();
        renderReason(box, parts[idx].graph, {
          inspect: onInspectRef,
          state: s.reason,
          change: saveState,
          download: onDownloadArgdown && rivalIndex === 0 ? () => onDownloadArgdown(idx + 1) : null,
        });
      };
      sel.addEventListener("change", drawPart);
      if (focusPartIndex !== preferred && parts[focusPartIndex]) {
        stage.append(
          el(
            "p",
            "ed-caption",
            `第 ${String(focusPartIndex + 1).padStart(2, "0")} 节（${parts[focusPartIndex].title || ""}）未附独立推论图，已为你定位到最近的可检验章节。`,
          ),
        );
      }
      stage.append(el("label", "ed-label", "选择要检验的段落", sel), box);
      drawPart();
    } else if (active === "mine") {
      const targetContent = parts.some((p) => p.graph?.root) ? { ...content, parts } : content;
      if (!(targetContent.parts || []).some((p) => p.graph?.root)) {
        stage.append(el("p", "ed-caption", "需要含推理图的单部作品读法方可在跨节前提中组合推论。"));
        return;
      }
      renderMyArgument(stage, targetContent, session, {
        read: () => {},
        change: saveState,
        ask: (ids, text) => onCompose?.({ ref: ids[0], seed: text, related: ids.slice(1, 4) }),
        save: (a, b, refs, prompt) => saveRecord?.(a, b, refs, null, prompt),
      });
    } else if (active === "lab") {
      if (!content.experiment?.tests?.length) {
        stage.append(el("p", "ed-caption", "当前读法未附假想方法演练矩阵。"));
        return;
      }
      renderExperiment(stage, content.experiment, {
        state: (session.lab ??= {}),
        change: saveState,
        inspect: onInspectRef,
      });
      if (onTransfer) stage.append(btn("到另一部作品里试这个方法 ↗", onTransfer, "ed-button"));
    } else if (active === "routes") {
      if (!folio || (folio.sections || []).length <= 6) {
        stage.append(el("p", "ed-caption", "当前作品章节少于 7 节，或为跨书 Concept 剧场，无需章目对照矩阵。"));
        return;
      }
      renderRoutes(stage, folio, content, {
        state: (session.routes ??= {}),
        change: saveState,
        inspect: onInspectRef,
        browse: onBrowseSection,
        ask: (ids, text) => onCompose?.({ ref: ids[0], seed: text, related: ids.slice(1, 4) }),
        read: () => {},
      });
    } else if (active === "lenses") {
      if (!lenses.length || !renderLensesFn) {
        stage.append(el("p", "ed-caption", "当前未发现配套的 atlas/lenses 异读版本。"));
        return;
      }
      renderLensesFn(stage, lenses, {
        initialIndex: Number.isInteger(reading?._lensIndex) ? reading._lensIndex : 0,
        state: (session.lenses ??= {}),
        change: saveState,
        attached: !content.lenses,
        references: folio?.references || {},
        figures: folio?.figures || {},
        art: content.art,
        parts: content.parts,
        inspect: onInspectRef,
        figure: onOpenFigure,
        onSave: (text, refs, context, lens) => saveRecord?.(text, "", refs, null, text, context, lens),
        onMethod: () => {
          active = "lab";
          drawTool();
        },
        onExplore: (trail, lens) => onCompose?.({ whole: true, ref: trail.refs?.[0], related: trail.refs?.slice(1, 4), seed: trail.question, context: trail.context, lens }),
      });
    }
  }

  for (const [id, label] of tools) {
    subtabs.append(
      btn(label, () => {
        active = id;
        drawTool();
      }, "wp-subtab"),
    );
  }

  panel.append(
    el("div", "ed-actions", subtabs, openPersonalNotes ? btn("打开我的思路与导出 ↗", openPersonalNotes, "ed-link") : null),
    stage,
  );
  drawTool();
}

// 5. Pi Model Console Tab
function renderModelsTab(panel, { scope, ident, edition, content, currentModel, apiCall, onJobStarted }) {
  const card = el("section", "wp-card", el("h2", "", "Pi 模型控制台与对照再编"));
  const infoBox = el("div", "", el("p", "ed-caption", "正在读取可用 Pi 模型列表…"));
  const modelSelect = el("select");
  const effortSelect = el("select");
  for (const ef of ["high", "medium", "low"]) effortSelect.append(new Option(`思考深度：${ef}`, ef));

  const variantQuestion = el("textarea");
  variantQuestion.placeholder = "可选：要求新版本重点检验的替代视角或问题（--variant 对照编创）";
  variantQuestion.rows = 3;

  const status = el("p", "ed-caption");
  const runVariantBtn = btn("用所选模型生成 --variant 对比版", async () => {
    runVariantBtn.disabled = true;
    status.textContent = "正在提交变体编创任务…";
    try {
      const endpoint = scope === "concept" ? "concept/compose" : "compose";
      const payload = {
        ...(scope === "concept" ? { slug: ident, concept: content.concept || ident } : { id: ident, fingerprint: content.fingerprint }),
        edition: edition?.id || "",
        whole: true,
        variant: true,
        model: modelSelect.value,
        effort: effortSelect.value,
        ...(variantQuestion.value.trim() ? { question: variantQuestion.value.trim() } : {}),
      };
      const job = await apiCall(endpoint, payload);
      onJobStarted?.({ ...job, wid: ident, scope, input: payload, question: variantQuestion.value.trim() || "模型对比变体" });
      status.textContent = "已启动对比编创，请在顶部进度条查看进度。";
    } catch (e) {
      status.textContent = e.message || "提交失败";
    } finally {
      runVariantBtn.disabled = false;
    }
  }, "ed-button");

  const resBtn = btn("运行跨书呼应深度核查", async () => {
    resBtn.disabled = true;
    status.textContent = "正在核查跨书呼应…";
    try {
      const res = await apiCall("resonance/check", { id: ident });
      if (res?.job) {
        onJobStarted?.({ ...res, scope: "resonance", question: "跨书呼应深度核查" });
      } else {
        const count = (res.verifiedInvitations || res.suggestions || res.items || []).length;
        status.textContent = `已完成呼应核查，发现 ${count} 条跨书线索。`;
      }
    } catch (e) {
      status.textContent = e.message || "核查失败";
    } finally {
      resBtn.disabled = false;
    }
  }, "ed-link");

  card.append(
    infoBox,
    el("div", "wp-grid-2", el("label", "ed-label", "选择 Deep 层模型", modelSelect), el("label", "ed-label", "推理深度", effortSelect)),
    el("label", "ed-label", "变体切入问题（可选）", variantQuestion),
    el("div", "ed-actions", runVariantBtn, resBtn),
    status,
  );
  panel.append(card);

  apiCall("models")
    .then((res) => {
      const deep = res.deep || {};
      const fast = res.fast || {};
      const models = Array.isArray(res.models) ? res.models : [];
      infoBox.replaceChildren(
        el(
          "div",
          "wp-grid-2",
          el("div", "ed-record", el("small", "", "Deep 深度层"), el("strong", "", `${deep.provider || "magpie"}/${deep.model || currentModel || ""}`), el("p", "ed-caption", `effort: ${deep.effort || "high"}`)),
          el("div", "ed-record", el("small", "", "Fast 快速层"), el("strong", "", `${fast.provider || "magpie"}/${fast.model || ""}`), el("p", "ed-caption", `effort: ${fast.effort || "high"}`)),
        ),
        models.length
          ? el(
              "details",
              "ed-fold",
              el("summary", "", `可用 Pi 模型清单（${models.length} 项）`),
              el(
                "table",
                "wp-model-table",
                el("thead", "", el("tr", "", el("th", "", "Provider"), el("th", "", "Model"), el("th", "", "Context"), el("th", "", "Thinking"), el("th", "", "Images"))),
                el(
                  "tbody",
                  "",
                  ...models.map((m) =>
                    el(
                      "tr",
                      "",
                      el("td", "", m.provider || ""),
                      el("td", "", m.model || m.spec || ""),
                      el("td", "", String(m.context || "")),
                      el("td", "", String(m.thinking ?? "")),
                      el("td", "", String(m.images ?? "")),
                    ),
                  ),
                ),
              ),
            )
          : null,
      );
      const specs = models.map((m) => m.spec || (m.provider ? `${m.provider}/${m.model}` : m.model)).filter(Boolean);
      const fallback = `${deep.provider ? deep.provider + "/" : ""}${deep.model || currentModel || ""}`.replace(/^\/+/, "");
      const options = [...new Set([fallback, ...specs].filter(Boolean))];
      modelSelect.replaceChildren(...options.map((sp) => new Option(sp, sp)));
      if (deep.effort) effortSelect.value = deep.effort;
    })
    .catch(() => {
      infoBox.replaceChildren(el("p", "ed-caption", `当前默认模型：${currentModel || "magpie/kimi-code-cn/k3.1-pro"}`));
      if (currentModel) modelSelect.replaceChildren(new Option(currentModel, currentModel));
    });
}

export function renderWorkshop(
  host,
  {
    scope = "work",
    ident = "",
    edition = null,
    content = {},
    activeReading = null,
    activeReadingLabel = "",
    rivalIndex = 0,
    focusPartIndex = 0,
    returnLabel = "",
    advisories = [],
    getPartState = null,
    folio = null,
    versions = [],
    lenses = [],
    session = { parts: {}, lab: {} },
    currentModel = "",
    xray = false,
    initialTab = "dossier",
    onToggleXray,
    onSwitchImmersive,
    onReturnToReading,
    onInspectRef,
    onOpenFigure,
    onBrowseSection,
    onDownloadArgdown,
    onCompose,
    onTransfer,
    onJobStarted,
    saveState,
    saveRecord,
    apiCall,
    renderNotebook,
    renderLensesFn,
    desk,
    resolver,
    personalReadings,
    openPersonalNotes,
    routeFn,
  } = {},
) {
  let activeTab = initialTab;
  const shell = el("div", "wp-shell");
  const reading = activeReading || content;
  const returnAction = onReturnToReading || onSwitchImmersive;

  const returnBar = returnAction
    ? el(
        "div",
        "wp-return-bar",
        btn(
          returnLabel || `← 回到第 ${String((focusPartIndex || 0) + 1).padStart(2, "0")} 节正文（保留当前读法与已暂停前提）`,
          returnAction,
          "ed-button wp-return-btn",
        ),
        activeReadingLabel ? el("span", "wp-return-meta", `当前读法：${activeReadingLabel}`) : null,
      )
    : null;

  const xrayBtn = btn(xray ? "✓ 已透视六层出处" : "透视六层出处", () => {
    onToggleXray?.(!xray);
  }, "wp-xray-btn");
  xrayBtn.setAttribute("aria-pressed", String(Boolean(xray)));

  const ribbon = el(
    "header",
    "wp-ribbon",
    el(
      "div",
      "wp-ribbon-title",
      el("div", "ed-kicker", "编辑工坊 · 方法、出处与对照"),
      el("h1", "", reading.title || content.title || ident),
    ),
    el(
      "div",
      "wp-ribbon-controls",
      xrayBtn,
      returnAction ? btn("回到沉浸阅读 →", returnAction, "ed-link") : null,
    ),
  );

  const tabDefs = [
    ["dossier", advisories.length ? `选题与底稿 (${advisories.length})` : "选题与淘汰档案"],
    ["visuals", "视觉构思与实渲自检"],
    ["compare", "新旧读法并置对照"],
    ["reasoning", "推理与演练"],
    ["models", "Pi 模型控制台"],
  ];
  const tabsBar = el("nav", "wp-tabs");
  tabsBar.setAttribute("aria-label", "编辑工坊分区");
  const panel = el("div", "wp-panel");

  function drawPanel() {
    [...tabsBar.children].forEach((b, i) => b.setAttribute("aria-pressed", String(tabDefs[i][0] === activeTab)));
    panel.replaceChildren();
    if (activeTab === "dossier") {
      renderDossierTab(panel, { scope, ident, content, activeReading: reading, advisories, resolver, xray, onInspectRef, onDownloadArgdown });
    } else if (activeTab === "visuals") {
      renderVisualsTab(panel, { scope, ident, content });
    } else if (activeTab === "compare") {
      renderCompareTab(panel, {
        scope,
        ident,
        edition,
        content,
        versions,
        lenses,
        folio,
        apiCall,
        renderNotebook,
        desk,
        personalReadings,
        openPersonalNotes,
        routeFn,
        onCompose,
      });
    } else if (activeTab === "reasoning") {
      renderReasoningTab(panel, {
        scope,
        content,
        activeReading: reading,
        activeReadingLabel,
        rivalIndex,
        focusPartIndex,
        getPartState,
        folio,
        session,
        lenses,
        saveState,
        saveRecord,
        onCompose,
        onInspectRef,
        onOpenFigure,
        onBrowseSection,
        onTransfer,
        onDownloadArgdown,
        openPersonalNotes,
        renderLensesFn,
      });
    } else if (activeTab === "models") {
      renderModelsTab(panel, { scope, ident, edition, content, currentModel, apiCall, onJobStarted });
    }
  }

  for (const [id, label] of tabDefs) {
    tabsBar.append(
      btn(label, () => {
        activeTab = id;
        drawPanel();
      }, "wp-tab"),
    );
  }

  shell.append(returnBar, ribbon, tabsBar, panel);
  host.replaceChildren(shell);
  drawPanel();
  return shell;
}
