import { STATUS_LABEL, compileModel } from "./studio-logic.js";
import {
  el,
  renderArgumentTree,
  referenceButton,
  renderDualTrackLens,
  renderNarrowProbe,
  renderReclassificationLens,
  renderSensitivityHeatmap,
  renderTensionArcs,
} from "./studio-viz.js";
import {draw, examine, sourceView} from "./plates.js";
import {drawCast} from "./cast.js";
import {drawRoles} from "./roles.js";
import {ratio} from "./reason-views.js";

const $ = s => document.querySelector(s);

const state = {
  corpus: null,
  mono: null,
  // Act I
  arcId: null,
  chapterKey: null,
  // Act II
  lensThreadIdx: 0,
  lensNodeId: null,
  // Act III
  argIndex: 0,
  argSub: "tree", // tree | sensitivity | sets | field | phrases | contrast | argdown
  focus: null,
  off: new Set(),
  probeIndex: 0,
  probeNarrowed: false,
  // Act IV
  ratio: {},
  // Act V
  recallRevealed: new Set(),
  drafts: {},
};

function toast(msg) {
  const box = el("div", "toast", msg);
  $("#toastRoot").replaceChildren(box);
  setTimeout(() => { if (box.isConnected) box.remove(); }, 3200);
}

async function apiGet(url) {
  const r = await fetch(url);
  if (!r.ok) throw Error(await r.text());
  return r.json();
}

function openRef({p, q}) {
  sourceView(state.mono.archive, {doc: "source.md", page: p, ...(q ? {quote: q} : {})});
}

function openChapter(doc) {
  sourceView(state.mono.archive, {doc});
}

function renderPlate(fig, focus = null) {
  const canvas = el("canvas");
  const detail = el("span", "reference-frame");
  detail.hidden = true;
  const picture = referenceButton("", () => examine(state.mono.archive, fig, (p, q) => openRef({p, q})));
  picture.classList.add("reference-figure");
  picture.setAttribute("aria-label", `细看原图 · PDF ${fig.p}`);
  picture.append(canvas, detail);
  draw(canvas, state.mono.archive, fig);
  if (focus) {
    focus.draw = i => {
      const [x, y, w, h] = fig.spots[i].box;
      detail.style.cssText = `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`;
      detail.hidden = false;
    };
  }
  return el("figure", "reference-plate", picture, el("figcaption", "", fig.caption));
}

function draftKey() { return `palace-reference:${state.mono.id}:${state.mono.release}`; }

function loadDrafts() {
  try { return JSON.parse(localStorage.getItem(draftKey())) || {}; }
  catch { return {}; }
}

function recordDraft(key, value) {
  state.drafts[key] = value;
  localStorage.setItem(draftKey(), JSON.stringify(state.drafts));
}

function personalNotesKey(workId) {
  return `palace-studio-notes-${workId}`;
}
function loadPersonalNotes(workId) {
  try { return JSON.parse(localStorage.getItem(personalNotesKey(workId)) || "[]"); }
  catch { return []; }
}
function savePersonalNotes(workId, list) {
  localStorage.setItem(personalNotesKey(workId), JSON.stringify(list));
}

function renderWorkStrip() {
  const works = state.corpus?.works || [];
  $("#workStrip").replaceChildren(...works.map(w => {
    const button = el("button", "work-tab" + (state.mono?.id === w.id ? " is-active" : ""), w.title);
    button.type = "button";
    button.setAttribute("aria-pressed", state.mono?.id === w.id);
    button.onclick = () => selectWork(w.id).catch(error => toast(error.message));
    return button;
  }));
}

function renderHero() {
  const m = state.mono;
  $("#hero").replaceChildren(
    el("div", "hero-top",
      el("div", "",
        el("span", "pill pill-teal", [m.creator, m.year].filter(Boolean).join(" · ")),
        el("h1", "", m.title),
        el("p", "hero-sub", m.question),
        el("p", "hero-thesis", m.thesis),
        referenceButton("打开精读档案 ↗", () => sourceView(m.archive, {}))
      )
    )
  );
}

function renderActNav() {
  const acts = [
    ["#act-1", "ACT I", "全书骨架与张力"],
    ["#act-2", "ACT II", "材料如何成认识"],
    ["#act-3", "ACT III", "深入核心难点"],
    ["#act-4", "ACT IV", "亲手操纵机制"],
    ["#act-5", "ACT V", "记住结构与新认识"],
  ];
  $("#actNav").replaceChildren(...acts.map(([href, num, label]) =>
    el("a", "act-link", el("span", "act-num", num), label)
  ));
  $("#actNav").querySelectorAll("a").forEach((a, i) => { a.href = acts[i][0]; });
}

/* ==================== ACT I ==================== */
function renderAct1(host) {
  const arch = state.mono.act1_architecture || { chapters: [], tensionArcs: [] };
  const card = el("div", "card");
  renderTensionArcs(card, {
    chapters: arch.chapters,
    tensionArcs: arch.tensionArcs,
    selectedArcId: state.arcId,
    selectedChapterKey: state.chapterKey,
    onSelectArc: id => { state.arcId = id; renderAct1(host); },
    onSelectChapter: key => { state.chapterKey = state.chapterKey === key ? null : key; renderAct1(host); },
    openRef, openChapter,
  });
  host.replaceChildren(
    el("div", "act-header",
      el("div", "act-kicker", "ACT I · WHOLE-WORK ARCHITECTURE"),
      el("h2", "", "把握整体：章节骨架与跨章张力弧"),
      el("p", "", "先不急于陷入单页细节。上方每一条弧线都连接着全书中彼此牵制、限定甚至直接抵触的两处原文；点击弧线对读两处原句，点击章节圆点查看该章在全篇中的任务。")
    ),
    card
  );
}

/* ==================== ACT II ==================== */
function renderAct2(host) {
  const lens = state.mono.act2_lens;
  const card = el("div", "card");
  const render = lens.kind === "dual_track" ? renderDualTrackLens : renderReclassificationLens;
  render(card, {
    lens,
    threadIndex: state.lensThreadIdx,
    nodeId: state.lensNodeId,
    onSelectThread: i => { state.lensThreadIdx = i; state.lensNodeId = null; renderAct2(host); },
    onSelectNode: id => { state.lensNodeId = id; renderAct2(host); },
    openRef, renderPlate,
  });
  host.replaceChildren(el("div", "act-header", el("h2", "", lens.title)), card);
}

/* ==================== ACT III ==================== */
function renderAct3(host) {
  const hk = state.mono.act3_hardKnots || { arguments: [], probes: [] };
  const args = hk.arguments || [];
  const probes = hk.probes || [];
  const parts = [
    el("div", "act-header",
      el("div", "act-kicker", "ACT III · THE HARD KNOTS"),
      el("h2", "", "深入最难之处：可计算推演、原句解剖与缩小证据实验"),
      el("p", "", "真正决定一部作品能否站住脚的地方，是材料到结论之间最容易多推一步的关节。在这里你可以亲手拿掉材料、暂停推法、扫掠全图敏感度、对读原句，或缩小视野检验谁从证据里消失了。")
    )
  ];

  // Part A: Argdown Computable Lab
  if (args.length) {
    const arg = args[Math.min(state.argIndex, args.length - 1)];
    const graph = arg.graph;
    const m = compileModel(graph);
    if (!state.focus || !m.nodes.has(state.focus)) state.focus = graph.root;
    const values = m.run(state.off);

    const switcher = args.length > 1
      ? el("div", "subtabs",
        el("span", "muted", "选择难点："),
        ...args.map((a, i) => {
          const b = el("button", "subtab" + (i === state.argIndex ? " is-active" : ""), a.title);
          b.type = "button";
          b.onclick = () => { state.argIndex = i; state.off = new Set(); state.focus = a.graph.root; state.argSub = "tree"; renderAct3(host); };
          return b;
        })
      )
      : "";

    const subViews = [
      ["tree", "推论图"],
      ["sensitivity", "全局敏感度热图"],
      ["sets", "最小支持与割集"],
      ...(graph.field ? [["field", graph.field.title || "材料分布"]] : []),
      ...(arg.illustration ? [["illustration", "回到原图"]] : []),
      ...(arg.phrases ? [["phrases", "原句对读"]] : []),
      ...(arg.contrast?.scenarios?.length ? [["contrast", "同果竞争情境"]] : []),
      ["argdown", ".argdown 源码"],
    ];

    const mainCard = el("div", "card");
    mainCard.append(
      switcher,
      el("div", "panel-head",
        el("div", "", el("h3", "", graph.title), el("p", "muted", graph.lead || "")),
        state.off.size ? (() => {
          const b = el("button", "btn-ghost", `已修改 ${state.off.size} 项 · 全部还原`);
          b.type = "button";
          b.onclick = () => { state.off = new Set(); renderAct3(host); };
          return b;
        })() : ""
      ),
      el("div", "subtabs", ...subViews.map(([id, label]) => {
        const b = el("button", "subtab" + (state.argSub === id ? " is-active" : ""), label);
        b.type = "button";
        b.onclick = () => { state.argSub = id; renderAct3(host); };
        return b;
      }))
    );

    const canvas = el("div", "");
    mainCard.append(canvas);

    if (state.argSub === "tree") {
      renderArgumentTree(canvas, {
        m, graph, values, focus: state.focus, off: state.off,
        onPick: id => { state.focus = id; renderAct3(host); },
      });
      if (graph.challenges?.length) {
        const chWrap = el("div", "subtabs", el("span", "muted", "试着质疑："));
        chWrap.style.marginTop = "12px";
        chWrap.style.borderBottom = "none";
        for (const ch of graph.challenges) {
          const b = el("button", "mini-chip", ch.label);
          b.type = "button";
          b.onclick = () => { state.focus = ch.target; renderAct3(host); };
          chWrap.append(b);
        }
        canvas.append(chWrap);
      }
    } else if (state.argSub === "sensitivity") {
      renderSensitivityHeatmap(canvas, {
        sensitivity: arg.sensitivity,
        off: state.off,
        onToggleIntervention: id => {
          if (state.off.has(id)) state.off.delete(id); else state.off.add(id);
          state.focus = id;
          renderAct3(host);
        },
        onReset: () => { state.off = new Set(); renderAct3(host); },
      });
    } else if (state.argSub === "sets") {
      const targetId = m.incoming.has(state.focus) ? state.focus : (m.nodes.get(state.focus)?.to || graph.root);
      const { supports, cuts } = m.sets(targetId, state.off);
      const targetNode = m.nodes.get(targetId);
      canvas.append(el("h4", "", `「${targetNode?.label}」的最小支持集合与最小割集`));
      if (!supports.length) {
        canvas.append(el("p", "", "当前条件下该判断已失去全部完整支持路径。"));
        const reps = m.repairs(targetId, state.off);
        if (reps.length) {
          const list = el("div", "subtabs");
          reps.forEach(ids => {
            const b = el("button", "btn-ghost", "一键修复：还原 " + ids.map(k => m.nodes.get(k)?.label || k).join(" ＋ "));
            b.type = "button";
            b.onclick = () => { ids.forEach(k => state.off.delete(k)); renderAct3(host); };
            list.append(b);
          });
          canvas.append(list);
        }
      } else {
        canvas.append(el("div", "grid-2",
          el("div", "ref-box",
            el("span", "ref-loc", `最小支持路径（共 ${supports.length} 套）`),
            ...supports.map((s, i) => el("p", "", `路径 ${i + 1}：${s.map(k => m.nodes.get(k)?.label || k).join(" ＋ ")}`))
          ),
          el("div", "ref-box limit-box",
            el("span", "ref-loc", `最小割集 / 脆弱点（共 ${cuts.length} 组）`),
            ...cuts.map((c, i) => el("p", "", `割集 ${i + 1}（${c.length} 项）：${c.map(k => m.nodes.get(k)?.label || k).join(" ＋ ")}`))
          )
        ));
      }
    } else if (state.argSub === "field" && graph.field) {
      const f = graph.field;
      canvas.append(el("h4", "", f.title), el("p", "muted", f.note));
      const grid = el("div", "field-grid");
      grid.style.gridTemplateColumns = `130px repeat(${f.columns.length}, minmax(0, 1fr))`;
      grid.append(el("div", "field-head", ""));
      f.columns.forEach(c => grid.append(el("div", "field-head", c)));
      f.rows.forEach((r, y) => {
        grid.append(el("div", "field-head", r));
        f.columns.forEach((_, x) => {
          const cell = el("div", "field-cell");
          (graph.sources || []).filter(s => s.x === x && s.y === y).forEach(s => {
            const b = el("button", "mini-chip v-" + (values.get(s.id) ?? 2), s.label);
            b.type = "button";
            b.onclick = () => { state.focus = s.id; renderAct3(host); };
            cell.append(b);
          });
          grid.append(cell);
        });
      });
      canvas.append(grid);
    } else if (state.argSub === "illustration" && arg.illustration) {
      canvas.append(renderPlate(arg.illustration));
    } else if (state.argSub === "phrases" && arg.phrases) {
      const ph = arg.phrases;
      canvas.append(el("h4", "", ph.title), el("p", "muted", ph.take));
      const table = el("table", "sens-table");
      const head = table.createTHead().insertRow();
      head.append(el("th", "", "比较维度"), el("th", "", ph.sides[0]), el("th", "", ph.sides[1]), el("th", "", "对读发现"));
      const body = table.createTBody();
      const cell = side => {
        const ref = arg.refs[side.ref];
        return el("td", "", side.quote ? el("div", "", `“${side.quote}”`) : "",
          el("div", "muted", side.gloss),
          ref ? referenceButton(`PDF ${ref.p} ↗`, () => openRef({...ref, q: side.quote || ref.q})) : ""
        );
      };
      for (const row of ph.rows) {
        const tr = body.insertRow();
        tr.append(
          el("td", "", el("strong", "", row.name)),
          cell(row.a), cell(row.b),
          el("td", "", row.finding)
        );
      }
      canvas.append(el("div", "table-scroll", table), el("p", "d-meta", "边界：" + ph.limit));
    } else if (state.argSub === "contrast" && arg.contrast) {
      const ct = arg.contrast;
      canvas.append(
        el("h4", "", ct.title || "两种产生相同可见结果的假想情境"),
        el("p", "muted", ct.seen ? `共同可见结果：${ct.seen}` : ""),
        el("div", "grid-2", ...(ct.scenarios || []).map(sc =>
          el("div", "ref-box",
            el("span", "ref-loc", sc.label || sc.name || "竞争情境"),
            el("p", "", sc.story || sc.detail || ""),
            sc.implication ? el("div", "muted", `推论后果：${sc.implication}`) : ""
          )
        )),
        ct.test ? el("p", "confront-ask", el("strong", "", "怎样区分这两种情境："), ct.test) : ""
      );
    } else if (state.argSub === "argdown") {
      const copyBtn = el("button", "btn-ghost", "复制 .argdown");
      copyBtn.type = "button";
      copyBtn.onclick = async () => {
        try {
          await navigator.clipboard.writeText(arg.argdown);
          toast("已复制 Argdown 源码");
        } catch {
          toast("无法访问剪贴板。可直接选取源码。");
        }
      };
      canvas.append(
        el("div", "panel-head", el("p", "muted", "标准纯文本 Argdown 表达，可用于版本对照与共享。"), copyBtn),
        el("pre", "argdown-pre", arg.argdown || "")
      );
    }

    // Right Inspector
    const node = m.nodes.get(state.focus);
    const val = values.get(state.focus) ?? 2;
    const isRule = Boolean(node?.from);
    const isClaim = m.incoming.has(state.focus);
    const toggleBtn = el("button", "btn-primary",
      state.off.has(state.focus)
        ? (isClaim ? "解除此判断的质疑" : isRule ? "恢复此推法" : "放回此材料")
        : (isClaim ? "质疑此判断（设为有争议）" : isRule ? "暂停此推法" : "拿掉此材料")
    );
    toggleBtn.type = "button";
    toggleBtn.style.cssText = "width:100%;margin:10px 0;";
    toggleBtn.onclick = () => {
      if (state.off.has(state.focus)) state.off.delete(state.focus);
      else state.off.add(state.focus);
      renderAct3(host);
    };

    const refs = (node?.refs || []).map(rid => arg.refs[rid]).filter(Boolean).map(ref =>
      el("div", "ref-box", referenceButton(`PDF ${ref.p} ↗`, () => openRef(ref)), " ", ref.q)
    );

    const relChallenges = (graph.challenges || []).filter(c => c.target === state.focus).map(c =>
      el("div", "challenge-box",
        el("strong", "", `质疑：${c.label}`),
        el("p", "", c.why),
        c.test ? el("p", "d-meta", `区分检验：${c.test}`) : "",
        ...(c.refs || []).map(id => arg.refs[id]).filter(Boolean).map(ref =>
          referenceButton(`PDF ${ref.p} ↗`, () => openRef(ref)))
      )
    );

    const inspector = el("aside", "card inspector",
      el("div", "",
        el("span", `status-badge v-${val}`, STATUS_LABEL[val]), " ",
        el("span", "pill", isRule ? "推理规则" : (node?.kind || "节点"))
      ),
      el("h3", "", node?.label || ""),
      el("p", "", node?.detail || node?.warrant || ""),
      toggleBtn,
      ...refs,
      ...relChallenges,
      graph.boundary ? el("p", "d-meta", `论证边界：${graph.boundary}`) : "",
      arg.review ? el("details", "source-review", el("summary", "", "核读范围"), el("p", "", arg.review)) : ""
    );

    parts.push(el("div", "lab-layout", mainCard, inspector));
  }

  // Part B: "只看……" Narrow-Evidence Thought Experiments
  if (probes.length) {
    const probeCard = el("div", "card");
    renderNarrowProbe(probeCard, {
      probes,
      probeIndex: state.probeIndex,
      narrowed: state.probeNarrowed,
      onSelectProbe: i => { state.probeIndex = i; state.probeNarrowed = false; renderAct3(host); },
      onToggleNarrow: () => { state.probeNarrowed = !state.probeNarrowed; renderAct3(host); },
      openRef, renderPlate,
    });
    parts.push(probeCard);
  }

  host.replaceChildren(...parts);
}

/* ==================== ACT IV ==================== */
function renderAct4(host) {
  const parts = [el("div", "act-header", el("h2", "", "在原图与假想情境中推演"))];
  const lab = state.mono.act4_labs.nativeLab;
  if (lab) {
    const work = {lab};
    const openPage = (p, q) => openRef({p, q});
    const focus = {};
    const plate = renderPlate(lab.figure, focus);
    const experiment = el("section");
    if (lab.type === "cast") drawCast(experiment, {work, openPage, plain: false});
    else drawRoles(experiment, {work, openPage, focus: focus.draw, plain: false});
    parts.push(el("div", "card",
      el("h3", "", lab.title),
      el("p", "muted", lab.intro),
      el("div", "reference-with-plate", plate, experiment),
      el("p", "", lab.insight),
      el("details", "source-review",
        el("summary", "", "逐句核对推演依据"),
        ...lab.refs.map(ref => el("p", "",
          referenceButton(`PDF ${ref.p} ↗`, () => openRef(ref)), " ", ref.why
        )))
    ));
  }
  if ((state.mono.features || []).includes("ratio:zither")) {
    const caseStudy = el("div", "card reference-ratio");
    ratio(caseStudy, state.ratio);
    parts.push(caseStudy);
  }
  host.replaceChildren(...parts);
}

/* ==================== ACT V ==================== */
function renderAct5(host) {
  const ret = state.mono.act5_retention || {};
  const recalls = ret.recallQuestions || [];
  const myNotes = loadPersonalNotes(state.mono.id);

  // Structural Recall cards
  const recallCards = el("div", "grid-2", ...recalls.map(q => {
    const revealed = state.recallRevealed.has(q.id);
    const btn = el("button", revealed ? "btn-ghost" : "btn-primary", revealed ? "收起参考读法" : "核对参考读法与核心锚点");
    btn.type = "button";
    btn.onclick = () => {
      if (state.recallRevealed.has(q.id)) state.recallRevealed.delete(q.id);
      else state.recallRevealed.add(q.id);
      renderAct5(host);
    };
    const area = el("textarea", "recall-textarea");
    area.placeholder = "先写下你的理解，再展开参考读法。";
    area.setAttribute("aria-label", q.title);
    const answerKey = `recall:${q.id}`;
    area.value = state.drafts[answerKey] || "";
    area.oninput = () => recordDraft(answerKey, area.value);

    const feedback = revealed ? el("div", "confront-box",
      el("p", "", el("strong", "", "参考结构读法："), q.reading || ""),
      q.anchors?.length ? el("div", "", el("strong", "", "自查锚点（勾选你答到的点）："),
        ...q.anchors.map(a => {
          const box = el("input");
          box.type = "checkbox";
          const key = `recall:${q.id}:${a.id}`;
          box.checked = Boolean(state.drafts[key]);
          box.onchange = () => recordDraft(key, box.checked);
          return el("label", "anchor-item", box, a.text);
        })
      ) : "",
      q.errors?.length ? el("div", "challenge-box", el("strong", "", "最易踩的误推陷阱："),
        ...q.errors.map(e => el("div", "", "• " + e.text))
      ) : "",
      ...(q.refs || []).map(ref => referenceButton(`${ref.label} · PDF ${ref.p} ↗`, () => openRef(ref)))
    ) : "";

    return el("article", "d-card",
      el("span", "pill pill-teal", "合卷结构回想"),
      el("h4", "", q.title),
      el("p", "", q.prompt),
      area,
      btn,
      feedback
    );
  }));

  // Personal Judgment Composer
  const composer = el("div", "card");
  const kindSel = el("select", "role-select");
  ["我的新判断", "值得追查的新问题", "可迁移的方法"].forEach(k => kindSel.add(new Option(k, k)));
  const titleIn = el("input");
  titleIn.placeholder = "写下你读完本作后形成的新判断、新问题或新方法…";
  titleIn.style.cssText = "flex:1;padding:7px 10px;border-radius:8px;border:1px solid var(--line);min-width:220px;";
  const falsifyIn = el("input");
  falsifyIn.placeholder = "改判条件：出现什么新材料或反例时，你会修正这个判断？";
  falsifyIn.style.cssText = "width:100%;padding:7px 10px;border-radius:8px;border:1px solid var(--line);margin-top:8px;";
  kindSel.value = state.drafts.kind || kindSel.options[0].value;
  kindSel.setAttribute("aria-label", "判断类型");
  kindSel.onchange = () => recordDraft("kind", kindSel.value);
  titleIn.value = state.drafts.judgment || "";
  titleIn.setAttribute("aria-label", "我的判断");
  titleIn.oninput = () => recordDraft("judgment", titleIn.value);
  falsifyIn.value = state.drafts.falsify || "";
  falsifyIn.setAttribute("aria-label", "改判条件");
  falsifyIn.oninput = () => recordDraft("falsify", falsifyIn.value);
  const addBtn = el("button", "btn-primary", "保存判断");
  addBtn.type = "button";
  addBtn.onclick = () => {
    if (!titleIn.value.trim()) return;
    savePersonalNotes(state.mono.id, [
      { kind: kindSel.value, title: titleIn.value.trim(), falsify: falsifyIn.value.trim(), at: new Date().toLocaleString() },
      ...myNotes,
    ]);
    recordDraft("judgment", "");
    recordDraft("falsify", "");
    toast("已记录到你的个人研读档案");
    renderAct5(host);
  };
  const topRow = el("div", "", kindSel, titleIn, addBtn);
  topRow.style.cssText = "display:flex;gap:8px;flex-wrap:wrap;align-items:center;";
  composer.append(
    el("h3", "", "发展你自己的判断、新问题与新方法"),
    topRow,
    falsifyIn,
    myNotes.length ? el("div", "grid-2", ...myNotes.map(n =>
      el("div", "ref-box",
        el("span", "ref-loc", `${n.kind} · ${n.at}`),
        el("strong", "", n.title),
        n.falsify ? el("div", "muted", `改判条件：${n.falsify}`) : ""
      )
    )) : ""
  );

  const references = [...new Map((ret.references || []).map(ref => [ref.key, ref])).values()];
  const groundDrawer = el("details", "card",
    el("summary", "", `精选图读的原文出处 · ${references.length} 处`),
    ...references.map(ref => el("p", "mini-ref", referenceButton(`PDF ${ref.p} ↗`, () => openRef(ref)),
      " ", ref.why, el("em", "", ` “${ref.q}”`)))
  );

  host.replaceChildren(
    el("div", "act-header",
      el("div", "act-kicker", "ACT V · RETENTION, TRANSFER & FRONTIER"),
      el("h2", "", "记住结构、带走方法、发展自己的新认识"),
      el("p", "", "好的研读不止于读懂作者。先合卷检验你是否真正记住了全书骨架，再把提炼出的结构洞见与可复用方法转化为你自己的新问题。")
    ),
    recallCards,
    composer,
    groundDrawer
  );
}

function renderMonograph() {
  const stage = $("#monographStage");
  if (!state.mono) return;
  const s1 = el("section", "act-section"); s1.id = "act-1";
  const s2 = el("section", "act-section"); s2.id = "act-2";
  const s3 = el("section", "act-section"); s3.id = "act-3";
  const s4 = el("section", "act-section"); s4.id = "act-4";
  const s5 = el("section", "act-section"); s5.id = "act-5";
  stage.replaceChildren(s1, s2, s3, s4, s5);
  renderAct1(s1);
  renderAct2(s2);
  renderAct3(s3);
  renderAct4(s4);
  renderAct5(s5);
}

function exportStudyMemo() {
  const m = state.mono;
  if (!m) return;
  const myNotes = loadPersonalNotes(m.id);
  const lines = [
    `# ${m.title} · Locus 研读备忘录`,
    "",
    `- 作者：${m.creator || "—"} | 领域：${m.domain || "—"}`,
    `- 核心问题：${m.question || "—"}`,
    `- 全篇综合：${m.thesis || "—"}`,
    "",
    "## 跨章张力弧",
    ...(m.act1_architecture?.tensionArcs || []).map(a => `- **${a.kind} · ${a.title}**：${a.result}（追问：${a.ask}）`),
    "",
    "## 我的合卷回想",
    ...(m.act5_retention.recallQuestions || []).filter(q => state.drafts[`recall:${q.id}`])
      .map(q => `- ${q.title}：${state.drafts[`recall:${q.id}`]}`),
    "",
    "## 我的新判断与新问题",
    ...(myNotes.length ? myNotes.map(n => `- [${n.kind}] ${n.title}（改判条件：${n.falsify || "待补充"}）`) : ["- （尚未记录个人笔记）"]),
  ];
  const blob = new Blob([lines.join("\n") + "\n"], { type: "text/markdown;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `${m.id}-study-memo.md`;
  a.click();
  toast("已导出个人研读备忘录 (.md)");
}

async function selectWork(workId) {
  state.mono = await apiGet(`/api/studio/monograph?id=${encodeURIComponent(workId)}`);
  state.arcId = state.mono.act1_architecture?.tensionArcs?.[0]?.id || null;
  state.chapterKey = null;
  state.lensThreadIdx = 0;
  state.lensNodeId = null;
  state.argIndex = 0;
  state.argSub = "tree";
  state.focus = state.mono.act3_hardKnots?.arguments?.[0]?.graph?.root || null;
  state.off = new Set();
  state.probeIndex = 0;
  state.probeNarrowed = false;
  state.ratio = {};
  state.recallRevealed = new Set();
  state.drafts = loadDrafts();

  const params = new URLSearchParams({id: workId});
  history.replaceState(null, "", `/studio/reference?${params}${location.hash}`);
  $("#currentWorkshop").href = `/studio?${params}`;
  renderWorkStrip();
  renderHero();
  renderActNav();
  renderMonograph();
}

async function boot(preferredId = null) {
  state.corpus = await apiGet("/api/studio/corpus");
  state.corpus.works = (state.corpus.works || []).filter(w => w.reference);
  const works = state.corpus.works;
  const qsId = preferredId || new URLSearchParams(location.search).get("id");
  const chosen = works.find(w => w.id === qsId)?.id || works[0]?.id;
  if (chosen) await selectWork(chosen);
  else $("#monographStage").textContent = "当前没有精选图读。打开研读工坊可导入新作品。";
}

$("#exportMemoBtn").onclick = exportStudyMemo;

boot().catch(err => {
  $("#monographStage").textContent = "加载失败：" + err.message;
});
