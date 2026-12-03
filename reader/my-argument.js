import {compileModel} from "./studio-logic.js";

const premiseStatus = ["暂缺依据", "有争议", "当前可用"];
const routeStatus = ["暂缺前提", "前提有争议", "前提齐备"];
const names = ["第一条理由", "第二条理由"];
const stepNumber = index => String(index + 1).padStart(2, "0");
const premiseKey = ref => ref?.part + ":" + ref?.id;
const unique = values => [...new Set(values.filter(Boolean))];
const text = value => typeof value === "string" ? value : "";

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child != null && child !== ""));
  return node;
}

function button(label, className, action) {
  const control = element("button", className, label);
  control.type = "button";
  control.onclick = action;
  return control;
}

function status(label, level) {
  const item = element("span", "mp-mine-status", label);
  item.dataset.level = level;
  return item;
}

function makeReason() {
  return {premises: [], method: ""};
}

function lookup(data, session) {
  const steps = data?.parts || [];
  const byStep = new Map();
  function evidence(index) {
    if (byStep.has(index)) return byStep.get(index);
    const step = steps[index];
    if (!step?.graph?.root) return null;
    const model = compileModel(step.graph);
    const off = new Set(session.parts?.[index]?.reason?.off || []);
    const values = model.run(off);
    const sources = new Set(step.graph.sources.map(node => node.id));
    const present = {step, model, values, off, sources};
    byStep.set(index, present);
    return present;
  }

  function resolve(ref) {
    if (!Number.isInteger(ref.part) || typeof ref.id !== "string") return null;
    const info = evidence(ref.part);
    const node = info?.model.nodes.get(ref.id);
    if (!node || !(info.sources.has(ref.id) || info.model.incoming.has(ref.id))) return null;
    const material = info.sources.has(ref.id);
    const refs = unique(material && node.refs?.length ? node.refs : [info.step.quotation?.ref]);
    return {
      part: ref.part, id: ref.id, node, refs,
      step: info.step, value: info.values.get(ref.id) ?? 0,
      type: material ? node.kind || "材料" : ref.id === info.step.graph.root ? "本步小结" : "判断",
    };
  }
  return {steps, evidence, resolve};
}

function analyze(draft, book) {
  const routes = (draft?.reasons || []).slice(0, 2).map(reason => {
    const premises = Array.isArray(reason?.premises) ? reason.premises : [];
    const seen = new Set();
    const resolved = [];
    let missing = 0;
    for (const key of premises) {
      if (!key || seen.has(premiseKey(key))) continue;
      seen.add(premiseKey(key));
      const node = book.resolve(key);
      if (node) resolved.push(node);
      else missing++;
    }
    const method = text(reason?.method).trim();
    const complete = !!(resolved.length && method && !missing);
    const value = complete ? Math.min(...resolved.map(node => node.value)) : 0;
    return {resolved, method, complete, missing, value};
  });
  const available = routes.filter(route => route.complete);
  const thought = text(draft?.thought).trim();
  const condition = text(draft?.condition).trim();
  return {thought, condition, routes, available,
    complete: Boolean(thought && condition && available.length),
    ready: Boolean(thought && condition && routes.length && available.length === routes.length),
  };
}

function resultLabel(result) {
  if (!result.complete) return "";
  const full = result.available.filter(route => route.value === 2).length;
  if (full === 2) return "两条理由前提齐备";
  if (full === 1) return "一条理由前提齐备";
  return result.available.some(route => route.value === 1) ? "只剩有争议的理由" : "暂缺完整理由";
}

/** Return the current state of a complete reading inference, wherever it is displayed. */
export function argumentStatus(data, session) {
  if (!session?.derivation) return "";
  return resultLabel(analyze(session.derivation, lookup(data, session)));
}

function sourceBundle(result, book) {
  const all = result.routes.flatMap(route => route.resolved);
  const indices = unique(all.map(node => node.part + "")).map(Number);
  const relevant = indices.map(index => all.filter(node => node.part === index));
  const anchors = relevant.map(premises => premises.flatMap(node => node.refs)[0]);
  const refs = unique([...anchors, ...all.flatMap(node => node.refs)]);
  const settings = indices.map(index => {
    const {off, model, step} = book.evidence(index);
    const ids = [...off].filter(id => model.nodes.has(id));
    const state = ids.map(id => {
      const item = model.nodes.get(id);
      const action = item.from ? "暂停推法" : model.incoming.has(id) ? "质疑判断" : "暂撤材料";
      return action + "「" + item.label + "」";
    });
    return "第 " + (index + 1) + " 步《" + step.title + "》" + (state.length ? "：" + state.join("、") : "的前提和推法未暂停");
  });
  const question = [
    "请对照本书，复核我的判断「" + result.thought + "」。",
    ...result.routes.map((route, i) => [
      names[i] + "，须合用以下前提：",
      ...route.resolved.map(node =>
        "第 " + (node.part + 1) + " 步《" + node.step.title + "》的" + node.type +
        "「" + node.node.label + "」。" + (node.node.detail || "") + " " + premiseStatus[node.value] + "。"),
      "我的推法：" + route.method,
    ].join("\n")),
    result.routes.length === 2 ? "我将两条理由视为可替代，请特别核对它们是否各自足以支持判断，以及材料是否同源。" : "",
    "书中的当前设置：", ...settings,
    "会让我改判的发现：" + result.condition,
    "这些前提足够吗？哪些语句与我的解释相合，哪些仍需另查？",
  ].filter(Boolean).join("\n");
  return {refs, question, steps: indices.length};
}

/** Let a reader combine premises from multiple parts without changing the source graphs. */
export function renderMyArgument(host, data, session, {change, read, save, ask} = {}) {
  const root = element("section", "mp-mine");
  root.setAttribute("aria-label", "我的推论");
  host.append(root);
  const sections = data?.parts || [];
  if (!sections.length) {
    root.append(element("p", "", "读到一个有依据的判断后，可以在这里合看不同段落。"));
    return root;
  }

  const draft = session.derivation ??= {
    thought: "", condition: "", reasons: [makeReason()], activeReason: 0,
    pickPart: Number.isInteger(session.position) ? session.position : 0,
  };
  draft.reasons = Array.isArray(draft.reasons) ? draft.reasons.filter(Boolean).slice(0, 2) : [];
  if (!draft.reasons.length) draft.reasons = [makeReason()];
  draft.reasons.forEach(reason => {
    if (!Array.isArray(reason.premises)) reason.premises = [];
    else reason.premises = reason.premises.filter(Boolean);
  });
  if (!draft.reasons[draft.activeReason]) draft.activeReason = 0;
  if (!sections[draft.pickPart]?.graph?.root) draft.pickPart = sections.findIndex(p => p.graph?.root);
  const routes = element("div", "mp-mine-routes");
  const offers = element("div", "mp-mine-offers");
  const picker = element("aside", "mp-mine-picker");
  const pickerTitle = element("h2", "", "从书中选前提");
  pickerTitle.tabIndex = -1;
  const pickerContext = element("p", "mp-mine-note");
  const overall = element("div", "mp-mine-overall");
  const feedback = element("p", "mp-mine-feedback");
  feedback.setAttribute("role", "status");
  const readout = element("span", "mp-mine-sr");
  readout.setAttribute("role", "status");

  const thought = field("我的判断", "我想检验的是……", draft, "thought", 300, 2);
  const condition = field("什么发现会让我改判？", "让我改判的材料或反例是……", draft, "condition", 300, 2);

  const recordButton = button("保存这次推论", "mp-mine-primary", () => {
    const {result, bundle} = snapshot();
    if (!result.ready) return;
    const stored = save?.(result.thought, result.condition, bundle.refs, bundle.question);
    if (stored === true) feedback.textContent = "已保存这次推论。";
  });
  const askButton = button("起草复核问题 ↗", "mp-mine-link", () => {
    const {result, bundle} = snapshot();
    if (!result.ready || !eligible(bundle)) return;
    ask?.(bundle.refs.slice(0, 4), bundle.question);
  });
  const actionHelp = element("p", "mp-mine-note");
  const add = button("＋ 加一条替代理由", "mp-mine-link", () => {
    draft.reasons.push(makeReason());
    draft.activeReason = 1;
    saved();
    draw();
    root.querySelector('[data-mine-select="1"]')?.focus();
  });
  const chooseStep = element("select", "mp-mine-select");
  chooseStep.setAttribute("aria-label", "从哪一步选前提");
  sections.forEach((part, index) => {
    if (part.graph?.root) chooseStep.add(new Option(stepNumber(index) + "　" + part.title, String(index)));
  });
  chooseStep.value = String(draft.pickPart);
  chooseStep.onchange = () => {
    draft.pickPart = Number(chooseStep.value);
    saved();
    drawOffers();
  };
  picker.append(pickerTitle, pickerContext, element("label", "mp-mine-step-label", chooseStep), offers);

  root.append(
    element("header", "mp-mine-head",
      element("p", "mp-mine-kicker", data.title || ""),
      element("h1", "", "我的推论"),
      element("p", "mp-mine-note", "从书中选一句你愿意暂时接受的话。几项前提可以合在一起支持一个判断。"),
      overall
    ),
    element("div", "mp-mine-grid",
      element("div", "mp-mine-writing", thought, routes, add, condition,
        element("div", "mp-mine-actions", save ? recordButton : null, ask ? askButton : null),
        actionHelp, feedback),
      picker),
    readout
  );

  function saved() {
    feedback.textContent = "";
    change?.();
    refresh();
  }

  function field(label, placeholder, owner, key, limit, rows) {
    const input = element("textarea", "");
    input.value = text(owner[key]);
    input.placeholder = placeholder;
    input.maxLength = limit;
    input.rows = rows;
    input.oninput = () => {
      owner[key] = input.value;
      saved();
    };
    return element("label", "mp-mine-field", element("span", "", label), input);
  }

  function snapshot() {
    const book = lookup(data, session);
    const result = analyze(draft, book);
    return {book, result, bundle: result.ready ? sourceBundle(result, book) : null};
  }

  function eligible(bundle) {
    return bundle && bundle.refs.length && bundle.steps <= 4 && bundle.question.length <= 2400;
  }

  function refresh() {
    const {result, bundle} = snapshot();
    const short = resultLabel(result);
    if (short && readout.textContent !== short) readout.textContent = short;
    if (!short) readout.textContent = "";
    const level = Math.max(-1, ...result.available.map(route => route.value));
    overall.replaceChildren(element("div", "mp-mine-overall-title",
      status(short || "草稿", short ? level : -1),
      element("span", "", "按书中当前的依据重算")
    ), element("p", "mp-mine-note", "理由还在，只说明你选的前提仍可用。几条理由可能共用材料，仍要核对推法能否支撑判断。"));
    [...routes.querySelectorAll("[data-mine-route-status]")].forEach((item, index) => {
      const route = result.routes[index];
      if (!route) return;
      item.dataset.level = route.complete ? route.value : -1;
      item.textContent = route.complete ? routeStatus[route.value] : "待写完";
    });

    recordButton.disabled = !result.ready;
    askButton.disabled = !result.ready || !eligible(bundle);
    let help = "";
    if (!result.thought) help = "先写下你想检验的一句话。";
    else if (!result.available.length) help = "选至少一项前提，说明它怎样支持你的判断。";
    else if (!result.condition) help = "写出什么发现会让你修改判断。";
    else if (!result.ready) help = "还有一条理由没写完。可以补全，也可以移除这一条。";
    else if (ask && !eligible(bundle)) help = bundle.steps > 4
      ? "这份推论可以保存。一次起草复核最多附四步出处，可选其中一部分另作提问。"
      : bundle.question.length > 2400
        ? "这份推论可以保存。用于起草问题的全文超过 2400 字符，可缩短自己的文字再试。"
        : "缺少可打开的出处，暂时不能带入复核。";
    actionHelp.textContent = help;
  }

  function activate(index) {
    draft.activeReason = index;
    saved();
    drawOffers();
    picker.scrollIntoView({block: "nearest"});
    pickerTitle.focus({preventScroll: true});
  }

  function toggle(ref) {
    const items = draft.reasons[draft.activeReason].premises;
    const at = items.findIndex(item => premiseKey(item) === premiseKey(ref));
    if (at < 0) items.push(ref);
    else items.splice(at, 1);
    saved();
    draw(premiseKey(ref));
  }

  function present(node, index) {
    const open = read ? button(stepNumber(node.part) + "　" + node.step.title + " ↗", "mp-mine-source-link",
      () => read(node.part)) : element("span", "mp-mine-source-link", stepNumber(node.part) + "　" + node.step.title);
    const remove = button("×", "mp-mine-remove", () => {
      const items = draft.reasons[index].premises;
      draft.reasons[index].premises = items.filter(item => premiseKey(item) !== premiseKey(node));
      saved();
      draw();
      root.querySelector('[data-mine-select="' + index + '"]')?.focus();
    });
    remove.setAttribute("aria-label", "移除前提「" + node.node.label + "」");
    return element("li", "mp-mine-premise",
      element("div", "mp-mine-premise-head", open, remove),
      element("div", "mp-mine-premise-title",
        element("strong", "", node.node.label),
        status(premiseStatus[node.value], node.value)
      ),
      element("p", "", node.node.detail || ""),
      element("p", "mp-mine-kind", node.type)
    );
  }

  function drawOffers(focusKey) {
    const selected = new Set(draft.reasons[draft.activeReason].premises.map(premiseKey));
    const book = lookup(data, session);
    const info = book.evidence(draft.pickPart);
    pickerContext.textContent = "选给" + names[draft.activeReason] + "。再点已选项可移出。";
    if (!info) {
      offers.replaceChildren(element("p", "mp-mine-note", "这一版没有可选前提。"));
      return;
    }
    function group(title, nodes) {
      const block = element("section", "mp-mine-options", element("h3", "", title));
      for (const node of nodes) {
        const ref = {part: draft.pickPart, id: node.id};
        const option = book.resolve(ref);
        const active = selected.has(premiseKey(ref));
        const control = button(element("span", "mp-mine-choice-head",
          element("strong", "", node.label),
          status(premiseStatus[option.value], option.value)), "mp-mine-choice", () => toggle(ref));
        control.dataset.minePremise = premiseKey(ref);
        control.setAttribute("aria-pressed", String(active));
        control.append(element("small", "", node.detail || ""), element("span", "mp-mine-choice-mark", active ? "已选" : "＋"));
        block.append(control);
      }
      return block;
    }
    const graph = info.step.graph;
    const claims = [...graph.claims].sort((a, b) => Number(b.id === graph.root) - Number(a.id === graph.root));
    offers.replaceChildren(group("本步的判断", claims), group("本步的材料和所据解释", graph.sources));
    if (focusKey) [...offers.querySelectorAll("[data-mine-premise]")]
      .find(choice => choice.dataset.minePremise === focusKey)?.focus({preventScroll: true});
  }

  function draw(focusKey) {
    const {result} = snapshot();
    routes.replaceChildren(...result.routes.map((route, index) => {
      const marker = status("", -1);
      marker.dataset.mineRouteStatus = index;
      const pick = button(route.resolved.length ? "再选前提" : "从书中选前提", "mp-mine-link",
        () => activate(index));
      pick.dataset.mineSelect = index;
      const close = index === 1 ? button("移除第二条", "mp-mine-link", () => {
        draft.reasons.pop();
        draft.activeReason = 0;
        saved();
        draw();
        add.focus();
      }) : null;
      return element("section", "mp-mine-route",
        element("header", "", element("h2", "", names[index]), marker, close),
        element("p", "mp-mine-note", index ? "试写一条在第一条失去前提时依然成立的理由。"
          : "同一条理由里的各项前提须合用。"),
        route.resolved.length ? element("ul", "mp-mine-premises", ...route.resolved.map(node => present(node, index))) : null,
        route.missing ? element("p", "mp-mine-note", "有前提在本版无对应项，请重选。") : null,
        pick,
        field("这些前提怎样支持我的判断？", "从上面的前提可以推到……", draft.reasons[index], "method", 300, 2)
      );
    }));
    add.hidden = draft.reasons.length === 2;
    drawOffers(focusKey);
    refresh();
  }

  draw();
  return root;
}
