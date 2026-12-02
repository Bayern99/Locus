import {button, sourceView} from "./plates.js";

const protocol = "salt-register-v1";
const selectedPages = [149, 207, 287, 288, 289, 290, 291, 292, 293, 294, 295, 296, 389, 390, 391];
const versions = {diagram:"95c70d308935b46ad00e",reason:"ff44e9485f235e04be48"};
const studyLimit = 8 * 60_000;
const answerLimit = 10 * 60_000;
const loadLimit = 30_000;
const hour = 3_600_000;
const baseKey = "palace/reason-trial/" + protocol;
const runs = new WeakMap();
const detail = [
  "甲谷地的山口官署出土一批记盐坊的签牌。多数写官仓验收和验收结果，少数写乙村，未见家庭用盐的记录。",
  "乙村各家的灶旁也有盐灼残留。发掘报告只凭灼痕将它们判为家庭自行制盐。两百年后，丙地史官宅旁的一处竖井发现旧签残片。一处同代窖藏里的家族册写本族「最先开井」，册上看不出抄录旧签的痕迹。",
];
const questions = [
  ["官署能管到哪里", "这批签牌支持关于官署活动的什么判断？关于乙村家庭的制盐、用盐与管辖，还能推到哪一步？说明依据。"],
  ["撤去一个理由", "新实验表明，加热买来的盐也会留下同样的灼痕。哪一步推断应当改写？原来的哪些观察仍然有效？写出一项能区别两种解释的观察和可能的结果。"],
  ["沿两条依据改判", "复核发现竖井中有晚期回填，旧签残片可能在史官宅弃用后才进了竖井。怎样分别调整对史官接触、抄录旧签和家族开井自述的判断？还可用什么发现区别这些判断？"],
  ["把两章合起来", "李旻在哪两处具体材料或推理上启发了你的判法？结合甲、乙、丙的例子，从活动发生讲到后来人讲述历史，说明一律只看留下的文字会怎样改变我们对过去的理解。"],
];
const delayedCase = [
  "假想一片渔场。港务署的签条记船主交鱼，沿岸棚址只有渔钩。若干代后，一座书吏旧宅旁的封闭柜中有早期签条，一份家谱说本族首先开辟了这片渔场。",
  "初报把渔钩归为当地人自行制作。新实验证明，本地卷制和外来制品修补都可留下同样的锤痕。",
];
const delayedQuestions = [
  ["从签条看到谁", "不翻材料，写出李旻书中启发你的两个具体观察。用它们说明从渔场活动到家谱叙述，中间有哪些会改变后人认识的环节。"],
  ["新实验改变哪一步", "锤痕诊断力变化后，哪条推断应当降级？哪些观察仍然成立？写出一项能区分两种工艺的进一步观察和不同结果。"],
];

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function clock(ms) {
  const seconds = Math.ceil(Math.max(0, ms) / 1000);
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function download(name, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], {type: "application/json"}));
  const link = element("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

function select(label, entries) {
  const input = element("select");
  input.required = true;
  const placeholder = new Option("请选择", "", true, true);
  placeholder.disabled = true;
  input.append(placeholder, ...entries.map(([value, title]) => new Option(title, value)));
  return [element("label", "", element("span", "", label), input), input];
}

const exposure = [["none", "没有"], ["yes", "有"], ["unknown", "不确定"]];
const experience = [["new", "初次接触"], ["context", "了解这一领域"], ["read", "读过相关章节"]];

function fitSource(frame, book, active, watch) {
  // Some legacy citations open their own document viewer inside the assigned reading.
  function confine() {
    if (!active()) return;
    try {
      const doc = frame.contentDocument;
      if (!doc?.body) return;
      doc.documentElement.dataset.reasonTrialSource = "";
      const style = doc.createElement("style");
      style.textContent = `
        #bar, #outline, .page-head .row a, .page-head .jump, .page-head .row button,
        #reading>.context, .image-panel .source-label a, .checklist a {
          display:none !important;
        }
      `;
      doc.head.append(style);
      doc.addEventListener("click", e => {
        const a = e.target.closest?.("a[href]");
        if (!a) return;
        const dest = new URL(a.href);
        if (dest.origin === location.origin && dest.pathname === "/work/image" &&
            dest.searchParams.get("book") === book && selectedPages.includes(Number(dest.searchParams.get("page")))) {
          return;
        }
        e.preventDefault();
        e.stopImmediatePropagation();
      }, true);
      doc.addEventListener("submit", e => {
        e.preventDefault();
        e.stopImmediatePropagation();
      }, true);
    } catch { watch("source-unavailable"); }
  }
  frame.addEventListener("load", confine);
}

export function trialView(root, {work, release}) {
  runs.get(root)?.();
  const listeners = new AbortController();
  const shell = element("section", "reason-trial");
  const warning = element("p", "reason-trial-warning");
  warning.setAttribute("role", "status");
  warning.hidden = true;
  root.replaceChildren(shell);
  const active = () => shell.isConnected && !listeners.signal.aborted;
  let timer;
  let observer;
  let record = null;
  let writeMemory = false;
  let dialog = null;
  let abortLoad;
  let continued = false;

  function cleanup() {
    clearInterval(timer);
    observer?.disconnect();
    abortLoad?.abort();
    listeners.abort();
  }
  runs.set(root, cleanup);

  function storageError() {
    writeMemory = true;
    warning.hidden = false;
    warning.textContent = "当前浏览器无法保存记录。请在关闭前下载文件。";
  }

  try {
    const id = localStorage.getItem(baseKey + "/current");
    const previous = id && JSON.parse(localStorage.getItem(baseKey + "/" + id));
    if (previous?.protocol === protocol && previous.id === id && previous.work === work.sourceId &&
        ["reading", "answer", "done", "followup", "failed"].includes(previous.screen)) {
      record = previous;
      continued = ["reading", "answer", "followup"].includes(record.screen);
    }
  } catch { storageError(); }

  function persist() {
    if (!record || writeMemory) return;
    try {
      localStorage.setItem(baseKey + "/" + record.id, JSON.stringify(record));
      localStorage.setItem(baseKey + "/current", record.id);
    } catch { storageError(); }
  }

  function event(kind) {
    if (!record || record.events.length >= 100) return;
    record.events.push({kind, at: Date.now()});
    persist();
  }

  document.addEventListener("visibilitychange", () => {
    if (!active()) return cleanup();
    if (["reading", "answer", "followup"].includes(record?.screen)) {
      event(document.hidden ? "hidden" : "visible");
    }
  }, {signal: listeners.signal});

  function move(heading, ...contents) {
    observer?.disconnect();
    clearInterval(timer);
    if (dialog?.open) dialog.close();
    const title = element("h1", "", heading);
    title.tabIndex = -1;
    shell.replaceChildren(title, warning, ...contents);
    if (record) title.focus({preventScroll: true});
    window.scrollTo(0, 0);
  }

  function intake() {
    const intro = element("p", "reason-trial-intro",
      "研读李旻书里的殷墟档案与周原旧记录。系统会随机呈现一种读法。合卷后，你会用同一则新材料说明自己的判断。");
    const [seenLabel, seen] = select("你看过相关图读、试读题或评析吗？", exposure);
    const [familiarLabel, familiar] = select("你对商代卜辞和周原旧记录熟悉到什么程度？", experience);
    const form = element("form", "reason-trial-form", seenLabel, familiarLabel);
    const submit = element("button", "reason-trial-primary", "开始研读");
    submit.type = "submit";
    form.append(submit);
    const notice = element("p", "", "研读最多 8 分钟，合卷作答最多 10 分钟。原答留在此浏览器，可以下载交给评阅者。请只参加一次，答案中请避开姓名、单位和界面名称。");
    form.addEventListener("submit", e => {
      e.preventDefault();
      record = {
        protocol, id: crypto.randomUUID(), work: work.sourceId, release, screen: "reading",
        condition: crypto.getRandomValues(new Uint8Array(1))[0] % 2 ? "reason" : "diagram",
        seen: seen.value, familiarity: familiar.value, started: Date.now(),
        events: [], draft: {},
      };
      persist();
      study();
    });
    move("同书试读", intro, form, notice);
    seen.focus({preventScroll: true});
  }

  function getDownloads() {
    const reviewer = button("下载匿名原答", () => {
      download("原答-" + record.id + ".json", {
        protocol, code: record.id, original: record.original, followup: record.delayed?.original,
      });
    }, "reason-trial-primary");
    reviewer.disabled = !record.original;
    const monitor = button("下载分配与用时", () => {
      const {original, delayed, draft, ...metadata} = record;
      const times = {
        loadMs: record.ready == null ? null : record.ready - record.started,
        studyMs: record.writing == null ? null : record.writing - record.ready,
        answerMs: record.submitted == null ? null : record.submitted - record.writing,
        totalMs: record.submitted == null ? null : record.submitted - record.started,
      };
      const followup = delayed && {
        started: delayed.started, submitted: delayed.submitted, assisted: delayed.assisted,
        review: delayed.review, expired: delayed.expired,
      };
      download("主持记录-" + record.id + ".json", {...metadata, times, followup});
    });
    return element("div", "reason-trial-actions", reviewer, monitor);
  }

  function fail(message) {
    abortLoad?.abort();
    record.screen = "failed";
    record.failure = message;
    event("material-failed");
    finished();
  }

  function study() {
    const finish = button("合卷作答", () => answerStart(), "reason-trial-primary");
    finish.disabled = true;
    const status = element("output", "reason-trial-clock", "正在核对研读材料…");
    const frame = element("iframe", "reason-trial-material");
    frame.title = "本次分配的研读材料";
    frame.setAttribute("sandbox", "allow-same-origin allow-scripts");
    frame.src = "/atlas?" + new URLSearchParams({
      id: work.id, view: record.condition, key: "oracle", "trial-frame": "1",
    });
    const pages = element("details", "reason-trial-pages",
      element("summary", "", "查阅本次原页"));
    pages.append(element("div", "reason-trial-actions", ...selectedPages.map(page => button("PDF " + page, () => {
      const pageView = sourceView(work.book, {page});
      dialog = pageView.dialog;
      pageView.frame.setAttribute("sandbox", "allow-same-origin allow-scripts");
      fitSource(pageView.frame, work.book, active, event);
    }))));
    pages.hidden = true;
    const prompt = element("p", "reason-trial-intro",
      "找出殷墟王室刻辞能让人看见哪些人和活动，以及周原的旧记录能够帮助我们说明什么。准备好后合卷作答。");
    move("研读材料", prompt, element("div", "reason-trial-actions", finish, status), pages, frame);

    abortLoad = new AbortController();
    let verified = false;
    let found = false;
    function showIfReady() {
      if (!active() || !verified || !found || frame.classList.contains("is-ready")) return;
      record.ready ??= Date.now();
      persist();
      finish.disabled = false;
      pages.hidden = false;
      frame.classList.add("is-ready");
      tick();
    }

    const seenFrames = new WeakSet();
    frame.addEventListener("load", () => {
      if (!active()) return;
      try {
        const doc = frame.contentDocument;
        if (!doc?.body || doc.location.pathname !== "/atlas") return;
        doc.body.classList.add("reason-trial-frame");
        function check() {
          for (const nested of doc.querySelectorAll("dialog.source iframe")) {
            if (seenFrames.has(nested)) continue;
            seenFrames.add(nested);
            fitSource(nested, work.book, active, event);
          }
          // Both assigned renderers place their heading after the validated answer arrives.
          if (!doc.querySelector("#reading h1")) return;
          found = true;
          showIfReady();
        }
        observer?.disconnect();
        observer = new MutationObserver(check);
        observer.observe(doc.body, {subtree: true, childList: true});
        check();
      } catch { fail("本次分配的研读材料无法显示。"); }
    });

    fetch("/api/" + record.condition + "/status", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({id: work.id, release, key: "oracle"}),
      signal: abortLoad.signal,
    }).then(r => {
      if (!r.ok) throw Error("无法读取已核对的研读版本。");
      return r.json();
    }).then(result => {
      if (!active() || record.screen !== "reading") return;
      if (!result.version || result.selection?.pages?.join() !== selectedPages.join() ||
          result.version !== versions[record.condition] ||
          (record.stimulus && record.stimulus !== result.version) || record.release !== release) {
        throw Error("研读版本或原页范围与本次试读不一致。");
      }
      record.stimulus = result.version;
      verified = true;
      persist();
      showIfReady();
    }).catch(error => {
      if (error.name !== "AbortError" && active()) fail(error.message);
    });

    const opened = Date.now();
    function tick() {
      if (!active()) return cleanup();
      const now = Date.now();
      if (record.ready != null && now - record.ready >= studyLimit) {
        answerStart();
      } else if (now - opened > loadLimit && (!verified || !found)) {
        fail("研读材料在 30 秒内未能显示。");
      } else if (verified && found) {
        status.value = "研读剩余 " + clock(studyLimit - (now - record.ready));
      }
    }
    timer = setInterval(tick, 250);
  }

  function answerStart() {
    abortLoad?.abort();
    record.screen = "answer";
    record.writing = Date.now();
    persist();
    answer();
  }

  function answer(followup = false) {
    const form = element("form", "reason-trial-form reason-trial-answers");
    const card = element("div", "reason-trial-card",
      ...(followup ? delayedCase : detail).map(p => element("p", "", p)));
    const status = element("output", "reason-trial-clock");
    const answers = followup ? delayedQuestions : questions;
    const owner = followup ? record.delayed : record;
    const draft = owner.draft ??= {};
    const fields = answers.map(([title, prompt], index) => {
      const entry = element("textarea");
      entry.maxLength = 3500;
      entry.rows = 4;
      entry.value = draft[index] || "";
      entry.addEventListener("input", () => {
        draft[index] = entry.value;
        persist();
      });
      form.append(element("label", "", element("strong", "", title), element("span", "", prompt), entry));
      return entry;
    });
    const [aidLabel, aid] = select("你在合卷后查过资料或请过他人、工具帮忙吗？", exposure);
    const [seenLabel, seenCase] = select(followup ? "这七天你复习过本次内容吗？" : "你在作答前见过这则盐坊例题吗？", exposure);
    if (draft.aid) aid.value = draft.aid;
    if (draft.seen) seenCase.value = draft.seen;
    aid.addEventListener("change", () => { draft.aid = aid.value; persist(); });
    seenCase.addEventListener("change", () => { draft.seen = seenCase.value; persist(); });
    const submit = element("button", "reason-trial-primary", "提交原答");
    submit.type = "submit";
    form.append(aidLabel, seenLabel, element("div", "reason-trial-actions", submit, status));
    function save(expired) {
      owner.original = fields.map(field => field.value.trim());
      owner.submitted = Date.now();
      owner.assisted = aid.value || "unanswered";
      owner[followup ? "review" : "seenCase"] = seenCase.value || "unanswered";
      owner.expired = expired;
      delete owner.draft;
      record.screen = "done";
      persist();
      finished();
    }
    form.addEventListener("submit", e => {
      e.preventDefault();
      save(false);
    });
    move(followup ? "七日回访" : "合卷作答",
      element("p", "reason-trial-intro", "请用自己的话说明判断和依据。到时会保存已经写下的内容。"), card, form);
    const start = followup ? owner.started : owner.writing;
    function tick() {
      if (!active()) return cleanup();
      const remaining = answerLimit - (Date.now() - start);
      status.value = "作答剩余 " + clock(remaining);
      if (remaining <= 0) save(true);
    }
    timer = setInterval(tick, 250);
    tick();
  }

  function finished() {
    const title = record.failure ? "本次材料未能打开" : "原答已保存";
    const body = element("div", "reason-trial-finish");
    if (record.failure) {
      body.append(element("p", "", record.failure));
    } else {
      const readSeconds = Math.round((record.writing - record.ready) / 1000);
      const answerSeconds = Math.round((record.submitted - record.writing) / 1000);
      body.append(element("p", "", "研读 " + readSeconds + " 秒 · 作答 " + answerSeconds + " 秒"));
      const detail = element("details", "", element("summary", "", "查看已交的原答"));
      record.original.forEach((response, i) => detail.append(
        element("h2", "", questions[i][0]), element("p", "", response || "（空白）")));
      body.append(detail);
    }
    body.append(getDownloads());
    if (record.original && !record.delayed) {
      const start = record.submitted + 156 * hour;
      const by = record.submitted + 180 * hour;
      const description = element("p", "", "可用同一浏览器回访。有效窗口为 " +
        new Date(start).toLocaleString() + " 至 " + new Date(by).toLocaleString() + "。");
      const begin = button("开始回访", () => {
        record.delayed = {started: Date.now()};
        record.screen = "followup";
        persist();
        answer(true);
      });
      begin.disabled = Date.now() < start;
      body.append(description, begin);
    } else if (record.delayed?.original) {
      body.append(element("p", "", "七日回访的原答已保存，可随即时原答一起下载。"));
    }
    move(title, body);
  }

  if (continued) event("reloaded");
  if (!record) intake();
  else if (record.screen === "reading") study();
  else if (record.screen === "answer") answer();
  else if (record.screen === "followup") answer(true);
  else finished();
}
