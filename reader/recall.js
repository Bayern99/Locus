import {journal} from "./journal.js";

const journals = new Map();
const modes = [
  ["works", "原有作品阅读", "章节、精读笔记和原页"],
  ["text", "完整文字", "用文字逐条读同一组材料"],
  ["visual", "视觉研读", "在图中对读同一组材料"],
];

function node(tag, className, ...children) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  el.append(...children);
  return el;
}

function action(label, work, primary = false) {
  const button = node("button", primary ? "recall-primary" : "", label);
  button.type = "button";
  button.addEventListener("click", work);
  return button;
}

function clock(ms) {
  const seconds = Math.max(0, Math.floor(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function openRecall({work, release, openPage}) {
  if (document.querySelector("dialog.recall[open]") || !work.recall?.questions?.length) return;
  const {questions, version} = work.recall;
  const key = `${work.id}/${release}/${version}`;
  const dialog = node("dialog", "recall");
  const title = node("h2", "", "合上作品试讲一遍");
  title.id = "recall-title";
  dialog.setAttribute("aria-labelledby", title.id);
  const close = action("关闭", () => dialog.close());
  const section = node("div", "recall-body");
  const warning = node("p", "recall-warning", "本机存储不可用，请在关闭前导出已提交记录。");
  warning.setAttribute("role", "status");
  warning.hidden = true;
  dialog.append(node("header", "", title, close), warning, section);

  let stored = journals.get(key);
  if (!stored) {
    stored = {};
    stored.journal = journal("atlas-recall-" + work.id, key, () => {
      stored.failed = true;
      if (stored.warning) stored.warning.hidden = false;
    });
    journals.set(key, stored);
  }
  stored.warning = warning;
  warning.hidden = !stored.failed;
  const j = stored.journal;
  let state = j.draft("attempt") ?? {screen: "home"};
  let ticker;

  function save(update) {
    state = {...state, ...update};
    j.save("attempt", state);
  }

  function move(screen, heading, content, focus = true) {
    clearInterval(ticker);
    dialog.dataset.screen = screen;
    title.textContent = heading;
    section.replaceChildren(content);
    dialog.scrollTop = 0;
    if (focus && dialog.open) {
      title.tabIndex = -1;
      title.focus({preventScroll: true});
    }
  }

  function download() {
    return action("导出记录", () => j.download());
  }

  function startAnswer() {
    save({screen: "answer", writingAt: Date.now()});
    showAnswer();
  }

  function showHome(focus) {
    save({screen: "home", mode: null, studyAt: null, studyMs: null, writingAt: null, responses: {}, entry: null});
    const intro = node("p", "recall-lead", `${work.name} · 用四道题重建全篇、连接两处材料，并用到一个新例子。`);
    const timer = node("details", "recall-modes", node("summary", "", "先计时研读"));
    for (const [mode, label, help] of modes) {
      const button = action(label, () => {
        save({screen: "study", mode});
        showStudy(true);
      });
      timer.append(node("div", "recall-mode", button, node("span", "", help)));
    }
    const content = node("div", "recall-inner", intro,
      action("直接作答", startAnswer, true), timer);
    const previous = j.entries("answer").at(-1);
    if (previous) {
      content.append(node("div", "recall-actions",
        action("查看上次原答", () => viewEntry(previous)), download()));
    }
    move("home", "合上作品试讲一遍", content, focus);
  }

  function showStudy(focus) {
    const mode = modes.find(([id]) => id === state.mode);
    const src = state.mode === "works"
      ? "/works?" + new URLSearchParams({book: work.book, baseline: "1"})
      : "/atlas?" + new URLSearchParams({id: work.id, study: "1", ...(state.mode === "text" && {text: "1"})});
    const frame = node("iframe");
    frame.title = mode[1] + " · " + work.name;
    frame.src = src;
    const status = node("output", "recall-clock", "材料可读后开始");
    status.setAttribute("aria-live", "off");
    const start = action("开始计时", () => {
      save({studyAt: Date.now()});
      start.hidden = true;
      finish.disabled = false;
      updateClock();
    }, true);
    const finish = action("结束研读并作答", () => {
      save({studyMs: Math.max(0, Date.now() - state.studyAt)});
      startAnswer();
    }, true);
    start.disabled = true;
    frame.addEventListener("load", () => start.disabled = false, {once: true});
    start.hidden = !!state.studyAt;
    finish.disabled = !state.studyAt;
    function updateClock() {
      status.value = state.studyAt ? "研读 " + clock(Date.now() - state.studyAt) : "材料可读后开始";
    }
    const tools = node("div", "recall-actions", start, finish, status,
      action("取消本次计时", () => showHome(true)));
    move("study", mode[1], node("div", "recall-study", tools, frame), focus);
    updateClock();
    ticker = setInterval(updateClock, 1000);
  }

  function showAnswer(focus = true) {
    const form = node("form", "recall-inner");
    form.append(node("p", "recall-lead", "请先收起作品与其他资料。每题写几句，尽量说出自己的推断和依据。提交后可核对原页。"));
    const fields = new Map();
    for (const q of questions) {
      const field = node("textarea");
      field.rows = 4;
      field.required = true;
      field.maxLength = 4000;
      field.value = state.responses?.[q.id] ?? "";
      const label = node("label", "", node("strong", "", q.title),
        node("span", "", q.prompt), field);
      field.addEventListener("input", () => {
        field.setCustomValidity("");
        save({responses: {...state.responses, [q.id]: field.value}});
      });
      fields.set(q.id, field);
      form.append(node("div", "recall-question", label));
    }
    const submit = node("button", "recall-primary", "提交原答");
    submit.type = "submit";
    form.append(submit);
    form.addEventListener("submit", e => {
      e.preventDefault();
      const responses = Object.fromEntries([...fields].map(([id, field]) => [id, field.value.trim()]));
      const empty = Object.keys(responses).find(id => !responses[id]);
      if (empty) {
        const field = fields.get(empty);
        field.setCustomValidity("请先写下这道题的回答。");
        form.reportValidity();
        return;
      }
      const original = j.append("answer", {
        work: work.id, release, exercise: version, mode: state.mode ?? "direct", responses,
        studyMs: state.studyMs, answerMs: Math.max(0, Date.now() - state.writingAt),
      });
      viewEntry(original);
    });
    move("answer", "写下你的理解", form, focus);
  }

  function viewEntry(original, focus = true) {
    save({screen: "review", entry: original.key, responses: {}});
    const prior = j.draft("assessment/" + original.key) ?? {};
    const marks = {...prior.marks};
    const review = node("div", "recall-inner");
    const timing = [
      original.studyMs != null ? "研读 " + clock(original.studyMs) : "",
      "作答 " + clock(original.answerMs),
    ].filter(Boolean).join("　");
    review.append(node("p", "recall-lead", "原答已保存。按原答实际写明的内容自查。"),
      node("p", "recall-muted", timing));
    function checkbox(prefix, q, item) {
      const id = `${prefix}/${q.id}/${item.id}`;
      const input = node("input");
      input.type = "checkbox";
      input.checked = !!marks[id];
      input.addEventListener("change", () => {
        marks[id] = input.checked;
        saveAssessment();
        updateScore();
      });
      return node("label", "recall-check", input, node("span", "", item.required ? "核心 · " + item.text : item.text));
    }
    for (const q of questions) {
      const refs = node("div", "recall-actions",
        ...q.refs.map(ref => action(`${ref.label} · PDF ${ref.p}`, () => openPage(ref.p))));
      const grid = node("div", "recall-review",
        node("section", "", node("h4", "", "我的原答"), node("p", "recall-response", original.responses[q.id] ?? "")),
        node("section", "", node("h4", "", "参考读法"), node("p", "", q.reading), refs));
      const checks = node("details", "recall-checks", node("summary", "", "对照评分"));
      checks.append(node("h4", "", "原答已交代"), ...q.anchors.map(item => checkbox("anchor", q, item)),
        node("h4", "", "原答有这些严重误读"), ...q.errors.map(item => checkbox("error", q, item)));
      review.append(node("section", "recall-question", node("h3", "", q.title),
        node("p", "recall-muted", q.prompt), grid, checks));
    }
    const revision = node("textarea");
    revision.rows = 4;
    revision.maxLength = 4000;
    revision.value = prior.revision ?? "";
    const score = node("p", "recall-score");
    score.setAttribute("role", "status");
    const confirmation = node("span");
    confirmation.setAttribute("role", "status");
    function result() {
      const anchors = questions.flatMap(q => q.anchors.map(item => ({
        matched: !!marks[`anchor/${q.id}/${item.id}`], required: item.required,
      })));
      const matched = anchors.filter(item => item.matched).length;
      const errors = questions.reduce((n, q) => n + q.errors.filter(item => marks[`error/${q.id}/${item.id}`]).length, 0);
      const passed = anchors.length - matched <= 1 && !errors &&
        anchors.every(item => !item.required || item.matched);
      return {matched, total: anchors.length, errors, passed};
    }
    function updateScore() {
      const {matched, total, errors, passed} = result();
      score.textContent = `自查 ${matched}/${total} · 严重误读 ${errors}${passed ? " · 达到练习判准" : ""}`;
    }
    function saveAssessment() {
      j.save("assessment/" + original.key, {marks, revision: revision.value});
      confirmation.textContent = "";
    }
    revision.addEventListener("input", saveAssessment);
    review.append(node("label", "recall-revision", node("strong", "", "读后我会怎样改判"), revision), score,
      node("p", "recall-muted", "判准为至少 7/8，四项核心全中，严重误读为零。"),
      node("div", "recall-actions", action("保存自查与修订", () => {
        j.append("assessment", {parent: original.key, marks: {...marks}, revision: revision.value.trim(), ...result()});
        confirmation.textContent = "已保存。";
      }, true), download(), action("开始新一次自测", () => showHome(true)), confirmation));
    updateScore();
    move("review", "用原页核对你的判断", review, focus);
  }

  document.body.append(dialog);
  dialog.addEventListener("close", () => {
    clearInterval(ticker);
    stored.warning = null;
    dialog.remove();
  }, {once: true});
  const previous = j.entries("answer").find(a => a.key === state.entry);
  if (state.screen === "review" && previous) viewEntry(previous, false);
  else if (state.screen === "study" && modes.some(([id]) => id === state.mode)) showStudy(false);
  else if (state.screen === "answer") showAnswer(false);
  else showHome(false);
  dialog.showModal();
}
