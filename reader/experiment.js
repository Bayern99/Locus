const SVG = "http://www.w3.org/2000/svg";
let experimentCount = 0;

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
}

function button(text, className, action) {
  const control = node("button", className, text);
  control.type = "button";
  control.addEventListener("click", action);
  return control;
}

function selection(indices, count) {
  return [...new Set((Array.isArray(indices) ? indices : []).filter(i => Number.isInteger(i) && i >= 0 && i < count))]
    .sort((a, b) => a - b);
}

function minimumTests(tests, possibilities, target) {
  const candidates = tests.map((test, index) => ({ index, out: test.excludes.map(row => row.id) }))
    .filter(({ out }) => !out.includes(target));
  const rivals = possibilities.filter(({ id }) => id !== target);
  let best = [];
  for (let mask = 1; mask < 2 ** candidates.length; mask += 1) {
    const combination = candidates.filter((_, i) => (mask & (1 << i)) !== 0);
    if (best.length && combination.length > best[0].length) continue;
    const excluded = new Set(combination.flatMap(({ out }) => out));
    if (!rivals.every(({ id }) => excluded.has(id))) continue;
    if (best.length && combination.length < best[0].length) best = [];
    best.push(combination.map(({ index }) => index));
  }
  return best;
}

function lineBetween(source, target, origin, stronger) {
  const sourceBounds = source.getBoundingClientRect();
  const targetBounds = target.getBoundingClientRect();
  const startX = sourceBounds.left + sourceBounds.width / 2 - origin.left;
  const startY = sourceBounds.top + sourceBounds.height / 2 - origin.top;
  const endX = targetBounds.left + targetBounds.width / 2 - origin.left;
  const endY = targetBounds.top + targetBounds.height / 2 - origin.top;
  const midpoint = (startX + endX) / 2;
  const path = document.createElementNS(SVG, "path");
  path.setAttribute("d", `M ${startX} ${startY} C ${midpoint} ${startY}, ${midpoint} ${endY}, ${endX} ${endY}`);
  if (stronger) path.classList.add("mp-experiment-wire-active");
  return path;
}

export function renderExperiment(host, experiment, options = {}) {
  const { state = {}, change, inspect } = options;
  const { title, setup, refs, possibilities, tests, insight } = experiment;
  const root = node("section", "mp-experiment");
  const frame = node("div", "mp-experiment-sheet");
  const prelude = node("header", "mp-experiment-intro");
  prelude.append(node("p", "mp-experiment-label", "假想演练"), node("h3", "mp-experiment-title", title), node("p", "mp-experiment-setup", setup));
  if (refs?.length && inspect) {
    const sources = node("div", "mp-experiment-sources");
    for (const [index, ref] of refs.entries()) {
      const label = refs.length === 1 ? "回看作品依据 ↗" : `作品依据 ${index + 1} ↗`;
      sources.append(button(label, "mp-experiment-link", () => inspect(ref)));
    }
    prelude.append(sources);
  }

  state.selected = selection(state.selected, tests.length);
  state.previous = Array.isArray(state.previous) ? selection(state.previous, tests.length) : null;
  if (!possibilities.some(({ id }) => id === state.focus)) state.focus = null;

  const status = node("p", "mp-experiment-status");
  status.setAttribute("aria-live", "polite");
  const grid = node("div", "mp-experiment-grid");
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("mp-experiment-wires");
  const testsCol = node("div", "mp-experiment-column");
  const possibilitiesCol = node("div", "mp-experiment-column");
  testsCol.append(node("h4", "mp-experiment-column-head", "加入假想发现"));
  possibilitiesCol.append(node("h4", "mp-experiment-column-head", "对照解释"));
  possibilitiesCol.append(node("p", "mp-experiment-column-hint", "点选一种解释，查找能区分它的发现。"));
  const caseRows = new Map();
  const testRows = [];

  const undo = button("恢复上一组", "mp-experiment-link", () => setTests(state.previous));
  const reset = button("清除发现", "mp-experiment-link", () => setTests([]));
  const toolbar = node("div", "mp-experiment-toolbar");
  toolbar.append(status, undo, reset);
  const key = node("div", "mp-experiment-key", "连线表示该发现排除了这项解释。");
  key.hidden = true;

  const combinations = node("div", "mp-experiment-combinations");
  combinations.id = `mp-experiment-combinations-${++experimentCount}`;
  const closeCombinations = button("收起", "mp-experiment-link", () => {
    const old = caseRows.get(state.focus)?.control;
    state.focus = null;
    render();
    old?.focus({ preventScroll: true });
    change?.(state);
  });
  const combinationBody = node("div", "mp-experiment-combination-body");
  combinations.append(closeCombinations, combinationBody);
  const guidance = node("footer", "mp-experiment-insight");
  if (insight) guidance.append(node("p", "", insight));
  guidance.append(node("p", "mp-experiment-limit", "相容表示当前发现没有排除这种解释。加入的发现均为假想条件。"));

  for (const [index, test] of tests.entries()) {
    const control = button("", "mp-experiment-test", () => {
      const selected = new Set(state.selected);
      if (selected.has(index)) selected.delete(index);
      else selected.add(index);
      setTests([...selected]);
    });
    const tick = node("span", "mp-experiment-tick");
    tick.setAttribute("aria-hidden", "true");
    tick.textContent = "✓";
    const port = node("span", "mp-experiment-test-port");
    port.setAttribute("aria-hidden", "true");
    control.append(tick, node("span", "mp-experiment-test-label", test.label), port);
    testsCol.append(control);
    testRows.push({ control, port });
  }

  for (const possibility of possibilities) {
    const row = node("div", "mp-experiment-case");
    const control = button("", "mp-experiment-case-toggle", () => {
      state.focus = state.focus === possibility.id ? null : possibility.id;
      render();
      change?.(state);
    });
    control.setAttribute("aria-controls", combinations.id);
    const port = node("span", "mp-experiment-case-port");
    port.setAttribute("aria-hidden", "true");
    const caption = node("span", "mp-experiment-case-label", possibility.label);
    const mark = node("span", "mp-experiment-case-status");
    const facts = node("p", "mp-experiment-premise", possibility.premise);
    const reasons = node("ul", "mp-experiment-reasons");
    control.append(port, caption, mark);
    row.append(control, facts, reasons);
    possibilitiesCol.append(row);
    caseRows.set(possibility.id, { row, control, port, mark, reasons });
  }

  grid.append(svg, testsCol, possibilitiesCol);
  frame.append(prelude, toolbar, grid, key, guidance);
  root.append(frame);
  host.append(root);

  function setTests(next) {
    state.previous = state.selected;
    state.selected = selection(next, tests.length);
    render();
    change?.(state);
  }

  function renderCombinations() {
    const possibility = possibilities.find(({ id }) => id === state.focus);
    if (!possibility) {
      combinations.hidden = true;
      if (!combinations.parentNode) frame.append(combinations);
      return;
    }
    combinations.hidden = false;
    caseRows.get(possibility.id).row.append(combinations);
    const shortest = minimumTests(tests, possibilities, possibility.id);
    combinationBody.replaceChildren(node("h4", "", `怎样只留下「${possibility.label}」`));
    if (!shortest.length) {
      combinationBody.append(node("p", "", "现有假想发现的任何组合都无法在保留这种解释的同时排除其他所有解释。继续想想，有什么新观察能够区分它们。"));
      return;
    }
    combinationBody.append(node("p", "", `在此处列出的解释中，至少需要 ${shortest[0].length} 项发现。下列每组都能分别排除其余解释。`));
    const list = node("ol", "mp-experiment-minimum");
    for (const indices of shortest) {
      const row = node("li");
      const labels = node("ul", "mp-experiment-minimum-tests");
      for (const index of indices) labels.append(node("li", "", tests[index].label));
      const active = indices.join(",") === state.selected.join(",");
      const apply = button(active ? "已加入这组发现" : "试这组发现", "mp-experiment-link", () => {
        setTests(indices);
        caseRows.get(possibility.id).control.focus({ preventScroll: true });
      });
      apply.disabled = active;
      row.append(labels, apply);
      list.append(row);
    }
    combinationBody.append(list);
  }

  function draw() {
    if (!root.isConnected) return;
    const origin = grid.getBoundingClientRect();
    const paths = [];
    if (getComputedStyle(svg).display !== "none") {
      for (const index of state.selected) {
        for (const { id } of tests[index].excludes) {
          const target = caseRows.get(id)?.port;
          if (target) paths.push(lineBetween(testRows[index].port, target, origin, state.focus === id));
        }
      }
    }
    svg.replaceChildren(...paths);
  }

  function render() {
    const excluded = new Map(possibilities.map(({ id }) => [id, []]));
    for (const [index, test] of tests.entries()) {
      const selected = state.selected.includes(index);
      testRows[index].control.setAttribute("aria-pressed", String(selected));
      if (!selected) continue;
      for (const { id, why } of test.excludes) excluded.get(id)?.push({ label: test.label, why });
    }
    let survivors = 0;
    for (const [id, row] of caseRows) {
      const reasons = excluded.get(id);
      const out = reasons.length > 0;
      if (!out) survivors += 1;
      row.row.dataset.out = String(out);
      row.control.setAttribute("aria-expanded", String(id === state.focus));
      row.mark.textContent = out ? "被排除" : "仍相容";
      row.reasons.hidden = !out;
      row.reasons.replaceChildren(...reasons.map(({ label, why }) => {
        const reason = node("li");
        reason.append(node("strong", "", label), node("p", "", why));
        return reason;
      }));
    }
    status.textContent = survivors === 0
      ? "当前没有相容的解释。列出的情境可能有遗漏，所选发现也可能无法同时成立。"
      : state.selected.length
        ? `${survivors} 种解释与当前选择相容。`
        : "还未加入假想发现。";
    status.dataset.empty = String(survivors === 0);
    key.hidden = survivors === possibilities.length;
    undo.disabled = !state.previous || state.previous.join(",") === state.selected.join(",");
    reset.disabled = state.selected.length === 0;
    renderCombinations();
    draw();
  }

  render();
  if (typeof ResizeObserver === "function") {
    const observer = new ResizeObserver(() => {
      if (root.isConnected) draw();
      else observer.disconnect();
    });
    observer.observe(grid);
    for (const { control } of testRows) observer.observe(control);
    for (const { control } of caseRows.values()) observer.observe(control);
  }
  return root;
}
