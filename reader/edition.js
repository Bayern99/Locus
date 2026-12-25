import { renderScene } from "./scene.js";
import { evidenceDesk } from "./evidence.js";
import { renderReason } from "./rehearse.js";
import { renderRoutes } from "./routes.js";
import { argumentStatus, renderMyArgument } from "./my-argument.js";
import { renderFrontispiece } from "./frontispiece.js";
import { renderExperiment } from "./experiment.js";
import { compileModel, STATUS_LABEL } from "./studio-logic.js";
import {
  applyEpistemicLayer,
  claimedLayer,
  createProvenanceDrawer,
  createReferenceResolver,
  renderBoundaryNote,
  renderEpistemicLegend,
  renderGeneratedAsset,
} from "./epistemic.js";
import { renderExhibit } from "./exhibits.js";
import {
  attachSelectionPopover,
  loadProbes,
  openInterjectModal,
  removeProbe,
  renderPartProbes,
} from "./interject.js";
import {
  renderMacroLandscape,
  renderRevisionDiff,
  renderRivalSwitcher,
  renderSemanticZoomBar,
  resolveLandscapePlacement,
} from "./landscape.js";
import { renderTheatreHome } from "./theatre-home.js";
import { renderWorkshop } from "./workshop.js";
import { renderConceptTheatre } from "./concept-view.js";

const $ = (id) => document.getElementById(id);
const reader = $("reader"),
  api = "/api/studio/";
const lang = {
  source: "原文",
  note: "精读",
  map: "论证脉络",
  chapter: "章综合",
  synthesis: "全篇综合",
  contradictions: "核对记",
  atlas: "精选图读",
};
const sourceStatus = {
  "notes-only": "据精读笔记 · 未附原件",
  "text-only": "据转写文本",
  "verified-original": "已核版次",
  unverified: "原件指纹待核",
};

let works = [],
  concepts = [],
  current,
  f,
  row,
  data,
  desk,
  drawer,
  session,
  page,
  key,
  tipTimer,
  pollTimer,
  notebookAgainst = "";
let enhanced = null,
  renderNotebook,
  renderResearch,
  renderLenses,
  renderOverview;
let activeScope = "home"; // "home" | "work" | "concept"
let viewMode = "immersive"; // "immersive" (default!) | "workshop"
let workshopTab = "dossier";
let xrayMode = false;
let rivalIndex = 0;
let conceptData = null;
let conceptSlug = "";
let cleanupSelectionPopover = null;
let activePartIndex = 0;
let activePartObserver = null;
let microFocusedPart = null;
let microReturnScrollY = null;
let microReturnOpener = null;
let workshopReturn = null;
let incomingConceptSlug = "";
let incomingRefParam = "";

const compatibility =
  "当前以兼容模式打开，可阅读现有作品，在「我的思路」导出个人记录。新编创和续读请在新版服务中启动。";
const num = (i) => String(i + 1).padStart(2, "0");

function el(tag, cls = "", ...children) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  e.append(...children.filter((x) => x != null && x !== false));
  return e;
}
function button(name, fn, cls = "ed-link") {
  const b = el("button", cls, name);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function anchor(name, href, cls = "ed-link") {
  const a = el("a", cls, name);
  a.href = href;
  return a;
}
const route = (id, edition = "", hash = "", extra = {}) => {
  const params = new URLSearchParams({ id });
  if (edition) params.set("edition", edition);
  if (extra.rival && Number(extra.rival) > 0) params.set("rival", String(extra.rival));
  if (extra.fromConcept) params.set("fromConcept", extra.fromConcept);
  if (extra.ref) params.set("ref", extra.ref);
  return "/studio?" + params.toString() + (hash ? "#" + hash : "");
};
const conceptRoute = (slug, edition = "", hash = "") =>
  "/studio?" + new URLSearchParams({ concept: slug, ...(edition && { edition }) }) + (hash ? "#" + hash : "");
const refURL = () => "/studio/reference?" + new URLSearchParams({ id: f.id });

function tip(t) {
  clearTimeout(tipTimer);
  $("tip").hidden = false;
  $("tip").textContent = t;
  tipTimer = setTimeout(() => ($("tip").hidden = true), 5500);
}
function read(k, def) {
  try {
    return JSON.parse(localStorage.getItem("edition:" + k)) ?? def;
  } catch {
    return def;
  }
}
function store(k, v) {
  try {
    localStorage.setItem("edition:" + k, JSON.stringify(v));
    return true;
  } catch {
    tip("浏览器无法保存，请导出当前判断。");
    return false;
  }
}
async function call(path, payload) {
  if (enhanced === false && payload) throw Error(compatibility);
  const res = await fetch(
    api + path,
    payload
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
      : { cache: "no-store" },
  );
  if (!res.ok) throw Error(await res.text());
  return res.json();
}
function modal(title) {
  const box = el("dialog", "ed-modal"),
    body = el("div", "ed-body");
  const close = () => box.close();
  box.append(el("header", "", el("h2", "", title), button("关闭", close)), body);
  box.onclose = () => box.remove();
  document.body.append(box);
  box.showModal();
  return { body, close, box };
}

// Dynamic Theme & Typography
const TYPO_CLASSES = ["typo-editorial-serif", "typo-poetic-spacious", "typo-archival-plate"];
function applyTheme(palette, typography) {
  const root = document.documentElement.style;
  const map = {
    paper: "--locus-paper",
    paperAlt: "--locus-paper-alt",
    ink: "--locus-ink",
    inkMuted: "--locus-ink-muted",
    accent: "--locus-accent",
    counter: "--locus-counter",
    voidTone: "--locus-void",
  };
  for (const [k, cssVar] of Object.entries(map)) {
    if (palette && typeof palette[k] === "string" && palette[k]) {
      root.setProperty(cssVar, palette[k]);
    } else {
      root.removeProperty(cssVar);
    }
  }
  document.body.classList.remove(...TYPO_CLASSES);
  const cls = typography ? `typo-${typography}` : "typo-editorial-serif";
  if (TYPO_CLASSES.includes(cls)) document.body.classList.add(cls);
  window.dispatchEvent(new CustomEvent("locus:themechange", { detail: { palette: palette || {}, typography: typography || "editorial-serif" } }));
}

function resetTheme() {
  const root = document.documentElement.style;
  for (const cssVar of [
    "--locus-paper",
    "--locus-paper-alt",
    "--locus-ink",
    "--locus-ink-muted",
    "--locus-accent",
    "--locus-counter",
    "--locus-void",
  ]) {
    root.removeProperty(cssVar);
  }
  document.body.classList.remove(...TYPO_CLASSES);
  reader.classList.remove("ep-xray-active", "zoom-macro", "zoom-meso", "zoom-micro");
}

function syncXrayClass() {
  reader.classList.toggle("ep-xray-active", Boolean(xrayMode));
}

// Journey Breadcrumb Trail (persisted in localStorage under "edition:trail")
function recordTrail(item) {
  if (!item?.url) return;
  const trail = read("trail", []);
  const filtered = trail.filter((x) => !(x.kind === item.kind && x.id === item.id && x.part === item.part));
  filtered.push({ ...item, at: new Date().toISOString() });
  store("trail", filtered.slice(-8));
  renderTrail();
}

function renderTrail() {
  const nav = $("journey-trail");
  if (!nav) return;
  const trail = read("trail", []);
  if (activeScope === "home" && !trail.length) {
    nav.replaceChildren();
    return;
  }
  const nodes = [];
  if (activeScope !== "home") {
    nodes.push(anchor("剧场大厅", "/studio", "ed-trail-chip"));
  }
  const visible = trail.slice(-4);
  visible.forEach((step, idx) => {
    if (nodes.length) nodes.push(el("span", "ed-trail-sep", "›"));
    const label = step.part ? `${step.title} · ${step.part}` : step.title;
    const chip = anchor(label, step.url, "ed-trail-chip");
    chip.title = label;
    if (idx === visible.length - 1 && activeScope !== "home") chip.setAttribute("aria-current", "location");
    nodes.push(chip);
  });
  nav.replaceChildren(...nodes);
}

// Dual-Mode Switcher
function renderModeSwitch() {
  const box = $("mode-switch");
  if (!box) return;
  if (activeScope === "home") {
    box.hidden = true;
    box.replaceChildren();
    return;
  }
  box.hidden = false;
  const immersiveBtn = button(
    "沉浸阅读",
    () => {
      if (viewMode === "immersive") return;
      returnFromWorkshop();
    },
    "ed-mode-btn",
  );
  immersiveBtn.setAttribute("aria-pressed", String(viewMode === "immersive"));
  const workshopBtn = button(
    "编辑工坊",
    () => {
      if (viewMode === "workshop") return;
      enterWorkshop(activePartIndex, workshopTab);
    },
    "ed-mode-btn",
  );
  workshopBtn.setAttribute("aria-pressed", String(viewMode === "workshop"));
  box.replaceChildren(immersiveBtn, workshopBtn);
}

const sectionTitle = (k) => f.sections.find((s) => s.id === k)?.title || k;
const status = () => sourceStatus[f.sourceStatus] || "档案";

function proofButton(r, excerpt = "", long = false) {
  const p = f.references[r];
  if (!p) return null;
  const desc = p.locator.startsWith(lang[p.kind]) ? p.locator : (lang[p.kind] || "材料") + " · " + p.locator;
  const label = long ? desc : p.page ? lang[p.kind] + " " + p.page : lang[p.kind] + (p.lines ? " " + p.lines[0] + " 行" : "");
  const b = button(label + " ↗", () => inspectRef(r, excerpt), "ed-cite");
  b.title = desc + "\n" + p.text.slice(0, 260);
  return b;
}

function references(keys) {
  return el("span", "ed-refs", ...Array.from(new Set(keys)).map((k) => proofButton(k)));
}

function prose(text, cls = "ed-prose") {
  return el("p", cls, text);
}

function fold(title, ...items) {
  return el("details", "ed-fold", el("summary", "", title), ...items);
}

function downloadable(name, content) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/plain;charset=utf-8" }));
  const link = anchor("", url);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function inspectRef(refToken, excerpt = "", meta = {}) {
  if (drawer) drawer.inspect(refToken, excerpt, meta);
  else desk?.inspect?.(refToken, excerpt);
}

function openFigure(figToken, meta = {}) {
  if (drawer) drawer.openFigure(figToken, meta);
  else desk?.figure?.(figToken);
}

function shelf() {
  const { body, close } = modal("馆藏与概念");
  body.append(
    el("div", "ed-actions", anchor("回到剧场大厅", "/studio", "ed-button")),
  );
  if (works.length) {
    body.append(el("h3", "", "馆藏作品"));
    for (const w of works) {
      body.append(
        anchor(
          el("span", "", el("small", "", w.creator + " · " + w.counts.sections + " 节" + (w.composed ? " · 已编创" : "")), el("strong", "", w.title)),
          route(w.id),
          "ed-work",
        ),
      );
    }
  }
  if (concepts.length) {
    body.append(el("h3", "", "跨书 Concept 研读"));
    for (const c of concepts) {
      const slug = c.slug || c.id;
      body.append(
        anchor(
          el("span", "", el("small", "", (c.works || []).join(" · ") || "概念剧场"), el("strong", "", c.title || slug)),
          conceptRoute(slug),
          "ed-work",
        ),
      );
    }
  }
  body.append(
    el(
      "div",
      "ed-actions",
      button(
        "扫描精读档案",
        async () => {
          try {
            await call("compile", {});
            works = (await call("corpus")).works;
            close();
            shelf();
            tip("已扫描档案。");
          } catch (e) {
            tip(e.message);
          }
        },
        "ed-button",
      ),
      button("导入文本", () => {
        close();
        ingest();
      }),
    ),
    prose("可将有 checkpoint.json 的精读目录放进 palace/readings/，或在剧场大厅关联外部研究目录。", "ed-caption"),
    el(
      "footer",
      "ed-actions",
      anchor("参考旧版 ↗", "/studio/reference"),
      anchor("原版图读 ↗", "/atlas"),
      anchor("专题推理 ↗", "/inquiry"),
      anchor("原书档案 ↗", "/works"),
      anchor("地标专题 ↗", "/"),
    ),
  );
}

function ingest() {
  const { body } = modal("导入文本");
  const inputs = {};
  for (const [k, t] of [
    ["title", "标题"],
    ["creator", "作者"],
    ["markdown", "Markdown 或纯文本"],
  ]) {
    inputs[k] = el(k === "markdown" ? "textarea" : "input");
    body.append(el("label", "ed-label", t, inputs[k]));
  }
  body.append(prose("保存原文和行号。导入状态为待精读。", "ed-caption"));
  const error = el("p", "ed-error");
  body.append(
    error,
    button(
      "保存到本机",
      async () => {
        try {
          const x = await call("ingest", Object.fromEntries(Object.entries(inputs).map(([k, e]) => [k, e.value])));
          location.assign(route(x.id));
        } catch (e) {
          error.textContent = e.message;
        }
      },
      "ed-button",
    ),
  );
}

function saveState() {
  if (key && session) store(key, session);
}
function getPart(i) {
  return (session.parts[i] ??= { visual: {}, reason: {}, draft: "", revise: "", trial: "" });
}
function partTarget() {
  const match = /^p(\d+)(?:-claim-([A-Za-z0-9_-]+))?$/.exec(page);
  return match ? { index: Number(match[1]) - 1, claim: match[2] || "" } : null;
}
const partIndex = () => partTarget()?.index ?? null;

function stateContext() {
  const i = partIndex();
  if (i != null && data?.parts?.[i]) {
    const s = getPart(i),
      part = data.parts[i],
      vis = part.visual,
      g = part.graph;
    if (!vis?.items || !g?.root) return part.title || "";
    const model = compileModel(g),
      off = new Set(s.reason.off || []),
      out = model.run(off);
    const item = vis.items.find((x) => x.id === s.visual.item);
    return [
      part.title,
      vis.views?.[s.visual.view || 0]?.label,
      item?.label,
      ...Array.from(off, (k) => model.nodes.get(k)?.label)
        .filter(Boolean)
        .map((label) => "已暂停或质疑 " + label),
      "本图中的" + model.nodes.get(g.root).label + "：" + STATUS_LABEL[out.get(g.root)],
    ]
      .filter(Boolean)
      .join(" · ");
  }
  if (page === "lab" && data?.experiment)
    return [data.experiment.title, ...(session.lab.selected || []).map((idx) => "假想发现 " + data.experiment.tests[idx].label)].join(" · ");
  if (page === "return" && data?.links) return data.links[session.pair || 0]?.title || "重读全篇";
  if (page === "mine" && data?.parts) {
    const statusText = argumentStatus(data, session);
    return [
      "我的推论",
      statusText,
      ...data.parts.flatMap((p, idx) => {
        if (!p.graph?.root) return [];
        const model = compileModel(p.graph);
        return (getPart(idx).reason.off || []).map((k) => "第" + num(idx) + "节已暂停或质疑 " + model.nodes.get(k)?.label);
      }),
    ]
      .filter(Boolean)
      .join(" · ");
  }
  return "";
}

function suspended(record) {
  const states = record
    ? record.snapshot?.reasons || { [record.index]: record.snapshot?.reason }
    : Object.fromEntries(Object.entries(session?.parts || {}).map(([index, part]) => [index, part.reason]));
  return Object.fromEntries(
    Object.entries(states)
      .filter(([index, reason]) => Number.isInteger(Number(index)) && reason?.off?.length)
      .map(([index, reason]) => [Number(index) + 1, reason.off]),
  );
}

function personalReadings() {
  if (!f) return [];
  return read("branches:" + f.id, [])
    .filter((branch) => branch.whole)
    .map((branch) => ({
      id: branch.edition,
      title: branch.title || branch.question,
      at: branch.started,
      visibility: "personal",
    }));
}

function rememberBranch(j) {
  if (!j.wid || !j.edition) return;
  const k = "branches:" + j.wid,
    branches = read(k, []);
  const previous = branches.find((branch) => branch.edition === j.edition);
  const whole = Boolean(j.whole || j.input?.whole);
  if (!previous || (whole && !previous.whole)) {
    const saved = { edition: j.edition, question: j.question || "", whole, started: j.started || new Date().toISOString() };
    store(k, [saved, ...branches.filter((branch) => branch.edition !== j.edition)]);
  }
}

function pending(j) {
  clearTimeout(pollTimer);
  store("job", j);
  const box = $("activity");
  if (!j) {
    box.replaceChildren();
    return;
  }
  const show = (msg, btn) => box.replaceChildren(el("div", "", el("span", "", msg), btn));
  const isConcept = j.scope === "concept" || Boolean(j.slug);
  if (j.state === "ready") {
    if (!isConcept && j.question) rememberBranch(j);
    const targetUrl = isConcept ? conceptRoute(j.slug || j.wid, j.edition || "") : route(j.wid, j.edition);
    show(
      isConcept ? "已完成跨书概念编创" : j.whole || j.input?.whole ? "已完成个人全篇读法" : "已完成编创与对读",
      el(
        "span",
        "ed-actions",
        button("打开研读", () => {
          pending(null);
          location.href = targetUrl;
        }),
        button("收起", () => pending(null)),
      ),
    );
    return;
  }
  if (j.state === "error") {
    show(
      j.message || "编创任务失败",
      el(
        "span",
        "ed-actions",
        j.input ? button("重试", () => submit(j.input, j.scope || "work").catch((e) => tip(e.message))) : null,
        button("关闭", () => pending(null)),
      ),
    );
    return;
  }
  const preview = j.hasPreview
    ? f && j.wid === f.id
      ? button("先看选段", () => peek(j))
      : !isConcept && j.wid
        ? anchor("前往本作", route(j.wid))
        : null
    : null;
  const stop = j.stopping
    ? el("small", "", "本次调用结束后暂停")
    : button("暂停", async () => {
        try {
          pending({ ...j, ...(await call("job", { job: j.job, action: "stop" })) });
        } catch (e) {
          tip(e.message);
        }
      });
  const stageLabel = isConcept ? "概念编创" : j.whole || j.input?.whole ? "重读全篇" : j.question ? "续读" : "全篇";
  show(
    `${stageLabel} · ${j.message || "正在读取"} · 已完成 ${j.steps || 0} 步`,
    el("span", "ed-actions", preview, stop),
  );
  pollTimer = setTimeout(async () => {
    try {
      pending({ ...j, ...(await call("job", { job: j.job })) });
    } catch {
      show("连接暂时中断", button("继续查看进度", () => pending(j)));
    }
  }, 2600);
}

async function peek(job) {
  try {
    const draft = await call("job", { job: job.job, action: "preview" });
    if (f && draft.fingerprint && draft.fingerprint !== f.fingerprint) {
      tip("任务状态已更新。");
      return;
    }
    const { body } = modal("预览选段");
    if (!draft.steps) {
      body.append(prose("分批通读的线索，尚待对照原文复核。", "ed-caption"));
      for (const k of Object.keys(draft)
        .filter((k) => k.startsWith("batch-"))
        .sort((a, b) => +a.slice(6) - +b.slice(6))) {
        body.append(fold("第 " + k.slice(6) + " 批", ...draft[k].map((p) => el("div", "", prose(p.thought), references(p.refs)))));
      }
      return;
    }
    body.append(prose(draft.question));
    draft.steps.forEach((step, i) => {
      const part = draft[i],
        d = fold(step.title + (part ? " · 已对读" : " · 编创中"), references(step.refs));
      body.append(d);
      if (part) {
        if (part.exhibit) renderExhibit(d, part.exhibit, { onInspectRef: inspectRef, onOpenFigure: openFigure });
        else if (part.visual) renderScene(d, part.visual, { figures: f.figures, inspect: inspectRef, figure: openFigure });
        for (const line of part.paragraphs || []) d.append(prose(line.text), references(line.refs));
      }
    });
  } catch (e) {
    tip(e.message);
  }
}

async function submit(input, scope = "work") {
  const endpoint = scope === "concept" ? "concept/compose" : "compose";
  const j = await call(endpoint, input);
  pending({ ...j, input, scope, question: input.question || "", wid: input.id || input.slug || input.concept || "" });
}

function bookmarks() {
  return f ? read("marks:" + f.fingerprint, []) : [];
}
function pin(id) {
  if (!f) return false;
  const ids = new Set(bookmarks());
  if (ids.has(id)) ids.delete(id);
  else if (ids.size < 4) ids.add(id);
  else return false;
  store("marks:" + f.fingerprint, [...ids]);
  tools();
  return true;
}

function compose({ ref = "", seed = "", initial = false, related = [], record = null, whole = false, figure = "", entry = "", against = "", lens, scene = null, context } = {}) {
  if (enhanced === false) {
    tip(compatibility);
    return;
  }
  const { body, close } = modal(initial ? "编创全篇" : "带着问题研读");
  const input = { id: f.id, fingerprint: f.fingerprint };
  const error = el("p", "ed-error");
  error.setAttribute("role", "status");
  let question,
    couldReadWhole = null;
  const submitButton = button(
    "发送编创",
    async () => {
      if (question && !question.value.trim()) {
        error.textContent = "请写下问题。";
        question.focus();
        return;
      }
      const payload = { ...input };
      if (question) payload.question = question.value.trim();
      if (couldReadWhole?.()) {
        Object.assign(payload, { whole: true, off: suspended(record) });
        if (figure) payload.figure = figure;
        if (entry) payload.entry = entry;
        if (against) payload.against = against;
        if (Number.isInteger(lens)) payload.lens = lens;
      }
      submitButton.disabled = true;
      error.textContent = "";
      try {
        await submit(payload, "work");
        close();
      } catch (e) {
        error.textContent = e.message;
        submitButton.disabled = false;
      }
    },
    "ed-button",
  );
  if (initial) {
    body.append(prose("通读精读资料后，自主策划视觉地形、每节互动图台与正文论述，并经过实渲自检与依据核对。"));
  } else {
    const edition = record?.version ?? row?.id ?? "";
    const conditions = (record?.context ?? context ?? stateContext()).slice(0, 2200);
    const i = record ? record.index : scene ?? partIndex();
    const refs = [...new Set([ref, ...related])].filter((r) => f.references[r]).slice(0, 4);
    Object.assign(input, { ref: refs[0] || "", related: refs.slice(1), scene: i, edition, conditions });
    if (conditions) body.append(prose(conditions, "ed-caption"));
    if (figure && f.figures[figure]) body.append(prose("所选图版 · " + f.figures[figure].locator, "ed-caption"));
    for (const r of refs) body.append(fold(f.references[r].locator, prose(f.references[r].text)));
    question = el("textarea");
    const draft = "asking:" + key + ":" + (record?.at || entry || page) + ":" + refs.join() + ":" + figure + ":" + (Number.isInteger(lens) ? lens + ":" + seed : "") + ":" + against;
    question.maxLength = 2400;
    if (!seed && whole) {
      if (Object.keys(suspended(record)).length) seed = "暂缓这些推法或材料之后，哪些判断还有别的依据？请据此重新讲清整部作品。";
      else if (figure) seed = "从这幅图回看全篇。它显出了什么，又把哪些差别画在了一起？";
      else seed = "请从本作尚未展开、最值得深究的一处细节，重新理解整部作品。";
    }
    question.value = read(draft, seed).slice(0, question.maxLength);
    question.oninput = () => store(draft, question.value);
    body.append(el("label", "ed-label", "想检验的解释或问题", question));
    {
      const picker = el("fieldset", "ed-mode-picker", el("legend", "", "用这个问题做什么"));
      const choices =
        figure || entry || against || Number.isInteger(lens)
          ? [["whole", "从这里重读全篇"]]
          : [
              ["local", "就这处继续读"],
              ["whole", "从这里重读全篇"],
            ];
      let selected;
      for (const [value, label] of choices) {
        const option = el("input");
        option.type = "radio";
        option.name = "reading-length";
        option.value = value;
        option.checked = whole || choices.length === 1 ? value === "whole" : value === "local";
        if (value === "whole") selected = option;
        picker.append(el("label", "", option, label));
      }
      const warning = prose("将另编一份个人全篇读法，保留旧版并在新版提供前后变化对照。", "ed-caption");
      const update = () => {
        warning.hidden = !selected.checked;
        submitButton.textContent = selected.checked ? "发送问题并重编全篇" : "发送继续研读";
      };
      couldReadWhole = () => selected.checked;
      picker.addEventListener("change", update);
      update();
      body.append(picker, warning);
    }
  }
  body.append(prose("将使用模型（" + (current?.model || "Pi") + "）基于本地精读、原文与图版生成；已完成的步骤会缓存在本机。", "ed-caption"), error, submitButton);
  question?.focus();
}

function go(hash) {
  location.hash = hash;
}
function journal() {
  return f ? read("records:" + f.id, []) : [];
}
function saveRecord(thought, reason, refs, index, prompt, context = stateContext(), lens) {
  if (!thought.trim()) {
    tip("先写下自己的判断。");
    return;
  }
  const activeReadingObj = getActiveReading?.() || data;
  const recordPage = page && /^(?:home|return|lab|mine|routes|notebook|p\d+(?:-claim-[A-Za-z0-9_-]+)?|lens-\d+-\d+)$/.test(page)
    ? page
    : index != null
      ? "p" + (index + 1)
      : "home";
  const list = journal(),
    snapshot = index != null ? { ...getPartForActiveReading(index) } : { lab: session.lab, pair: session.pair };
  snapshot.reasons = (data?.parts || []).map((_, step) => session.parts[step]?.reason || {});
  if (Number.isInteger(lens)) snapshot.lenses = session.lenses;
  if (recordPage === "mine") snapshot.derivation = session.derivation;
  const cleanRefs = [...new Set((refs || []).map((r) => (typeof r === "string" && r.includes(":") ? r.split(":").pop() : r)).filter((r) => r && f?.references?.[r]))];
  list.unshift({
    fingerprint: f.fingerprint,
    version: row?.id || "",
    at: new Date().toISOString(),
    page: recordPage,
    index,
    title: index != null ? (activeReadingObj?.parts?.[index]?.title || data?.parts?.[index]?.title || f.title) : current.lenses?.[lens]?.title || data?.title || f.title,
    thought,
    reason,
    prompt,
    refs: cleanRefs,
    context,
    lens,
    snapshot,
  });
  const saved = store("records:" + f.id, list);
  if (saved) tip("已保存这次判断和当时的条件。");
  return saved;
}

// Preserved backup validation & import/export (100% compatible with v1)
const backupLimit = 6 * 1024 * 1024;
const editionToken = /^[a-f0-9]{40}$/;
const archiveHash = /^[a-f0-9]{64}$/;
const refToken = /^[a-z][a-f0-9]{12}(?:-[0-9]{1,5})?$/;
const stateKey = /^[A-Za-z0-9_-]{1,80}$/;
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const isIndex = (value) => Number.isInteger(value) && value >= 0 && value < 200;
function backupCheck(valid, message = "个人记录的内容或格式不完整。") {
  if (!valid) throw Error(message);
}
function boundedList(value, limit, parse) {
  backupCheck(Array.isArray(value) && value.length <= limit);
  return value.map(parse);
}
function backupText(value, limit = 60000) {
  backupCheck(typeof value === "string" && value.length <= limit);
  return value;
}
function backupId(value, pattern) {
  backupCheck(typeof value === "string" && pattern.test(value));
  return value;
}
function backupIndex(value) {
  backupCheck(isIndex(value));
  return value;
}
function backupFlag(value) {
  backupCheck(typeof value === "boolean");
  return value;
}
function backupFields(value, fields) {
  backupCheck(isObject(value));
  return Object.fromEntries(
    Object.entries(fields)
      .filter(([name]) => Object.hasOwn(value, name) && value[name] != null)
      .map(([name, parse]) => [name, parse(value[name])]),
  );
}
function backupSteps(value, parse) {
  backupCheck(isObject(value) || Array.isArray(value));
  return Object.fromEntries(
    Object.entries(value).map(([step, state]) => {
      backupCheck(/^\d{1,3}$/.test(step) && isIndex(Number(step)));
      return [step, parse(state)];
    }),
  );
}
const backupReason = (value) => backupFields(value, { off: (rows) => boundedList(rows, 100, (id) => backupId(id, stateKey)), focus: (id) => backupId(id, stateKey) });
const backupVisual = (value) => backupFields(value, { view: backupIndex, previous: backupIndex, item: (id) => backupId(id, stateKey) });
const backupLab = (value) => backupFields(value, { selected: (rows) => boundedList(rows, 20, backupIndex), previous: (rows) => boundedList(rows, 20, backupIndex), focus: (id) => backupId(id, stateKey) });
const backupDraft = (value) => backupFields(value, { draft: backupText, revise: backupText, trial: backupText, body: backupText });
function backupDerivation(value) {
  return backupFields(value, {
    thought: backupText,
    condition: backupText,
    activeReason: backupIndex,
    pickPart: backupIndex,
    reasons: (rows) =>
      boundedList(rows, 2, (reason) =>
        backupFields(reason, {
          method: backupText,
          premises: (items) =>
            boundedList(items, 80, (item) => {
              backupCheck(isObject(item) && isIndex(item.part));
              return { part: item.part, id: backupId(item.id, stateKey) };
            }),
        }),
      ),
  });
}
function backupLenses(value) {
  backupCheck(isObject(value));
  return Object.fromEntries(
    Object.entries(value).map(([id, steps]) => {
      backupCheck(stateKey.test(id) && !["__proto__", "constructor", "prototype"].includes(id));
      return [id, boundedList(steps, 200, (step) => (step === null ? null : backupFields(step, { selected: backupIndex, draft: backupText })))];
    }),
  );
}
function backupSnapshot(value) {
  return backupFields(value, {
    ...Object.fromEntries(["draft", "revise", "trial"].map((name) => [name, backupText])),
    visual: backupVisual,
    reason: backupReason,
    lab: backupLab,
    pair: backupIndex,
    graphOpen: backupFlag,
    reasons: (rows) => backupSteps(rows, backupReason),
    derivation: backupDerivation,
    lenses: backupLenses,
  });
}
function backupSession(value) {
  const s = backupFields(value, {
    parts: (rows) => backupSteps(rows, (item) => ({ visual: {}, reason: {}, ...backupSnapshot(item) })),
    lab: backupLab,
    position: backupIndex,
    pair: backupIndex,
    markDraft: backupDraft,
    labDraft: backupDraft,
    routes: (routes) => backupFields(routes, { chapter: backupText, step: backupIndex }),
    derivation: backupDerivation,
    lenses: backupLenses,
  });
  for (const [name, draft] of Object.entries(value)) {
    if (/^(?:return\d{0,3}|home|lab|mine|routes)Draft$/.test(name)) s[name] = backupDraft(draft);
  }
  return { parts: {}, lab: {}, ...s };
}
function backupRecord(value) {
  backupCheck(isObject(value) && Number.isFinite(Date.parse(value.at)));
  backupCheck(typeof value.version === "string" && (value.version === "" || editionToken.test(value.version)));
  backupCheck(value.index == null || isIndex(value.index));
  backupCheck(typeof value.page === "string" && /^(?:home|return|lab|mine|routes|notebook|p\d+(?:-claim-[A-Za-z0-9_-]+)?|lens-\d+-\d+)$/.test(value.page));
  return {
    fingerprint: backupId(value.fingerprint, archiveHash),
    version: value.version,
    at: backupText(value.at, 80),
    page: value.page,
    index: value.index ?? null,
    title: backupText(value.title, 6000),
    thought: backupText(value.thought),
    reason: backupText(value.reason ?? ""),
    prompt: backupText(value.prompt ?? ""),
    context: backupText(value.context ?? ""),
    refs: [...new Set(boundedList(value.refs, 300, (id) => backupId(id, refToken)))],
    snapshot: backupSnapshot(value.snapshot),
    ...(value.lens != null && { lens: backupIndex(value.lens) }),
  };
}
function backupBranch(value) {
  backupCheck(isObject(value));
  return {
    edition: backupId(value.edition, editionToken),
    question: backupText(value.question, 2400),
    whole: value.whole === true,
    started: backupText(value.started ?? "", 80),
    ...(typeof value.title === "string" && { title: backupText(value.title, 6000) }),
  };
}
function addedOnly(existing, incoming, identity) {
  const seen = new Set(existing.map(identity));
  return incoming.filter((item) => {
    const id = identity(item);
    if (seen.has(id)) return false;
    seen.add(id);
    return true;
  });
}
function writeBackup(changes) {
  const written = [];
  try {
    for (const [k, value] of changes) {
      const name = "edition:" + k,
        before = localStorage.getItem(name);
      localStorage.setItem(name, JSON.stringify(value));
      written.push([name, before]);
    }
  } catch {
    for (const [name, before] of written.reverse()) {
      if (before === null) localStorage.removeItem(name);
      else localStorage.setItem(name, before);
    }
    throw Error("浏览器空间不足或禁止存储，未能导入。");
  }
}
async function importPersonal(file) {
  backupCheck(file?.size > 0 && file.size <= backupLimit, "请选择本工具导出的 JSON，文件不能超过 6 MiB。");
  let backup;
  try {
    backup = JSON.parse(await file.text());
  } catch {
    throw Error("文件不是可读的 JSON。");
  }
  backupCheck(isObject(backup) && typeof backup.work === "string");
  backupCheck(backup.work === f.id, "文件属于另一部作品。请切换到对应作品再导入。");
  if (backup.edition != null && backup.edition !== "") backupId(backup.edition, editionToken);
  if (backup.fingerprint != null) backupId(backup.fingerprint, archiveHash);
  const records = boundedList(backup.list, 2000, backupRecord);
  const branches = boundedList(backup.branches, 1000, backupBranch);
  const marks = boundedList(backup.marks, 4, (id) => backupId(id, refToken));
  const draft = backupSession(backup.session);
  const oldRecords = journal(),
    branchKey = "branches:" + f.id,
    oldBranches = read(branchKey, []);
  const recordId = (item) => JSON.stringify([item.fingerprint, item.version, item.at, item.page, item.thought, item.reason]);
  const newRecords = addedOnly(oldRecords, records, recordId);
  const newBranches = addedOnly(oldBranches, branches, (item) => item.edition);
  const oldMarks = bookmarks(),
    remaining = Math.max(0, 4 - oldMarks.length);
  const knownMarks = backup.fingerprint && backup.fingerprint !== f.fingerprint ? [] : marks.filter((id) => Object.hasOwn(f.references, id));
  const newMarks = addedOnly(oldMarks, knownMarks, (id) => id).slice(0, remaining);
  const sameDraft = backup.edition === row?.id && (!backup.fingerprint || backup.fingerprint === f.fingerprint);
  const installDraft = sameDraft && localStorage.getItem("edition:" + key) === null;
  const changes = [];
  if (newRecords.length) changes.push(["records:" + f.id, [...oldRecords, ...newRecords].sort((a, b) => Date.parse(b.at) - Date.parse(a.at))]);
  if (newBranches.length) changes.push([branchKey, [...oldBranches, ...newBranches]]);
  if (newMarks.length) changes.push(["marks:" + f.fingerprint, [...oldMarks, ...newMarks]]);
  if (installDraft) changes.push([key, draft]);
  writeBackup(changes);
  if (installDraft) session = draft;
  return (
    "新增 " +
    newRecords.length +
    " 条判断、" +
    newBranches.length +
    " 个研读链接、" +
    newMarks.length +
    " 处对读材料。" +
    (installDraft ? "已带入草稿。" : sameDraft ? "已保留当前浏览器中的同版草稿。" : "请在对应版本打开后导入草稿。") +
    (marks.length > newMarks.length ? " 已选过、无法定位或超出四处的材料没有重复加入。" : "")
  );
}

function backupControls(close, branches) {
  const select = el("input");
  select.type = "file";
  select.accept = ".json,application/json";
  const statusEl = el("p", "ed-caption");
  statusEl.setAttribute("role", "status");
  const confirm = button(
    "合并到这部作品",
    async () => {
      if (!select.files[0]) {
        statusEl.textContent = "请先选择个人记录 JSON。";
        return;
      }
      confirm.disabled = true;
      try {
        const report = await importPersonal(select.files[0]);
        close();
        tools();
        renderCurrent();
        notebook(undefined, report);
      } catch (error) {
        statusEl.textContent = error.message;
        confirm.disabled = false;
      }
    },
    "ed-button",
  );
  return el(
    "div",
    "",
    button(
      "导出个人记录",
      () =>
        downloadable(
          f.id + "-notes.json",
          JSON.stringify({ work: f.id, edition: row?.id, fingerprint: f.fingerprint, session, list: journal(), branches, marks: bookmarks() }, null, 2),
        ),
      "ed-button",
    ),
    fold(
      "从其他端口导入记录",
      prose("选择在另一端口导出的 JSON。已保存的判断和链接会合并，同版已有草稿保留在此浏览器。", "ed-caption"),
      el("label", "ed-label", "个人记录 JSON", select),
      confirm,
      statusEl,
    ),
  );
}

function notebook(ref, report = "") {
  if (!f) {
    shelf();
    return;
  }
  const { body, close } = modal("我的思路");
  const all = journal(),
    branches = read("branches:" + f.id, []);
  const list = typeof ref === "string" ? all.filter((x) => x.refs.includes(ref)) : all;
  if (list !== all) body.append(button("查看整部作品的记录 ↗", () => { close(); notebook(); }));
  const marks = bookmarks();
  if (row) body.append(button("用书中前提推一步 ↗", () => { close(); viewMode = "workshop"; workshopTab = "reasoning"; renderModeSwitch(); renderCurrent(); }));
  if (report) {
    const result = prose(report, "ed-caption");
    result.setAttribute("role", "status");
    body.append(result);
  }
  body.append(prose("记录保存在当前端口的浏览器空间，可连同本版草稿、出处和推演条件一起导出。", "ed-caption"), backupControls(close, branches));
  body.append(el("h3", "", "我的对读"));
  if (marks.length) {
    for (const id of marks) {
      body.append(fold(f.references[id].locator, prose(f.references[id].text), proofButton(id, "", true), button("移出对读", () => { pin(id); close(); notebook(); })));
    }
    const draft = (session.markDraft ??= {});
    body.append(
      field("把这些材料放在一起，我想到……", draft, "body"),
      el(
        "div",
        "ed-actions",
        button("记下这次对读", () => { if (!draft.body?.trim()) return; saveRecord(draft.body, "", marks, partIndex()); close(); notebook(); }, "ed-button"),
        button("带着这些材料继续读 ↗", () => { close(); compose({ ref: marks[0], seed: draft.body || "", related: marks.slice(1) }); }),
      ),
    );
  } else body.append(prose("在原文或精读段落旁选“加入我的对读”。可把四处材料带在一起，自己推想，或请模型从全书找新线索。", "ed-caption"));
  if (branches.length)
    body.append(el("h3", "", "继续研读的记录"), ...branches.map((b) => anchor((b.whole ? "全篇 · " : "续读 · ") + b.question + " ↗", route(f.id, b.edition), "ed-work")));
  if (!list.length) body.append(prose("在研读、对读或演练中写下判断，再点“保存这次判断”，这里就会保留当时的解释、条件和依据。"));
  for (const entry of list) {
    const stale = entry.fingerprint !== f.fingerprint || entry.refs.some((id) => !Object.hasOwn(f.references, id));
    const same = entry.version === (row?.id || "");
    const back = button("重看当时条件", () => {
      const draft = entry.index != null ? getPart(entry.index) : session;
      for (const k of ["visual", "reason", "lab", "pair", "derivation", "lenses"]) if (entry.snapshot[k] != null) draft[k] = entry.snapshot[k];
      if (entry.snapshot.reasons) for (const [step, value] of Object.entries(entry.snapshot.reasons)) if (value && data?.parts[step]) getPart(step).reason = value;
      if (entry.index != null) draft.graphOpen = true;
      saveState();
      close();
      if (entry.page === page) renderCurrent();
      else go(entry.page);
    });
    body.append(
      el(
        "section",
        "ed-record",
        el("small", "", entry.title + " · " + new Date(entry.at).toLocaleString()),
        prose(entry.thought),
        prose(entry.reason),
        prose(entry.context, "ed-caption"),
        stale ? prose("资料版次已变，原判断待重核。", "ed-error") : references(entry.refs),
        !stale
          ? el(
              "div",
              "ed-actions",
              same ? back : anchor("回到这一版", route(f.id, entry.version, entry.page)),
              button("以此追问", () => {
                close();
                compose({ ref: entry.refs[0], seed: entry.prompt || entry.thought + "\n" + entry.reason, related: [...new Set(entry.refs)].slice(1, 4), record: entry, lens: entry.lens });
              }),
            )
          : null,
      ),
    );
  }
}

function field(label, state, k) {
  const t = el("textarea");
  t.value = state[k] || "";
  t.rows = 3;
  t.oninput = () => {
    state[k] = t.value;
    saveState();
  };
  return el("label", "ed-label", label, t);
}

function writebox(index, refs, topic = "我的判断") {
  const s = index != null ? getPart(index) : (session[page + (page === "return" ? session.pair || 0 : "") + "Draft"] ??= {});
  const box = el("div", "ed-writing", field("我现在怎样解释", s, "draft"), field("什么发现会让我改判", s, "revise"));
  const actions = el(
    "div",
    "ed-actions",
    button("保存这次判断", () => saveRecord(s.draft || "", s.revise || "", refs, index), "ed-button"),
    button("用这个判断继续研读 ↗", () => compose({ ref: refs[0], seed: [s.draft, s.revise].filter(Boolean).join("\n"), related: [...new Set(refs)].slice(1, 4) })),
    button("看历次记录", notebook),
  );
  const d = fold(topic, box, actions);
  d.open = Boolean(s.draft || s.revise);
  return d;
}

function reviewNote(review) {
  if (!review) return null;
  const d = fold("查看对读意见" + (review.edits?.length ? "与 " + review.edits.length + " 处修订" : ""), prose(review.note || ""));
  for (const e of review.edits || []) d.append(el("section", "ed-record", prose("原稿　" + e.before), prose("改稿　" + e.text), prose(e.reason, "ed-caption")));
  return d;
}

function editionInfo() {
  if (!f) {
    shelf();
    return;
  }
  const { body } = modal("编创记录");
  body.append(prose(f.title + " · " + status()), prose(f.edition, "ed-caption"));
  if (row) {
    const calls = Object.values(row.calls || {});
    body.append(
      prose("研读版本 " + row.id.slice(0, 14) + " · 资料版本 " + (data?.fingerprint || f.fingerprint).slice(0, 14), "ed-caption"),
      calls.length ? prose("共 " + calls.length + " 步编创或复用记录。", "ed-caption") : null,
      reviewNote(data?.review),
    );
  }
  const versions = current?.versions || [];
  if (versions.length > 1)
    body.append(fold("历次全篇读法", ...versions.map((x) => anchor(x.title + " · " + new Date(x.at).toLocaleDateString(), route(f.id, x.id), "ed-work"))));
  body.append(
    el(
      "footer",
      "ed-actions",
      button(
        row ? "从新问题重读全篇" : "编创全篇",
        () => {
          body.closest("dialog").close();
          compose(row ? { whole: true } : { initial: true });
        },
        "ed-button",
      ),
      f.curatedRelease ? anchor("已核读的精选图读 ↗", refURL()) : null,
    ),
  );
}

// ==========================================
// V2 Reading Options, Depth-and-Return & Write-Back Helpers
// ==========================================
function getReadingOptions() {
  if (!data) return [];
  const options = [
    {
      index: 0,
      kind: "main",
      label: `主读法 · ${data.title || f?.title || "主线"}`,
      reading: data,
    },
  ];
  for (const [ri, r] of (data.rivalReadings || []).entries()) {
    options.push({
      index: options.length,
      kind: "rival",
      label: `另一种读法${(data.rivalReadings || []).length > 1 ? " " + (ri + 1) : ""} · ${r.title || "对读版本"}`.trim(),
      reading: { ...data, ...r, _readingKind: "rival", _rivalIdx: ri },
    });
  }
  for (const [li, lens] of (current?.lenses || []).entries()) {
    options.push({
      index: options.length,
      kind: "lens",
      label: `全篇异读 · ${lens.title || "配套异读"}`,
      reading: {
        ...data,
        _isLens: true,
        _lensIndex: li,
        _readingKind: "lens",
        title: lens.title,
        question: lens.question,
        opening: lens.opening,
        throughline: lens.relation || "",
        returnTo: lens.returnTo || "",
        rivalDivergence: lens.disagreement || lens.relation || "",
        landscape: null,
        parts: (lens.movements || []).map((m, mi) => ({
          title: m.title || `第 ${mi + 1} 幕`,
          pivot: m.visual?.turn || "",
          paragraphs: m.paragraphs || [],
          _lensVisual: m.visual || null,
          _lensMovementIdx: mi,
          layout: m.visual?.panels?.length ? "split_compare" : "quiet_prose",
        })),
        _lens: lens,
      },
    });
  }
  return options;
}

function getActiveReadingMeta() {
  const opts = getReadingOptions();
  if (!opts.length) return { index: 0, kind: "main", label: data?.title || f?.title || "", reading: data };
  const idx = Number.isInteger(rivalIndex) && opts[rivalIndex] ? rivalIndex : 0;
  return opts[idx];
}

function getActiveReading() {
  return getActiveReadingMeta().reading;
}

function getPartForActiveReading(idx) {
  if (rivalIndex === 0) return getPart(idx);
  session.rivalParts ??= {};
  session.rivalParts[rivalIndex] ??= {};
  return (session.rivalParts[rivalIndex][idx] ??= { visual: {}, reason: {}, draft: "", revise: "", trial: "" });
}

function stripWorkPrefix(ref) {
  if (!ref || typeof ref !== "string") return "";
  const colon = ref.indexOf(":");
  return colon > 0 ? ref.slice(colon + 1) : ref;
}

function conditionSummaryForPart(part, partState) {
  if (!part?.graph?.root) return "";
  const offIds = partState?.reason?.off || [];
  if (!offIds.length) return "";
  try {
    const model = compileModel(part.graph);
    const off = new Set(offIds.filter((id) => model.nodes.has(id)));
    if (!off.size) return "";
    const labels = [...off].map((k) => model.nodes.get(k)?.label).filter(Boolean);
    const rootLabel = model.nodes.get(part.graph.root)?.label || "本节核心判断";
    const rootStatus = STATUS_LABEL[model.run(off).get(part.graph.root)];
    return `已暂停或质疑「${labels.join("」「")}」→ 本节「${rootLabel}」现为【${rootStatus}】`;
  } catch {
    return "";
  }
}

function enterWorkshop(partIdx = activePartIndex, tab = "reasoning") {
  const reading = getActiveReading();
  const parts = reading?.parts || reading?.movements || data?.parts || [];
  const safeIdx = Number.isInteger(partIdx) && partIdx >= 0 && partIdx < Math.max(1, parts.length) ? partIdx : 0;
  workshopReturn = {
    partIndex: safeIdx,
    rivalIndex,
    scrollY: window.scrollY,
    elementId: `work-part-${safeIdx + 1}`,
  };
  activePartIndex = safeIdx;
  workshopTab = tab;
  viewMode = "workshop";
  renderModeSwitch();
  renderCurrent();
  window.scrollTo({ top: 0, behavior: "instant" });
}

function returnFromWorkshop() {
  const saved = workshopReturn;
  viewMode = "immersive";
  if (saved && Number.isInteger(saved.rivalIndex)) {
    rivalIndex = saved.rivalIndex;
  }
  renderModeSwitch();
  renderCurrent();
  if (saved) {
    activePartIndex = saved.partIndex;
    requestAnimationFrame(() => {
      const targetEl = document.getElementById(saved.elementId || `work-part-${saved.partIndex + 1}`);
      if (targetEl) {
        targetEl.scrollIntoView({ behavior: "instant", block: "start" });
        const heading = targetEl.querySelector("h2");
        if (heading) {
          heading.setAttribute("tabindex", "-1");
          heading.focus({ preventScroll: true });
        }
      } else if (Number.isFinite(saved.scrollY)) {
        window.scrollTo(0, saved.scrollY);
      }
    });
  }
}

function renderLensMovementVisual(host, visual, partIdx, lensObj) {
  if (!visual) return null;
  const wrap = el("figure", "ex-frame is-compact ed-lens-visual");
  wrap.append(
    el(
      "header",
      "ex-head",
      el(
        "div",
        "ex-head-copy",
        el("div", "ex-kind-kicker", "异读视觉对照"),
        visual.title ? el("h3", "ex-title", visual.title) : null,
      ),
    ),
  );

  if (visual.stage?.states?.length) {
    const stageState = (getPartForActiveReading(partIdx).visual ??= {});
    let activeSt = Number.isInteger(stageState.stateIdx) && visual.stage.states[stageState.stateIdx] ? stageState.stateIdx : 0;
    const tabs = el("div", "ex-state-tabs");
    const cap = el("p", "ex-state-caption");
    const relList = el("ul", "ed-lens-stage-rels");
    const marksMap = new Map((visual.stage.marks || []).map((m) => [m.id, m.label]));

    const drawStage = () => {
      const st = visual.stage.states[activeSt];
      if (!st) return;
      stageState.stateIdx = activeSt;
      saveState();
      [...tabs.children].forEach((b, i) => b.setAttribute("aria-pressed", String(i === activeSt)));
      cap.textContent = st.caption || "";
      relList.replaceChildren(
        ...(st.links || []).map((lk) =>
          el("li", "", `${marksMap.get(lk.from) || lk.from} → ${marksMap.get(lk.to) || lk.to}：${lk.label || ""}`),
        ),
      );
    };
    visual.stage.states.forEach((st, idx) => {
      tabs.append(
        button(st.label || `情境 ${idx + 1}`, () => {
          activeSt = idx;
          drawStage();
        }, "ex-state-tab"),
      );
    });
    wrap.append(tabs, cap, relList);
    drawStage();
  }

  if (Array.isArray(visual.panels) && visual.panels.length) {
    const grid = el("div", "ed-lens-panels");
    for (const panel of visual.panels) {
      let thumb = null;
      if (panel.asset?.kind === "figure" && panel.asset.key && f?.figures?.[panel.asset.key]?.url) {
        const fig = f.figures[panel.asset.key];
        const crop = el("span", "ex-thumb-crop");
        const img = el("img");
        img.src = fig.url;
        img.loading = "lazy";
        img.alt = fig.text || panel.label || "原书图版";
        if (Array.isArray(fig.box) && fig.box.length === 4 && fig.box[2] > 0 && fig.box[3] > 0) {
          img.addEventListener("load", () => {
            if (!img.naturalWidth || !img.naturalHeight) return;
            const [bx, by, bw, bh] = fig.box;
            crop.classList.add("is-cropped");
            crop.style.aspectRatio = `${(img.naturalWidth * bw) / (img.naturalHeight * bh)}`;
            Object.assign(img.style, {
              width: `${100 / bw}%`,
              height: `${100 / bh}%`,
              left: `${(-100 * bx) / bw}%`,
              top: `${(-100 * by) / bh}%`,
            });
          });
        }
        crop.append(img);
        thumb = button("", () => openFigure(panel.asset.key, { partIndex: partIdx }), "ex-btn-inline");
        thumb.style.display = "block";
        thumb.append(crop);
      }
      const card = el(
        "article",
        "ex-qp-side",
        el("div", "ex-qp-side-head", el("strong", "", panel.label || ""), panel.status ? el("small", "ex-qp-layer", panel.status === "source" ? "原文/图版" : panel.status === "hypothesis" ? "假想" : "编读") : null),
        thumb,
        panel.focus ? el("p", "ed-caption", el("strong", "", panel.focus)) : null,
        panel.detail ? el("p", "ex-qp-excerpt", panel.detail) : null,
        panel.refs?.length ? references(panel.refs) : null,
      );
      applyEpistemicLayer(card, panel.status || "editor");
      grid.append(card);
    }
    wrap.append(grid);
  }

  host.append(wrap);
  return wrap;
}

function renderInlineLinksForPart(partNo, parts) {
  if (rivalIndex !== 0 || !Array.isArray(data?.links) || !data.links.length) return null;
  const matching = data.links.filter((l) => l.a === partNo || l.b === partNo);
  if (!matching.length) return null;

  const box = el("details", "ed-fold ed-column ed-inline-links");
  box.append(el("summary", "", `跨节原句并读对照（${matching.length} 处）`));
  for (const pair of matching) {
    const otherNo = pair.a === partNo ? pair.b : pair.a;
    const leftPart = parts[pair.a - 1];
    const rightPart = parts[pair.b - 1];
    const leftFrag = f.references[pair.left];
    const rightFrag = f.references[pair.right];
    const twins = el(
      "div",
      "ed-twins",
      el(
        "section",
        "",
        el("div", "ed-kicker", `第 ${num(pair.a - 1)} 节 · ${leftPart?.title || ""}`),
        el("blockquote", "ex-qp-excerpt", (leftPart?.quotation?.ref === pair.left ? leftPart.quotation.excerpt : "") || leftFrag?.quote || leftFrag?.text || ""),
        proofButton(pair.left, "", true),
      ),
      el(
        "section",
        "",
        el("div", "ed-kicker", `第 ${num(pair.b - 1)} 节 · ${rightPart?.title || ""}`),
        el("blockquote", "ex-qp-excerpt", (rightPart?.quotation?.ref === pair.right ? rightPart.quotation.excerpt : "") || rightFrag?.quote || rightFrag?.text || ""),
        proofButton(pair.right, "", true),
      ),
    );
    box.append(
      el(
        "div",
        "ed-inline-link-item",
        el("div", "ed-kicker", pair.relation || "跨节并读"),
        el("strong", "", pair.title || ""),
        twins,
        pair.reading ? prose(pair.reading, "ed-caption") : null,
        el(
          "div",
          "ed-actions",
          otherNo && document.getElementById ? button(`跳往第 ${num(otherNo - 1)} 节对读 →`, () => {
            const retSec = `work-part-${partNo}`;
            const target = document.getElementById(`work-part-${otherNo}`);
            if (target) {
              target.scrollIntoView({ behavior: "smooth", block: "start" });
              tip(`已跳往第 ${num(otherNo - 1)} 节，可点击上方「返回」或滚动回第 ${num(partNo - 1)} 节。`);
            }
          }, "ed-link") : null,
        ),
      ),
    );
  }
  return box;
}

function matchIncomingConceptsToParts(incoming, parts) {
  const map = new Map();
  if (!Array.isArray(incoming) || !incoming.length) return map;
  const partCount = Math.max(1, parts.length);

  for (const ic of incoming) {
    if (!ic || ic.shiftOutcome === "no_shift") continue;
    let targetIdx = -1;
    if (Number.isInteger(ic.part) && ic.part >= 1 && ic.part <= partCount) {
      targetIdx = ic.part - 1;
    } else {
      const bareSource = stripWorkPrefix(ic.sourceRef);
      const bareNote = stripWorkPrefix(ic.noteRef);
      for (let i = 0; i < parts.length; i++) {
        const p = parts[i];
        const refs = new Set([
          p.quotation?.ref,
          ...(p.paragraphs || []).flatMap((para) => (typeof para === "object" ? para.refs || [] : [])),
        ].filter(Boolean));
        if ((bareSource && refs.has(bareSource)) || (bareNote && refs.has(bareNote))) {
          targetIdx = i;
          break;
        }
      }
      if (targetIdx < 0) targetIdx = Math.min(partCount - 1, parts.length > 1 ? parts.length - 1 : 0);
    }
    if (!map.has(targetIdx)) map.set(targetIdx, []);
    map.get(targetIdx).push(ic);
  }
  return map;
}

function renderWriteBackBlock(conceptsForPart, partIdx, resolver, autoExpandSlug = "") {
  if (!Array.isArray(conceptsForPart) || !conceptsForPart.length) return null;
  const arrivalMatch = autoExpandSlug ? conceptsForPart.findIndex((c) => c.slug === autoExpandSlug) : -1;
  const isArrival = arrivalMatch >= 0;
  let selectedIdx = isArrival ? arrivalMatch : 0;

  const names = conceptsForPart.map((c) => `《${c.concept || c.title || c.slug}》`).join("、");
  const details = el("details", isArrival ? "ed-wb-cue ed-column is-arrival-highlight" : "ed-wb-cue ed-column");
  details.open = isArrival;
  if (isArrival) details.id = "concept-writeback-target";

  const summary = el(
    "summary",
    "ed-wb-summary",
    el("span", "ed-wb-dot"),
    el(
      "span",
      "",
      isArrival
        ? `跨作品回读对照 · 来自概念${names}`
        : `曾由跨书概念${names}回读此处 · 展开对照`,
    ),
  );
  const body = el("div", "ed-wb-body");
  details.append(summary, body);

  function renderSelectedConcept() {
    const ic = conceptsForPart[selectedIdx];
    if (!ic) return;
    body.replaceChildren();

    if (conceptsForPart.length > 1) {
      const tabs = el("div", "ex-state-tabs");
      conceptsForPart.forEach((c, ci) => {
        const b = button(`概念 · ${c.concept || c.title || c.slug}`, () => {
          selectedIdx = ci;
          renderSelectedConcept();
        }, "ex-state-tab");
        b.setAttribute("aria-pressed", String(ci === selectedIdx));
        tabs.append(b);
      });
      body.append(tabs);
    }

    const bareSourceRef = stripWorkPrefix(ic.sourceRef);
    const bareNoteRef = stripWorkPrefix(ic.noteRef);
    const sourceObj = bareSourceRef ? f?.references?.[bareSourceRef] : null;
    const noteObj = bareNoteRef ? f?.references?.[bareNoteRef] : null;
    const sourceText = ic.sourceExcerpt || (sourceObj?.kind === "source" ? sourceObj.text : "");
    const noteText = ic.noteExcerpt || noteObj?.text || "";

    if (sourceText) {
      const srcBox = el(
        "blockquote",
        "ed-quote ed-wb-layer",
        el("div", "ed-kicker", `原文 / 原诗${ic.sourceLocator || sourceObj?.locator ? " · " + (ic.sourceLocator || sourceObj.locator) : ""}`),
        el("p", "ed-excerpt", sourceText),
        bareSourceRef && f?.references?.[bareSourceRef] ? proofButton(bareSourceRef, sourceText, true) : null,
      );
      applyEpistemicLayer(srcBox, "source");
      body.append(srcBox);
    }

    if (noteText) {
      const noteBox = el(
        "blockquote",
        "ed-note ed-wb-layer",
        el("div", "ed-kicker", `精读笔记${ic.noteLocator || noteObj?.locator ? " · " + (ic.noteLocator || noteObj.locator) : ""}`),
        el("p", "ed-prose", noteText),
        bareNoteRef && f?.references?.[bareNoteRef] ? proofButton(bareNoteRef, noteText, true) : null,
      );
      applyEpistemicLayer(noteBox, "note");
      body.append(noteBox);
    }

    const editorBox = el("section", "ed-wb-editor");
    applyEpistemicLayer(editorBox, "editor");
    editorBox.append(
      el("div", "ed-kicker", `跨作新读法 · 概念《${ic.concept || ic.title}》`),
      ic.triggerDetail ? el("p", "ed-wb-trigger", el("strong", "", "另一部作品带来的触发细节："), ic.triggerDetail) : null,
      el(
        "div",
        "ed-twins",
        el("section", "", el("div", "ed-kicker", "原初读法"), prose(ic.beforeReading || "")),
        el("section", "", el("div", "ed-kicker", "跨作穿梭后再读"), prose(ic.afterReading || "")),
      ),
      ic.whyChanged ? prose(ic.whyChanged, "ed-caption") : null,
      Array.isArray(ic.reopenedPremises) && ic.reopenedPremises.length
        ? el("div", "ed-wb-reopened", el("strong", "", "重开检验的前提："), el("ul", "", ...ic.reopenedPremises.map((x) => el("li", "", x))))
        : null,
    );
    body.append(editorBox);

    // Inline Reader Disagreement / Counter-Interpretation (persisted in edition:records:<id>)
    const readerBox = el("section", "ed-wb-reader");
    applyEpistemicLayer(readerBox, "reader");
    const savedList = el("div", "ed-wb-saved-list");
    const contextTag = `跨作概念《${ic.concept || ic.slug}》写回对照`;

    function drawSavedViews() {
      const mine = journal().filter(
        (rec) =>
          (rec.context && rec.context.includes(ic.concept || ic.slug)) ||
          (rec.index === partIdx && rec.prompt && rec.prompt.includes("跨作")),
      );
      savedList.replaceChildren(
        ...mine.slice(0, 3).map((rec) =>
          el(
            "div",
            "ed-wb-saved-item",
            el("small", "", `我的判断 · ${new Date(rec.at).toLocaleString()}`),
            prose(rec.thought, "ed-caption"),
          ),
        ),
      );
    }

    const input = el("textarea");
    input.rows = 2;
    input.placeholder = "若你不同意这种跨作新读法，或看到了别的理解，写在这里并保存…";
    const saveBtn = button(
      "保存我的不同看法",
      () => {
        const text = input.value.trim();
        if (!text) {
          tip("先写下你的不同看法。");
          input.focus();
          return;
        }
        const refs = [bareSourceRef, bareNoteRef].filter((r) => r && f?.references?.[r]);
        if (saveRecord(text, "", refs, partIdx, `跨作回读异议 · ${ic.concept || ic.slug}`, contextTag)) {
          input.value = "";
          drawSavedViews();
        }
      },
      "ed-button",
    );

    readerBox.append(
      el("div", "ed-kicker", "我的不同看法（保存在本机阅读记录）"),
      el("label", "ed-label", "写下我的不同解释或保留意见", input),
      el(
        "div",
        "ed-actions",
        saveBtn,
        anchor(`← 回到概念《${ic.concept || ic.title}》研读页`, conceptRoute(ic.slug), "ed-link"),
        button("查看全部个人记录", notebook, "ed-link"),
      ),
      savedList,
    );
    drawSavedViews();
    body.append(readerBox);
  }

  renderSelectedConcept();
  return details;
}

// ==========================================
// V2 Immersive Work View (schemaVersion >= 2)
// ==========================================
function renderV2WorkImmersive() {
  page = location.hash.slice(1) || "home";
  activePartObserver?.disconnect();
  activePartObserver = null;
  microFocusedPart = null;
  reader.classList.remove("has-micro-focus");

  const resolver = createReferenceResolver(f);
  const readingMeta = getActiveReadingMeta();
  const activeReading = readingMeta.reading || data;
  const parts = activeReading.parts || activeReading.movements || data.parts || [];

  const targetFromHash = partTarget();
  if (targetFromHash && parts[targetFromHash.index]) {
    activePartIndex = targetFromHash.index;
  } else if (activePartIndex >= parts.length) {
    activePartIndex = 0;
  }

  const placement = resolveLandscapePlacement(activeReading.landscape);
  const hasLandscape = placement !== "none";
  let landscapeEl = null;

  const mountLandscape = (container, mode, collapsible = false) => {
    if (!hasLandscape || landscapeEl) return null;
    landscapeEl = renderMacroLandscape(container, activeReading, {
      resolver,
      mode,
      collapsible,
      defaultOpen: false,
      onInspectRef: (r, ex) => inspectRef(r, ex),
      onOpenFigure: (fig) => openFigure(fig),
      onAskFromHere: (ctx) => openWorkInterject(ctx),
      onJumpPart: (partNo) => {
        activePartIndex = Math.max(0, Math.min(parts.length - 1, partNo - 1));
        zoomBar.setActivePart(partNo, parts[activePartIndex]?.title || "");
        document.getElementById(`work-part-${partNo}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
        recordTrail({ kind: "passage", id: f.id, part: `第 ${partNo} 节`, title: f.title, url: route(f.id, row?.id || "", `p${partNo}`, { rival: rivalIndex }) });
      },
    });
    return landscapeEl;
  };

  // 1. Curtain landscape ONLY when explicitly requested ("curtain")
  if (placement === "curtain") {
    mountLandscape(reader, "curtain", false);
  }

  const essayAnchor = el("div");
  const titleHeader = header(
    (data.from?.whole ? "个人全篇读法" : readingMeta.kind === "lens" ? "全篇异读" : "视觉研读") +
      "　／　" +
      f.title +
      (f.sourceStatus === "notes-only" ? "　·　仅据精读笔记" : !f.coverage?.read ? "　·　待精读材料" : ""),
    activeReading.title || data.title,
    activeReading.question || data.question,
  );

  function clearMicroFocus(restoreScroll = true) {
    const prevIdx = microFocusedPart;
    microFocusedPart = null;
    reader.classList.remove("has-micro-focus");
    reader.querySelectorAll(".ed-movement.is-micro-focused").forEach((n) => n.classList.remove("is-micro-focused"));
    reader.querySelectorAll(".ed-micro-banner").forEach((n) => (n.hidden = true));
    zoomBar.setMicroActive(false);
    if (restoreScroll) {
      if (Number.isFinite(microReturnScrollY)) {
        window.scrollTo({ top: microReturnScrollY, behavior: "smooth" });
      } else if (prevIdx != null) {
        document.getElementById(`work-part-${prevIdx + 1}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
      if (microReturnOpener?.isConnected) microReturnOpener.focus({ preventScroll: true });
    }
    microReturnScrollY = null;
    microReturnOpener = null;
  }

  function toggleMicroOnActivePart() {
    if (microFocusedPart != null) {
      clearMicroFocus(true);
      return;
    }
    const idx = Math.max(0, Math.min(parts.length - 1, activePartIndex));
    const sec = document.getElementById(`work-part-${idx + 1}`);
    if (!sec) return;
    microReturnScrollY = window.scrollY;
    microReturnOpener = document.activeElement;
    microFocusedPart = idx;
    reader.classList.add("has-micro-focus");
    sec.classList.add("is-micro-focused");
    const banner = sec.querySelector(".ed-micro-banner");
    if (banner) banner.hidden = false;
    const reasonFold = sec.querySelector(".ed-inline-reason");
    if (reasonFold) reasonFold.open = true;
    zoomBar.setActivePart(idx + 1, parts[idx]?.title || "");
    zoomBar.setMicroActive(true);
    const focusTarget = sec.querySelector(".ed-quote, .ex-frame, .ed-inline-reason, .ed-wb-cue") || sec;
    focusTarget.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  // 2. Semantic Zoom Bar — tracks activePartIndex dynamically!
  const zoomBar = renderSemanticZoomBar(reader, {
    active: "meso",
    hasLandscape,
    activePartNo: parts.length ? activePartIndex + 1 : null,
    activePartTitle: parts[activePartIndex]?.title || "",
    microActive: false,
    onMacro: () => {
      if (microFocusedPart != null) clearMicroFocus(false);
      if (landscapeEl) {
        if (landscapeEl.tagName === "DETAILS") landscapeEl.open = true;
        landscapeEl.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        titleHeader.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    },
    onMeso: () => {
      if (microFocusedPart != null) clearMicroFocus(true);
      else essayAnchor.scrollIntoView({ behavior: "smooth", block: "start" });
    },
    onMicro: () => toggleMicroOnActivePart(),
  });

  if (xrayMode) reader.append(renderEpistemicLegend());

  renderRevisionDiff(reader, data.revisionDiff, { resolver, onInspectRef: inspectRef });

  // 3. Header & Opening FIRST (unless curtain explicitly placed above)
  reader.append(titleHeader);

  // For short poems / compact texts (e.g. Luchai), show original poem cleanly right at the top when no landscape
  if (!hasLandscape && f.sections?.length <= 2) {
    const shortSources = Object.entries(f.references || {}).filter(([, v]) => v.kind === "source" && !String(v.text || "").startsWith("#"));
    const poemText = shortSources.map(([, v]) => v.text).join("\n").trim();
    if (poemText && poemText.length <= 220) {
      const origBox = el(
        "aside",
        "ed-original ed-column",
        el("span", "ed-kicker", `${f.creator} · ${f.title}`),
        prose(poemText),
        shortSources[0] ? proofButton(shortSources[0][0]) : null,
      );
      applyEpistemicLayer(origBox, "source");
      reader.append(origBox);
    }
  }

  reader.append(essayAnchor);
  if (activeReading.opening || activeReading.throughline) {
    const col = el("article", "ed-column ed-opening-prose");
    if (activeReading.opening) {
      const p = prose(activeReading.opening);
      applyEpistemicLayer(p, "editor");
      col.append(p);
    }
    if (activeReading.throughline) {
      const p2 = prose(activeReading.throughline);
      applyEpistemicLayer(p2, "editor");
      col.append(p2);
    }
    reader.append(col);
  }

  // Competing / companion reading switcher sits AFTER opening hook so H1 + opening always land above the fold!
  renderRivalSwitcher(reader, data, {
    activeIndex: rivalIndex,
    lenses: current?.lenses || [],
    onSwitch: (idx) => {
      rivalIndex = idx;
      activePartIndex = 0;
      const qCur = new URLSearchParams(location.search);
      history.replaceState(null, "", route(f.id, qCur.get("edition") || "", "", { rival: rivalIndex }));
      renderCurrent();
    },
  });

  if (placement === "after_opening") {
    mountLandscape(reader, "inline", false);
  } else if (placement === "collapsible") {
    mountLandscape(reader, "inline", true);
  }

  // Cross-work incoming concepts mapped to parts
  const incomingByPart = rivalIndex === 0 ? matchIncomingConceptsToParts(current?.incomingConcepts || [], parts) : new Map();

  const serverProbes = Array.isArray(current?.probes) ? current.probes : [];
  const localProbes = loadProbes("work", f.id, row?.id || "");
  const probes = [...localProbes, ...serverProbes.filter((sp) => !localProbes.some((lp) => lp.id === sp.id || (lp.question === sp.question && Number(lp.part) === Number(sp.part))))];
  const afterPartNum = Number.isInteger(activeReading.landscape?.afterPart) ? activeReading.landscape.afterPart : 2;

  parts.forEach((p, idx) => {
    const partNo = idx + 1;
    const partState = getPartForActiveReading(idx);
    const hasExhibit = Boolean((p.exhibit && p.exhibit.kind !== "none") || p.visual || p._lensVisual);
    const rawLayout = p.layout || (!hasExhibit ? "quiet_prose" : p.exhibit?.kind === "quote_pair" || p.exhibit?.kind === "plate_focus" ? "split_compare" : "wide_spread");
    const layoutClassMap = {
      quiet_prose: "ed-layout-quiet",
      marginal_detail: "ed-layout-marginal",
      split_compare: "ed-layout-split",
      wide_spread: "ed-layout-wide",
      stacked_pair: "ed-layout-stacked",
    };
    const layoutCls = layoutClassMap[rawLayout] || "ed-layout-wide";
    const useTwoColSpread = (rawLayout === "split_compare" || rawLayout === "marginal_detail") && hasExhibit;

    const section = el("section", `ed-movement ${layoutCls}`);
    section.id = `work-part-${partNo}`;
    section.dataset.partIndex = String(idx);
    section.dataset.layout = rawLayout;
    const primaryRef = p.quotation?.ref || p.paragraphs?.[0]?.refs?.[0] || "";
    if (primaryRef) section.dataset.primaryRef = primaryRef;

    const markSectionActive = () => {
      activePartIndex = idx;
      zoomBar.setActivePart(partNo, p.title || "");
    };
    section.addEventListener("pointerdown", markSectionActive);
    section.addEventListener("focusin", markSectionActive);

    // Inline Micro Focus Return Banner (hidden until micro mode active on this section)
    const microBanner = el(
      "div",
      "ed-micro-banner",
      el("span", "", `近景聚焦 · 第 ${num(idx)} 节：${p.title || ""}`),
      button(`← 退回第 ${num(idx)} 节正文`, () => clearMicroFocus(true), "ed-button"),
    );
    microBanner.hidden = true;
    section.append(microBanner);

    section.append(
      el(
        "header",
        "ed-column ed-movement-head",
        el("div", "ed-kicker", `${num(idx)}　／　${activeReading.title || data.title}`),
        el("h2", "", p.title || ""),
        p.pivot ? prose(p.pivot, "ed-deck") : null,
      ),
    );

    // Live paused-premise status strip (syncs with inline renderReason & Workshop!)
    const conditionStrip = el("aside", "ed-reading-status ed-column");
    conditionStrip.setAttribute("aria-live", "polite");
    conditionStrip.hidden = true;
    const updateConditionStrip = () => {
      const msg = conditionSummaryForPart(p, partState);
      conditionStrip.hidden = !msg;
      if (!msg) {
        conditionStrip.replaceChildren();
        return;
      }
      conditionStrip.replaceChildren(
        el("p", "ed-caption", msg),
        el(
          "div",
          "ed-actions",
          button("恢复本节全部前提", () => {
            partState.reason.off = [];
            saveState();
            updateConditionStrip();
            mountInlineReason();
          }, "ed-link"),
          button("带着当前条件重读全篇 ↗", () => compose({ whole: true, ref: primaryRef }), "ed-link"),
        ),
      );
    };
    section.append(conditionStrip);

    const paras = p.paragraphs || [];
    const buildParaNode = (v, inSpread = false) => {
      const text = typeof v === "string" ? v : v.text || "";
      const refs = typeof v === "object" ? v.refs || [] : [];
      const block = el("div", inSpread ? "ed-pass" : "ed-column ed-pass", prose(text), references(refs));
      applyEpistemicLayer(block, claimedLayer((typeof v === "object" && (v.voice || v.epistemicKind)) || "editor", refs, resolver));
      return block;
    };

    const buildQuoteNode = (inSpread = false) => {
      if (!p.quotation?.excerpt) return null;
      const q = p.quotation;
      const qRef = f.references[q.ref];
      const isSrc = qRef?.kind === "source";
      const isReader = qRef?.layer === "reader";
      const qBlock = el(
        "blockquote",
        inSpread ? (isSrc ? "ed-quote" : "ed-note") : isSrc ? "ed-quote ed-column" : "ed-note ed-column",
        el("div", "ed-kicker", isSrc ? "原文节选" : isReader ? "读者分析摘录" : "精读摘录"),
        el("p", "ed-excerpt", q.excerpt),
        q.translation ? prose("研读译文　" + q.translation) : null,
        qRef ? proofButton(q.ref, q.excerpt, true) : null,
      );
      applyEpistemicLayer(qBlock, isSrc ? "source" : isReader ? "reader" : "note");
      return qBlock;
    };

    const mountExhibitInto = (targetHost, compact = false) => {
      if (p._lensVisual) {
        renderLensMovementVisual(targetHost, p._lensVisual, idx, activeReading._lens);
        return;
      }
      const ex = p.exhibit || p.visual;
      if (!ex || ex.kind === "none") return;
      renderExhibit(targetHost, ex, {
        palette: data.palette,
        typography: data.typography,
        figures: f.figures,
        resolver,
        compact,
        onInspectRef: (r, exText) => inspectRef(r, exText, { partIndex: idx }),
        onOpenFigure: (fig) => openFigure(fig, { partIndex: idx, ref: primaryRef }),
        onAskFromHere: (extra) =>
          openWorkInterject({
            part: partNo,
            ref: extra?.ref || primaryRef,
            figure: extra?.figure || "",
            excerpt: extra?.excerpt || p.title || "",
          }),
        state: (partState.visual ??= {}),
        onStateChange: saveState,
      });
    };

    if (useTwoColSpread) {
      const spread = el("div", "ed-spread");
      const leftCol = el("div", "ed-spread-prose");
      const rightCol = el("div", "ed-spread-media");
      for (const v of paras) leftCol.append(buildParaNode(v, true));
      const qNode = buildQuoteNode(true);
      if (qNode) leftCol.append(qNode);
      mountExhibitInto(rightCol, true);
      spread.append(leftCol, rightCol);
      section.append(spread);
    } else {
      if (paras[0]) section.append(buildParaNode(paras[0], false));
      const qNode = buildQuoteNode(false);
      if (qNode && !hasExhibit) section.append(qNode);
      if (hasExhibit) mountExhibitInto(section, false);
      if (qNode && hasExhibit) section.append(qNode);
      for (const v of paras.slice(1)) section.append(buildParaNode(v, false));
    }

    if (p.boundaryNote || p.graph?.boundary) {
      const bNode = renderBoundaryNote(p.boundaryNote || p.graph?.boundary, resolver, (r, ex) => inspectRef(r, ex, { partIndex: idx }));
      if (bNode) section.append(bNode);
    }

    // Cross-work incoming concept write-back cue / auto-expanded comparison
    const partConcepts = incomingByPart.get(idx);
    if (partConcepts?.length) {
      const wbNode = renderWriteBackBlock(partConcepts, idx, resolver, incomingConceptSlug);
      if (wbNode) section.append(wbNode);
    }

    // In-place V1 cross-chapter links comparison (contextual to this part)
    const inlineLinks = renderInlineLinksForPart(partNo, parts);
    if (inlineLinks) section.append(inlineLinks);

    // In-place V1 Premise-Toggling Reasoning Graph (rehearse.js)
    const reasonHost = el("div", "ed-inline-reason-host");
    function mountInlineReason() {
      if (!p.graph?.root) return;
      reasonHost.replaceChildren();
      renderReason(reasonHost, p.graph, {
        inspect: (r) => inspectRef(r, "", { partIndex: idx }),
        state: partState.reason,
        change: () => {
          saveState();
          updateConditionStrip();
        },
        download:
          rivalIndex === 0
            ? async () => {
                try {
                  const res = await fetch(api + "argdown?" + new URLSearchParams({ id: f.id, edition: row?.id || "", part: partNo }));
                  const text = await res.text();
                  if (!res.ok) throw Error(text);
                  downloadable(`${f.id}-${num(idx)}.argdown`, text);
                } catch (e) {
                  tip(e.message);
                }
              }
            : null,
      });
    }

    if (p.graph?.root) {
      const reasonDetails = el(
        "details",
        "ed-fold ed-column ed-inline-reason",
        el("summary", "", "检验这一步推理（暂撤前提）"),
        reasonHost,
      );
      reasonDetails.open = Boolean(partState.graphOpen || (partState.reason?.off?.length > 0));
      reasonDetails.addEventListener("toggle", () => {
        partState.graphOpen = reasonDetails.open;
        saveState();
      });
      mountInlineReason();
      updateConditionStrip();
      section.append(reasonDetails);
    }

    // Quiet inline reader judgment / counter-interpretation disclosure
    const sectionRefs = [...new Set([primaryRef, ...paras.flatMap((v) => (typeof v === "object" ? v.refs || [] : []))].filter(Boolean))];
    if (sectionRefs.length) {
      const judgeBox = writebox(idx, sectionRefs, "写下我的判断或不同解释");
      judgeBox.classList.add("ed-column", "ed-inline-judge");
      section.append(judgeBox);
    }

    const probeSlot = el("div", "ij-probe-slot");
    const refreshProbes = () => {
      const latestLocal = loadProbes("work", f.id, row?.id || "");
      const merged = [
        ...latestLocal,
        ...serverProbes.filter((sp) => !latestLocal.some((lp) => lp.id === sp.id || (lp.question === sp.question && Number(lp.part) === Number(sp.part)))),
      ];
      renderPartProbes(probeSlot, merged, partNo, {
        resolver,
        onInspectRef: (r, ex) => inspectRef(r, ex, { partIndex: idx }),
        onEscalateWhole: (pr) =>
          openWorkInterject({
            part: partNo,
            ref: pr.ref || primaryRef,
            excerpt: pr.excerpt || "",
            seed: pr.question,
          }),
        onRemove: (id) => {
          removeProbe("work", f.id, row?.id || "", id);
          refreshProbes();
        },
      });
    };

    section.append(
      el(
        "div",
        "ed-column ed-actions",
        button(
          "从这里插问",
          () =>
            openWorkInterject({
              part: partNo,
              ref: primaryRef,
              excerpt: p.quotation?.excerpt || paras[0]?.text?.slice(0, 180) || p.title || "",
              onProbeAttached: refreshProbes,
            }),
          "ij-trigger",
        ),
        button(`在编辑工坊核对第 ${num(idx)} 节推理与出处 →`, () => enterWorkshop(idx, "reasoning"), "ed-link"),
      ),
      probeSlot,
    );

    refreshProbes();
    reader.append(section);

    // On-divergence landscape placement (e.g. music after Part 2!)
    if (placement === "on_divergence" && partNo === afterPartNum) {
      mountLandscape(reader, "on_divergence", false);
    }
  });

  if (placement === "on_divergence" && !landscapeEl) {
    mountLandscape(reader, "on_divergence", false);
  }

  if (Array.isArray(data.boundaries) && data.boundaries.length && rivalIndex === 0) {
    for (const b of data.boundaries) {
      const bNode = renderBoundaryNote(
        {
          title: `材料边界 · ${b.label || ""}`,
          text: [b.gap, b.neededEvidence ? `待补充的检验：${b.neededEvidence}` : ""].filter(Boolean).join("\n"),
          refs: b.refs || [],
        },
        resolver,
        inspectRef,
      );
      if (bNode) reader.append(bNode);
    }
  }

  if (activeReading.returnTo || data.returnTo) {
    const col = el("article", "ed-column", el("div", "ed-kicker", "合读收束"), prose(activeReading.returnTo || data.returnTo));
    applyEpistemicLayer(col, "editor");
    reader.append(col);
  }

  if (activeReading._isLens && activeReading._lens) {
    const lens = activeReading._lens;
    if (lens.disagreement || lens.open) {
      const limits = el(
        "section",
        "ed-column ed-twins",
        lens.disagreement ? el("section", "", el("div", "ed-kicker", "仍可分歧"), prose(lens.disagreement)) : null,
        lens.open ? el("section", "", el("div", "ed-kicker", "待解问题"), prose(lens.open)) : null,
      );
      reader.append(limits);
    }
  }

  for (const asset of data.assets || []) {
    const figNode = renderGeneratedAsset(asset, { scope: "work", ident: f.id, resolver, onInspect: inspectRef });
    if (figNode) reader.append(figNode);
  }

  // Track activePartIndex smoothly via IntersectionObserver
  if (typeof IntersectionObserver === "function") {
    activePartObserver = new IntersectionObserver(
      (entries) => {
        if (microFocusedPart != null) return;
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (!visible.length) return;
        const idx = Number(visible[0].target.dataset.partIndex);
        if (Number.isInteger(idx) && parts[idx]) {
          activePartIndex = idx;
          zoomBar.setActivePart(idx + 1, parts[idx].title || "");
        }
      },
      { rootMargin: "-15% 0px -55% 0px", threshold: [0.05, 0.25, 0.5] },
    );
    reader.querySelectorAll(".ed-movement").forEach((sec) => activePartObserver.observe(sec));
  }

  // Deep-link scroll with async image-settle re-alignment (never undershoots #pN or clips ?fromConcept top!)
  function alignDeepLinkTarget(targetEl, block = "start") {
    if (!targetEl) return;
    let userScrolled = false;
    const cancel = () => {
      userScrolled = true;
      for (const ev of ["wheel", "touchstart", "pointerdown", "keydown"]) {
        window.removeEventListener(ev, cancel, { passive: true });
      }
    };
    for (const ev of ["wheel", "touchstart", "pointerdown", "keydown"]) {
      window.addEventListener(ev, cancel, { passive: true, once: true });
    }
    const deadline = Date.now() + 2600;
    const doAlign = () => {
      if (userScrolled || !targetEl.isConnected || Date.now() > deadline) return;
      targetEl.scrollIntoView({ behavior: "instant", block });
    };
    requestAnimationFrame(doAlign);
    setTimeout(doAlign, 180);
    setTimeout(doAlign, 550);
    for (const img of reader.querySelectorAll("img")) {
      if (!img.complete) {
        img.addEventListener("load", doAlign, { once: true });
        img.addEventListener("error", doAlign, { once: true });
      }
    }
  }

  const wbTarget = document.getElementById("concept-writeback-target");
  if (wbTarget) {
    alignDeepLinkTarget(wbTarget, "start");
  } else if (targetFromHash && parts[targetFromHash.index]) {
    const elPart = document.getElementById(`work-part-${targetFromHash.index + 1}`);
    if (elPart) {
      activePartIndex = targetFromHash.index;
      zoomBar.setActivePart(targetFromHash.index + 1, parts[targetFromHash.index]?.title || "");
      alignDeepLinkTarget(elPart, "start");
    }
  }
}

function openWorkInterject({ part = 1, ref = "", figure = "", excerpt = "", seed = "", onProbeAttached } = {}) {
  openInterjectModal({
    scope: "work",
    ident: f.id,
    edition: row?.id || "",
    fingerprint: f.fingerprint,
    part,
    ref,
    figure,
    excerpt,
    seed,
    resolver: createReferenceResolver(f),
    apiCall: call,
    onProbeAttached: () => {
      onProbeAttached?.();
      if (!onProbeAttached) renderCurrent();
    },
    onWholeStarted: (job, payload) => {
      pending({ ...job, wid: f.id, scope: "work", input: payload, question: payload.question });
    },
  });
}

// ==========================================
// V1 Compatible Work View (schemaVersion 1)
// ==========================================
function openChanges(against = "") {
  notebookAgainst = against;
  if (page === "notebook") renderCurrent();
  else go("notebook");
}

function archiveNotebook() {
  if (!renderNotebook) {
    reader.append(header(f.title, "作品底稿"), prose(compatibility), button("打开我的思路与导出 ↗", notebook));
    return;
  }
  const edition = row?.id || new URLSearchParams(location.search).get("edition") || "";
  const against = notebookAgainst;
  notebookAgainst = "";
  renderNotebook(reader, {
    folio: f,
    edition,
    main: data,
    lenses: current.lenses,
    defaultAgainst: against,
    studyLens: (index) => compose({ whole: true, lens: index, seed: current.lenses[index].open }),
    load: () => call("notebook?" + new URLSearchParams({ id: f.id, ...(edition && { edition }) })),
    personal: personalReadings(),
    personalNotes: notebook,
    read: (token, hash) => route(f.id, token, hash),
    openReading: route(f.id, edition),
    compare: (token) => call("compare?" + new URLSearchParams({ id: f.id, edition, against: token })),
    compareAgain: row ? (token) => compose({ whole: true, against: token, seed: "请对照这两种全篇读法。哪处材料在两边起了不同的作用？回到原作，看这种差别怎样改变全篇解释。" }) : null,
    browse: (id) => desk.browse(id),
    inspect: (ref) => inspectRef(ref),
    explore: (entry) => {
      const locationRow = entry.locations?.find((item) => item.edition === edition);
      compose({
        whole: true,
        entry: entry.id,
        ref: entry.refs?.[0],
        related: entry.refs?.slice(1, 4),
        scene: locationRow?.part ? locationRow.part - 1 : null,
        lens: locationRow?.lens,
        seed: entry.question || (entry.kind.includes("问题") ? entry.text : "这处线索会怎样改变我对全篇的理解？请从「" + entry.title + "」起步。"),
      });
    },
  });
}

function showResearch(part = null) {
  renderResearch?.(reader, data.research, {
    folio: f,
    inspect: (ref) => inspectRef(ref),
    read: (token, hash) => route(f.id, token, hash),
    current: row.id,
    part,
    openChanges: data.from?.edition || data.previous?.id ? () => openChanges(data.from?.against || data.from?.edition || data.previous.id) : null,
  });
}

function header(kicker, title, sub = "") {
  return el("header", "ed-title", el("div", "ed-kicker", kicker), el("h1", "", title), sub ? prose(sub, "ed-deck") : null);
}

function stepList() {
  return el("div", "ed-steps", ...data.parts.map((p, i) => button(num(i) + "　" + p.title, () => go("p" + (i + 1)), "ed-step")));
}

function top() {
  const from = data.from;
  const limit = f.sourceStatus === "notes-only" ? "　·　仅据精读笔记" : !f.coverage.read ? "　·　待精读材料" : "";
  reader.append(header((from?.whole ? "个人全篇读法" : from ? "我的续读" : "全篇研读") + "　／　" + f.title + limit, data.title, data.question));
  if (f.sections.length <= 2) {
    const short = Object.entries(f.references).filter(([, v]) => v.kind === "source" && !v.text.startsWith("#"));
    const text = short.map(([, v]) => v.text).join("\n");
    if (text && text.length <= 180) reader.append(el("aside", "ed-original", el("span", "ed-kicker", f.creator + "　" + f.title), prose(text), proofButton(short[0][0])));
  }
  if (Array.isArray(current?.incomingConcepts) && current.incomingConcepts.length) {
    const wbV1 = renderWriteBackBlock(
      current.incomingConcepts.filter((c) => c && c.shiftOutcome !== "no_shift"),
      0,
      createReferenceResolver(f),
      incomingConceptSlug,
    );
    if (wbV1) reader.append(wbV1);
  }
  if (from) {
    const conditions = Object.keys(from.off || {});
    reader.append(
      el(
        "aside",
        "ed-note",
        prose(from.question),
        references(from.refs || []),
        from.figure && f.figures[from.figure] ? button("回看起点图版 ↗", () => openFigure(from.figure)) : null,
        from.conditions || conditions.length
          ? fold("重读时带入的条件", from.conditions ? prose(from.conditions) : null, ...conditions.map((step) => anchor("回到此前第 " + step + " 步的推理 ↗", route(f.id, from.edition, "p" + step), "ed-work")))
          : null,
        from.method ? anchor("← 看《" + from.method.title + "》的方法与依据", route(from.method.work, from.method.edition, "lab")) : anchor("← 回到提问处", route(f.id, from.edition, from.scene != null ? "p" + (from.scene + 1) : "")),
      ),
    );
  }
  if (data.art) {
    renderFrontispiece(reader, data.art, {
      parts: data.parts,
      index: session.position || 0,
      inspect: (r) => inspectRef(r),
      onSelect: (i) => {
        session.position = i;
        saveState();
      },
      onRead: (i) => go("p" + (i + 1)),
    });
  } else reader.append(stepList());
  reader.append(
    el(
      "nav",
      "ed-actions",
      f.sections.length > 6 ? anchor("沿原书再读", "#routes") : null,
      data.links.length ? anchor("合读远处两节", "#return") : null,
      anchor("方法演练", "#lab"),
      anchor("作品底稿", "#notebook"),
      anchor("我的推论", "#mine"),
      current.lenses?.length ? button("另一种全篇读法 ↗", () => document.getElementById("lenses")?.scrollIntoView()) : null,
      data.previous ? anchor("先前的读法 · " + data.previous.title, route(f.id, data.previous.id)) : null,
      f.curatedRelease ? anchor("精选图读 ↗", refURL()) : null,
    ),
  );
  reader.append(el("article", "ed-column", prose(data.opening), prose(data.throughline)), tail("", 0));
  showResearch();
  const target = /^lens-(\d+)-(\d+)$/.exec(page);
  renderLenses?.(reader, current.lenses || [], {
    initialIndex: target ? Number(target[1]) : undefined,
    state: (session.lenses ??= {}),
    change: saveState,
    attached: !data.lenses,
    references: f.references,
    figures: f.figures,
    art: data.art,
    parts: data.parts,
    inspect: (id) => inspectRef(id),
    figure: (id) => openFigure(id),
    onSave: (text, refs, context, lens) => saveRecord(text, "", refs, null, text, context, lens),
    onMethod: () => go("lab"),
    onExplore: (trail, lens) => compose({ whole: true, ref: trail.refs?.[0], related: trail.refs?.slice(1, 4), seed: trail.question, context: trail.context, lens }),
  });
  if (target) requestAnimationFrame(() => document.getElementById(target[0])?.scrollIntoView({ block: "start" }));
}

function tail(prev, next) {
  const link = (hash, t) => anchor(t, "#" + hash);
  return el(
    "footer",
    "ed-tail",
    prev === "" ? button("带着自己的问题读 ↗", () => compose()) : prev === "home" ? link("home", "← 全篇") : link("p" + (prev + 1), "← " + data.parts[prev].title),
    next === data.parts.length
      ? link("return", "回到全篇合读 →")
      : next === "lab"
        ? link("lab", "试辨几种解释 →")
        : next === "home"
          ? link("home", "回到开篇 →")
          : link("p" + (next + 1), data.parts[next].title + " →"),
  );
}

function activeConditions(index) {
  const part = data.parts[index],
    graph = compileModel(part.graph);
  const off = new Set(getPart(index).reason?.off || []);
  const labels = [...off].map((k) => graph.nodes.get(k)?.label).filter(Boolean);
  if (!labels.length) return "";
  return "你已暂停或质疑 " + labels.join("、") + "。这一图的「" + graph.nodes.get(part.graph.root).label + "」" + STATUS_LABEL[graph.run(off).get(part.graph.root)] + "。";
}

function scene(i) {
  const p = data.parts[i],
    s = getPart(i);
  const resolver = createReferenceResolver(f);
  const partNo = i + 1;
  reader.append(header(num(i) + "　／　" + data.title, p.title, p.pivot));
  const conditions = el("div", "ed-reading-status");
  conditions.setAttribute("aria-live", "polite");
  reader.append(conditions);
  const paragraph = (v) => el("div", "ed-column ed-pass", prose(v.text), references(v.refs));
  const lead = paragraph(p.paragraphs[0]);
  if (data.art) renderFrontispiece(reader, data.art, { parts: data.parts, index: i, inline: lead });
  else reader.append(lead);
  renderScene(reader, p.visual, { figures: f.figures, inspect: (r) => inspectRef(r), figure: (k) => openFigure(k), state: s.visual, change: saveState });
  const q = p.quotation;
  reader.append(
    el(
      "blockquote",
      "ed-quote ed-column",
      el("div", "ed-kicker", f.references[q.ref].kind === "source" ? "原文节选" : "精读摘录"),
      el("p", "ed-excerpt", q.excerpt),
      q.translation ? prose("研读译文　" + q.translation) : null,
      proofButton(q.ref, q.excerpt, true),
    ),
  );
  for (const v of p.paragraphs.slice(1)) reader.append(paragraph(v));

  const probeSlot = el("div", "ij-probe-slot");
  const refreshProbes = () => {
    renderPartProbes(probeSlot, loadProbes("work", f.id, row?.id || ""), partNo, {
      resolver,
      onInspectRef: (r, ex) => inspectRef(r, ex, { partIndex: i }),
      onEscalateWhole: (pr) => openWorkInterject({ part: partNo, ref: pr.ref || q.ref, excerpt: pr.excerpt || "", seed: pr.question }),
    });
  };
  reader.append(
    el(
      "div",
      "ed-column ed-actions",
      button(
        "从这里插问",
        () =>
          openWorkInterject({
            part: partNo,
            ref: q.ref,
            excerpt: q.excerpt,
            onProbeAttached: refreshProbes,
          }),
        "ij-trigger",
      ),
    ),
    probeSlot,
  );
  refreshProbes();

  const reasoning = fold("检验这一步怎样推出结论");
  const own = anchor("", "#mine");
  own.setAttribute("aria-live", "polite");
  function updateOwn() {
    const value = argumentStatus(data, session);
    own.textContent = value ? "我的推论 · " + value + " ↗" : "用本书前提提出自己的推论 ↗";
    const note = activeConditions(i);
    conditions.hidden = !note;
    conditions.replaceChildren(
      ...(note ? [prose(note + " 本页正文仍显示这份读法编成时的解释。", "ed-caption"), button("带着这些条件重读全篇 ↗", () => compose({ whole: true, ref: p.quotation.ref }))] : []),
    );
  }
  updateOwn();
  reasoning.append(own);
  renderReason(reasoning, p.graph, {
    inspect: (r) => inspectRef(r),
    state: s.reason,
    change: () => {
      saveState();
      updateOwn();
    },
    download: async () => {
      try {
        const res = await fetch(api + "argdown?" + new URLSearchParams({ id: f.id, edition: row.id, part: i + 1 }));
        const text = await res.text();
        if (!res.ok) throw Error(text);
        downloadable(f.id + "-" + num(i) + ".argdown", text);
      } catch (e) {
        tip(e.message);
      }
    },
  });
  reasoning.open = !!s.graphOpen;
  reasoning.ontoggle = () => {
    if (reasoning.isConnected) {
      s.graphOpen = reasoning.open;
      saveState();
    }
  };
  reader.append(reasoning);
  if (partTarget()?.claim)
    requestAnimationFrame(() => {
      if (!reasoning.isConnected) return;
      const id = partTarget()?.claim;
      const source = reasoning.querySelector('[data-source="' + id + '"]');
      if (source) source.open = true;
      const target = source || reasoning.querySelector('[data-reason-control="rule:' + id + '"]')?.closest("li") || reasoning;
      target.scrollIntoView({ block: target === reasoning ? "start" : "center" });
    });
  const c = p.challenge;
  reader.append(
    el(
      "aside",
      "ed-column ed-proposal",
      el("h2", "", "由此再推一步"),
      el("small", "", "模型提出的猜想"),
      prose(c.hypothesis),
      el("small", "", "另一种解释"),
      prose(c.rival),
      el("small", "", "怎样区分"),
      prose(c.observation),
      button("在书里继续追问 ↗", () => compose({ ref: q.ref, seed: c.hypothesis + "\n" + c.rival })),
    ),
  );
  const exercise = fold("换个情境试一试", prose(c.transfer), field("先写下自己的解释", s, "trial"), fold("对照一种读法", prose(c.response)));
  const material = fold(
    "本节读了哪些材料",
    ...p.sections.map((k) => button(sectionTitle(k), () => desk.browse(k), "ed-work")),
    prose("细读包包含 " + p.readRefs.length + " 段材料。" + (p.imagePages?.length ? "对读原页图像 PDF " + p.imagePages.join("、") + "。" : ""), "ed-caption"),
    reviewNote(p.review),
  );
  const passages = fold("核对选段范围");
  passages.ontoggle = () => {
    if (!passages.open || passages.childElementCount > 1) return;
    const groups = new Map();
    for (const id of p.readRefs) {
      const r = f.references[id],
        kind = lang[r.kind];
      if (!groups.has(kind)) groups.set(kind, []);
      groups.get(kind).push(id);
    }
    for (const [name, ids] of groups) {
      passages.append(
        fold(
          name + " · " + ids.length + " 段",
          ...ids.map((id) => {
            const r = f.references[id];
            return button(r.locator + "　" + r.text.slice(0, 56) + (r.text.length > 56 ? "…" : ""), () => inspectRef(id), "ed-work");
          }),
        ),
      );
    }
  };
  material.append(passages);
  const links = data.links.map((l, k) => [l, k]).filter(([l]) => [l.a, l.b].includes(i + 1));
  reader.append(exercise, writebox(i, [q.ref, ...p.paragraphs.flatMap((v) => v.refs)]), material);
  const ids = [q.ref, ...p.paragraphs.flatMap((v) => v.refs), ...p.visual.items.map((e) => e.ref), ...p.graph.sources.flatMap((s) => s.refs)];
  const pages = new Set(ids.map((k) => f.references[k]?.page).filter(Boolean));
  for (const [l, lens] of (current.lenses || []).entries()) {
    const candidates = lens.movements
      .map((m, j) => {
        const shared = [...new Set([...m.paragraphs, ...m.visual.panels].flatMap((x) => x.refs))];
        const score = shared.reduce((sum, id) => sum + (ids.includes(id) ? 2 : pages.has(f.references[id]?.page) ? 1 : 0), 0);
        return { score, m, j };
      })
      .sort((a, b) => b.score - a.score);
    const match = candidates[0];
    if (match?.score)
      reader.append(
        el(
          "aside",
          "ed-column ed-proposal",
          el("small", "", "同一材料在另一种全篇读法里"),
          el("h2", "", match.m.title),
          prose(match.m.visual.turn),
          anchor("从这里读《" + lens.title + "》 ↗", "#lens-" + l + "-" + match.j),
        ),
      );
  }
  const items = (current.companions || []).filter((x) => x.pages.some((n) => pages.has(n)));
  if (items.length) {
    const related = fold("用到相同原页的精选图读");
    for (const item of items) {
      const a = anchor(item.title + " ↗", item.url, "ed-work");
      a.append(el("small", "", "同读 PDF " + item.pages.filter((n) => pages.has(n)).join("、") + " 页"));
      a.target = "_blank";
      a.rel = "noopener";
      related.append(a);
    }
    reader.append(related);
  }
  if (links.length)
    reader.append(
      el(
        "div",
        "ed-actions ed-related",
        el("small", "", "连到别处"),
        ...links.map(([l, k]) =>
          button(l.title + " ↗", () => {
            session.pair = k;
            saveState();
            go("return");
          }),
        ),
      ),
    );
  showResearch(i + 1);
  reader.append(tail(i === 0 ? "home" : i - 1, i + 1));
}

function joint() {
  reader.append(header(data.title, "回到全篇"));
  const changed = Object.keys(suspended())
    .map((step) => Number(step) - 1)
    .filter((i) => data.parts[i])
    .map(activeConditions);
  if (changed.length)
    reader.append(
      el(
        "aside",
        "ed-reading-status",
        ...changed.map((t) => prose(t, "ed-caption")),
        prose("下方是这份读法编成时的合读与解释。可带着这些条件另读全篇。", "ed-caption"),
        button("带着这些条件重读全篇 ↗", () => compose({ whole: true })),
      ),
    );
  reader.append(el("div", "ed-column", prose(data.returnTo)));
  const pair = data.links[session.pair || 0];
  if (pair) {
    const choices = el("nav", "ed-pairnav");
    data.links.forEach((l, i) => {
      const b = button(l.title, () => {
        session.pair = i;
        saveState();
        renderCurrent();
      }, "ed-pair");
      b.setAttribute("aria-pressed", String(pair === l));
      choices.append(b);
    });
    const comparison = el("div", "ed-twins");
    for (const [k, r] of [
      [pair.a - 1, pair.left],
      [pair.b - 1, pair.right],
    ]) {
      const sc = data.parts[k],
        fragment = f.references[r];
      const model = compileModel(sc.graph),
        off = getPart(k).reason.off || [];
      const result = model.run(new Set(off)).get(sc.graph.root);
      const exact = sc.quotation.ref === r ? sc.quotation.excerpt : "";
      const text = exact || fragment.quote || fragment.text;
      comparison.append(
        el(
          "section",
          "",
          anchor(num(k) + "　" + sc.title + " ↗", "#p" + (k + 1)),
          proofButton(r, exact, true),
          el("blockquote", "", text),
          off.length ? prose("你已改动此段推理。当前图中结论" + STATUS_LABEL[result] + "，合读时请重新判断这一端的作用。", "ed-caption") : null,
        ),
      );
    }
    reader.append(
      choices,
      el("div", "ed-kicker", pair.relation),
      el("h2", "", pair.title),
      comparison,
      el("article", "ed-column", prose(pair.reading), prose(pair.ask, "ed-deck"), button("从这两处接着读 ↗", () => compose({ ref: pair.left, seed: pair.ask, related: [pair.right] }))),
      writebox(null, [pair.left, pair.right]),
    );
  } else reader.append(writebox(null, [data.parts[0].quotation.ref]));
  reader.append(reviewNote(data.review), tail(data.parts.length - 1, "lab"));
}

function practice() {
  reader.append(el("div", "ed-kicker", data.title + "　／　方法演练"));
  renderExperiment(reader, data.experiment, { state: session.lab, change: saveState, inspect: (r) => inspectRef(r) });
  reader.append(writebox(null, data.experiment.refs));
  if (works.length > 1) reader.append(button("到另一部作品里试这个方法 ↗", transfer));
  reader.append(tail("home", "home"));
}

function transfer() {
  const { body, close } = modal("试用本作的方法");
  const source = { work: f.id, edition: row.id };
  const booksSelect = el("select");
  for (const w of works.filter((w) => w.id !== f.id)) {
    const option = el("option", "", w.title);
    option.value = w.id;
    booksSelect.append(option);
  }
  const q = el("textarea");
  q.value = session.labDraft?.draft || "在这部作品中，哪两种读法也可以这样区分？什么情况下这个方法会失效？";
  const err = el("p", "ed-error");
  const submitBtn = button(
    "发送检验",
    async () => {
      if (!q.value.trim()) {
        err.textContent = "请写下想检验的问题。";
        return;
      }
      submitBtn.disabled = true;
      try {
        const target = await call("edition?" + new URLSearchParams({ id: booksSelect.value }));
        await submit({ id: booksSelect.value, fingerprint: target.book.fingerprint, transfer: source, question: q.value, conditions: stateContext() });
        close();
      } catch (e) {
        err.textContent = e.message;
        submitBtn.disabled = false;
      }
    },
    "ed-button",
  );
  body.append(
    prose(data.experiment.insight),
    el("label", "ed-label", "到哪部作品里试", booksSelect),
    el("label", "ed-label", "要检验的问题", q),
    prose("将把这项假想演练、当前条件和提问发送到目标作品，续读保存在目标作品的“我的思路”中。", "ed-caption"),
    err,
    submitBtn,
  );
}

function nav() {
  const n = el("nav", "ed-chapnav");
  n.setAttribute("aria-label", "阅读次序");
  for (const [hash, t] of [
    ["home", "全篇"],
    ...data.parts.map((a, i) => ["p" + (i + 1), num(i)]),
    ["return", "合读"],
    ["lab", "演练"],
    ...(f.sections.length > 6 ? [["routes", "原章"]] : []),
    ["mine", "我的推论"],
    ["notebook", "作品底稿"],
  ]) {
    const b = anchor(t, "#" + hash, "ed-menuitem");
    if (hash === page || (hash.startsWith("p") && partIndex() === Number(hash.slice(1)) - 1)) b.setAttribute("aria-current", "page");
    if (hash.startsWith("p")) {
      b.title = data.parts[Number(hash.slice(1)) - 1].title;
      b.setAttribute("aria-label", t + " " + b.title);
    }
    n.append(b);
  }
  n.append(button("续问 ↗", () => compose(), "ed-ask-link"));
  return n;
}

function available() {
  reader.append(header(f.creator + "　／　" + status(), f.title));
  if (current.stale) reader.append(prose("这份读法所依据的材料或版本已变。请回到原文或重新编创。", "ed-error"), anchor("查看当前版 ↗", route(f.id)));
  const title = works.find((w) => w.id === f.id)?.question;
  if (title) reader.append(prose(title, "ed-deck"));
  reader.append(
    el(
      "div",
      "ed-actions",
      button("编创全篇", () => compose({ initial: true }), "ed-button"),
      button("选择问题继续读 ↗", () => compose()),
      anchor("作品底稿 ↗", "#notebook"),
      f.curatedRelease ? anchor("打开精选图读 ↗", refURL()) : null,
    ),
  );
  const notes = f.sections.filter((s) => s.noteIds?.length);
  reader.append(prose(notes.length + " 个精读单元　·　" + Object.keys(f.figures).length + " 幅图版　·　" + f.edition, "ed-caption"));
  if (!notes.length) reader.append(prose("当前是原文索引，尚未挂接精读。可以按现有材料生成试读，或补全档案后扫描。", "ed-caption"));
  if (renderOverview) {
    renderOverview(reader, f, { inspect: (id) => inspectRef(id), browse: (id) => desk.browse(id), figure: (id) => openFigure(id) });
    return;
  }
  reader.append(el("h2", "", "沿作品原来的篇章阅读"));
  for (const ch of f.chapters) {
    const items = ch.sectionIds.map((id) => button(sectionTitle(id), () => desk.browse(id), "ed-work"));
    reader.append(fold(ch.title, ...items));
  }
}

function renderV1Work() {
  page = location.hash.slice(1) || "home";
  if (enhanced === false) reader.append(el("aside", "ed-note", prose(compatibility, "ed-caption"), button("打开我的思路与导出 ↗", notebook)));
  if (!data) {
    if (page === "notebook") archiveNotebook();
    else {
      page = "home";
      available();
    }
    return;
  }
  let i = partIndex();
  if (i != null && !data.parts[i]) {
    i = null;
    page = "home";
  }
  if (page !== "home") reader.append(nav());
  if (i != null) {
    const claim = partTarget()?.claim;
    if (claim && compileModel(data.parts[i].graph).nodes.has(claim)) {
      const g = data.parts[i].graph;
      getPart(i).reason.focus = g.rules.find((v) => v.id === claim)?.to || (g.claims.some((v) => v.id === claim) ? claim : g.root);
      getPart(i).graphOpen = true;
    }
    session.position = i;
    scene(i);
  } else if (page === "return") joint();
  else if (page === "lab") practice();
  else if (page === "notebook") archiveNotebook();
  else if (page === "mine")
    renderMyArgument(reader, data, session, {
      read: (idx) => {
        getPart(idx).graphOpen = true;
        saveState();
        go("p" + (idx + 1));
      },
      change: saveState,
      ask: (ids, text) => compose({ ref: ids[0], seed: text, related: ids.slice(1, 4) }),
      save: (a, b, refs, prompt) => saveRecord(a, b, refs, null, prompt),
    });
  else if (page === "routes")
    renderRoutes(reader, f, data, {
      state: (session.routes ??= {}),
      change: saveState,
      inspect: (r) => inspectRef(r),
      browse: (id) => desk.browse(id),
      ask: (ids, text) => compose({ ref: ids[0], seed: text, related: ids.slice(1, 4) }),
      read: (idx) => go("p" + (idx + 1)),
    });
  else top();
  reader.append(el("footer", "ed-foot", el("small", "", f.creator + "　·　" + status() + "　·　模型读法，未经人工审定"), button("查编创依据", editionInfo)));
  document.title = (i != null ? data.parts[i].title : page === "notebook" ? "作品底稿 · " + f.title : data.title) + " · Locus";
}

function renderWorkWorkshop() {
  const readingMeta = getActiveReadingMeta();
  const focusIdx = workshopReturn?.partIndex ?? activePartIndex ?? 0;
  renderWorkshop(reader, {
    scope: "work",
    ident: f.id,
    edition: row,
    content: data || { title: f.title, fingerprint: f.fingerprint, parts: [] },
    activeReading: readingMeta.reading,
    activeReadingLabel: readingMeta.label,
    rivalIndex,
    focusPartIndex: focusIdx,
    returnLabel: `← 回到第 ${num(focusIdx)} 节正文（保留当前读法与已暂停前提）`,
    advisories: Array.isArray(current?.advisories) ? current.advisories : [],
    getPartState: getPartForActiveReading,
    folio: f,
    versions: [
      ...personalReadings(),
      ...(current.versions || []).map((v) => ({ ...v, visibility: "public" })),
    ],
    lenses: current.lenses || [],
    session,
    currentModel: current.model || "",
    xray: xrayMode,
    initialTab: workshopTab,
    onToggleXray: (next) => {
      xrayMode = next;
      syncXrayClass();
      renderCurrent();
    },
    onSwitchImmersive: returnFromWorkshop,
    onReturnToReading: returnFromWorkshop,
    onInspectRef: (r, ex) => inspectRef(r, ex),
    onOpenFigure: (fig) => openFigure(fig),
    onBrowseSection: (sid) => desk?.browse?.(sid),
    onDownloadArgdown: async (partNo) => {
      try {
        const res = await fetch(api + "argdown?" + new URLSearchParams({ id: f.id, edition: row?.id || "", part: partNo }));
        const text = await res.text();
        if (!res.ok) throw Error(text);
        downloadable(f.id + "-" + num(partNo - 1) + ".argdown", text);
      } catch (e) {
        tip(e.message);
      }
    },
    onCompose: compose,
    onTransfer: transfer,
    onJobStarted: (j) => pending(j),
    saveState,
    saveRecord,
    apiCall: call,
    renderNotebook,
    renderLensesFn: renderLenses,
    desk,
    resolver: createReferenceResolver(f),
    personalReadings,
    openPersonalNotes: notebook,
    routeFn: route,
  });
}

function renderConceptCurrent() {
  if (!conceptData) return;
  const edition = conceptData.edition || null;
  const content = edition?.content || conceptData.concept?.content || conceptData.content || conceptData;
  const books = conceptData.books || {};
  const resolver = createReferenceResolver(null, books);
  applyTheme(content.palette, content.typography);
  syncXrayClass();

  if (viewMode === "workshop") {
    renderWorkshop(reader, {
      scope: "concept",
      ident: conceptSlug,
      edition,
      content,
      folio: null,
      versions: conceptData.versions || [],
      lenses: [],
      session: { parts: {}, lab: {} },
      currentModel: conceptData.model || "",
      xray: xrayMode,
      initialTab: workshopTab,
      onToggleXray: (next) => {
        xrayMode = next;
        syncXrayClass();
        renderCurrent();
      },
      onSwitchImmersive: () => {
        viewMode = "immersive";
        renderModeSwitch();
        renderCurrent();
      },
      onInspectRef: (r, ex) => inspectRef(r, ex),
      onOpenFigure: (fig) => openFigure(fig),
      onJobStarted: (j) => pending(j),
      apiCall: call,
      resolver,
      routeFn: (id, ed, h) => conceptRoute(id, ed, h),
    });
    document.title = `编辑工坊 · ${content.title || conceptSlug} · Locus`;
    return;
  }

  renderConceptTheatre(reader, {
    slug: conceptSlug,
    edition,
    content,
    books,
    probes: conceptData.probes || [],
    resolver,
    xray: xrayMode,
    rivalIndex,
    onSwitchRival: (idx) => {
      rivalIndex = idx;
      renderCurrent();
    },
    onInspectRef: (r, ex) => inspectRef(r, ex),
    onOpenFigure: (fig) => openFigure(fig),
    onInterject: (ctx) =>
      openInterjectModal({
        ...ctx,
        apiCall: call,
        resolver,
        onProbeAttached: () => renderCurrent(),
        onWholeStarted: (job, payload) =>
          pending({ ...job, wid: conceptSlug, slug: conceptSlug, scope: "concept", input: payload, question: payload.question }),
      }),
    onOpenWholeJob: (job, payload) =>
      pending({ ...job, wid: conceptSlug, slug: conceptSlug, scope: "concept", input: payload, question: payload.question }),
  });
  document.title = `${content.title || conceptSlug} · Locus`;
}

function renderCurrent() {
  cleanupSelectionPopover?.();
  cleanupSelectionPopover = null;
  activePartObserver?.disconnect();
  activePartObserver = null;
  reader.replaceChildren();
  syncXrayClass();

  if (activeScope === "home") {
    resetTheme();
    renderTheatreHome(reader, {
      works,
      concepts,
      apiCall: call,
      onOpenWork: (wid) => location.assign(route(wid)),
      onOpenConcept: (slug) => location.assign(conceptRoute(slug)),
      onJobStarted: (j) => pending(j),
      onRefreshCorpus: async () => {
        const res = await call("corpus");
        works = res.works || [];
        if (Array.isArray(res.concepts)) concepts = res.concepts;
        return res;
      },
      tip,
    });
    document.title = "Locus · 视觉研读剧场";
    return;
  }

  if (activeScope === "concept") {
    renderConceptCurrent();
    cleanupSelectionPopover = attachSelectionPopover(reader, ({ part, ref, excerpt }) => {
      const edition = conceptData?.edition || null;
      openInterjectModal({
        scope: "concept",
        ident: conceptSlug,
        edition: edition?.id || "",
        part,
        ref,
        excerpt,
        resolver: createReferenceResolver(null, conceptData?.books || {}),
        apiCall: call,
        onProbeAttached: () => renderCurrent(),
        onWholeStarted: (job, payload) =>
          pending({ ...job, wid: conceptSlug, slug: conceptSlug, scope: "concept", input: payload, question: payload.question }),
      });
    });
    return;
  }

  // Work Scope
  const isV2 = Boolean(data && (Number(data.schemaVersion) >= 2 || data.landscape || data.parts?.some((p) => p.exhibit)));
  if (isV2 || data?.palette || data?.typography) {
    applyTheme(data?.palette, data?.typography);
  } else {
    applyTheme(null, "editorial-serif");
  }

  if (viewMode === "workshop") {
    renderWorkWorkshop();
    document.title = `编辑工坊 · ${data?.title || f.title} · Locus`;
    return;
  }

  if (isV2) {
    renderV2WorkImmersive();
    reader.append(el("footer", "ed-foot", el("small", "", f.creator + "　·　" + status() + "　·　模型读法，未经人工审定"), button("查编创依据", editionInfo)));
    document.title = (data.title || f.title) + " · Locus";
  } else {
    renderV1Work();
  }

  if (data) {
    cleanupSelectionPopover = attachSelectionPopover(reader, ({ part, ref, excerpt }) => {
      openWorkInterject({ part, ref, excerpt });
    });
  }
}

function tools() {
  const btns = [button("馆藏与概念", shelf, "ed-collection-btn")];
  if (activeScope === "work" && f) {
    btns.push(
      button("原文与精读", () => desk?.browse?.()),
      button("我的思路" + (bookmarks().length ? " · " + bookmarks().length : ""), notebook),
    );
  }
  $("tools").replaceChildren(...btns);
}

async function loadEnhancedHelpers() {
  for (const sheet of ["notebook", "lenses", "overview"]) {
    if (!document.querySelector(`link[href="/reader/${sheet}.css"]`)) {
      const file = document.createElement("link");
      file.rel = "stylesheet";
      file.href = "/reader/" + sheet + ".css";
      document.head.append(file);
    }
  }
  const [notes, lensesMod, overview] = await Promise.all([import("./notebook.js"), import("./lenses.js"), import("./overview.js")]);
  ({ renderNotebook, renderResearch } = notes);
  ({ renderLenses } = lensesMod);
  ({ renderOverview } = overview);
}

async function open() {
  const q = new URLSearchParams(location.search);
  const corpusRes = await call("corpus");
  works = corpusRes.works || [];
  if (Array.isArray(corpusRes.concepts)) concepts = corpusRes.concepts;
  else {
    call("concepts")
      .then((r) => {
        concepts = Array.isArray(r) ? r : r.concepts || r.items || [];
      })
      .catch(() => {});
  }

  if (q.get("mode") === "workshop") viewMode = "workshop";

  const conceptParam = q.get("concept");
  const idParam = q.get("id");

  if (!conceptParam && !idParam) {
    activeScope = "home";
    renderTrail();
    renderModeSwitch();
    tools();
    renderCurrent();
    const job = read("job");
    if (job) pending(job);
    return;
  }

  if (conceptParam) {
    activeScope = "concept";
    conceptSlug = conceptParam;
    const eq = new URLSearchParams({ slug: conceptSlug });
    if (q.get("edition")) eq.set("edition", q.get("edition"));
    conceptData = await call("concept?" + eq);
    const edition = conceptData.edition || null;
    const content = edition?.content || conceptData.concept?.content || conceptData.content || conceptData;
    const books = conceptData.books || {};
    drawer?.destroy?.();
    drawer = createProvenanceDrawer({
      books,
      onAsk: ({ ref, figure, excerpt, partIndex }) =>
        openInterjectModal({
          scope: "concept",
          ident: conceptSlug,
          edition: edition?.id || "",
          part: (partIndex || 0) + 1,
          ref: ref || "",
          figure: figure || "",
          excerpt: excerpt || "",
          resolver: createReferenceResolver(null, books),
          apiCall: call,
          onProbeAttached: () => renderCurrent(),
          onWholeStarted: (job, payload) =>
            pending({ ...job, wid: conceptSlug, slug: conceptSlug, scope: "concept", input: payload, question: payload.question }),
        }),
    });
    recordTrail({ kind: "concept", id: conceptSlug, title: content.title || conceptSlug, url: conceptRoute(conceptSlug, edition?.id || "") });
    renderModeSwitch();
    tools();
    renderCurrent();
    const job = read("job");
    if (job) pending(job);
    return;
  }

  // Work mode (?id=...)
  activeScope = "work";
  const id = idParam;
  incomingConceptSlug = q.get("fromConcept") || "";
  incomingRefParam = q.get("ref") || "";
  const rivalParam = Number(q.get("rival"));
  rivalIndex = Number.isInteger(rivalParam) && rivalParam >= 0 ? rivalParam : 0;

  const editionQuery = new URLSearchParams({ id });
  if (q.get("edition")) editionQuery.set("edition", q.get("edition"));
  current = await call("edition?" + editionQuery);
  enhanced = Array.isArray(current.lenses);
  if (enhanced) {
    try {
      await loadEnhancedHelpers();
    } catch {
      enhanced = false;
    }
  }
  f = current.book;
  row = current.edition;
  data = row?.content;
  const hashInit = location.hash.slice(1);
  page = hashInit || "home";
  if ((Number(data?.schemaVersion) >= 2 || data?.landscape) && ["notebook", "mine", "lab", "routes"].includes(hashInit)) {
    viewMode = "workshop";
    workshopTab = hashInit === "notebook" ? "compare" : "reasoning";
  }
  store("recent", id);
  history.replaceState(
    null,
    "",
    route(id, q.get("edition") || "", hashInit, {
      rival: rivalIndex,
      fromConcept: incomingConceptSlug,
      ref: incomingRefParam,
    }),
  );
  key = "session:" + id + ":" + (row?.id || "archive");
  session = read(key, { parts: {}, lab: {} });
  desk?.destroy?.();
  desk = evidenceDesk(f, {
    onAsk: enhanced ? (ref) => compose({ ref }) : null,
    onFigureAsk: enhanced ? (figure) => compose({ whole: true, figure }) : null,
    bookmarks,
    pin,
    recordsFor: (r) => journal().filter((x) => x.fingerprint === f.fingerprint && x.refs.includes(r)),
    revisit: notebook,
  });
  drawer?.destroy?.();
  drawer = createProvenanceDrawer({
    folio: f,
    desk,
    onAsk: ({ ref, figure, excerpt, partIndex }) =>
      openWorkInterject({ part: (partIndex ?? partIndexValue()) + 1, ref: ref || "", figure: figure || "", excerpt: excerpt || "" }),
    bookmarks,
    pin,
    recordsFor: (r) => journal().filter((x) => x.fingerprint === f.fingerprint && x.refs.includes(r)),
    revisit: notebook,
  });
  recordTrail({ kind: "work", id: f.id, title: f.title, edition: row?.id || "", url: route(f.id, row?.id || "") });
  renderModeSwitch();
  tools();
  renderCurrent();
  if (enhanced) {
    const job = read("job");
    if (job) pending(job);
  }
}

function partIndexValue() {
  return partIndex() ?? 0;
}

window.addEventListener("hashchange", () => {
  desk?.close();
  drawer?.close();
  page = location.hash.slice(1) || "home";
  if (activeScope === "work" && data) {
    const isV2 = Number(data.schemaVersion) >= 2 || Boolean(data.landscape) || Boolean(data.parts?.some((p) => p.exhibit));
    if (!isV2 && viewMode === "immersive") {
      renderCurrent();
      reader.focus({ preventScroll: true });
      window.scrollTo(0, 0);
      return;
    }
    const target = partTarget();
    if (target) {
      activePartIndex = target.index;
      document.getElementById(`work-part-${target.index + 1}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
      recordTrail({ kind: "passage", id: f.id, part: `第 ${target.index + 1} 节`, title: f.title, url: route(f.id, row?.id || "", `p${target.index + 1}`, { rival: rivalIndex }) });
    }
  }
});

open().catch((e) => {
  resetTheme();
  reader.replaceChildren(header("作品", "剧场暂时无法打开"), prose(e.message), button("回到剧场大厅或打开馆藏", shelf, "ed-button"));
});
