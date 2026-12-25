// Two-speed mid-read interjection: local grounded probe vs whole-edition re-composition.
import { applyEpistemicLayer } from "./epistemic.js";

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

function readStorage(key, def) {
  try {
    return JSON.parse(localStorage.getItem("edition:" + key)) ?? def;
  } catch {
    return def;
  }
}

function writeStorage(key, val) {
  try {
    localStorage.setItem("edition:" + key, JSON.stringify(val));
  } catch {
    // ignore storage quota errors gracefully
  }
}

export function probeStorageKey(scope, ident, edition = "") {
  return `probes:${scope || "work"}:${ident || "unknown"}:${edition || "current"}`;
}

export function loadProbes(scope, ident, edition = "") {
  return readStorage(probeStorageKey(scope, ident, edition), []);
}

export function saveProbe(scope, ident, edition, record) {
  const key = probeStorageKey(scope, ident, edition);
  const list = readStorage(key, []);
  const next = [record, ...list.filter((x) => x.id !== record.id)].slice(0, 40);
  writeStorage(key, next);
  return next;
}

export function removeProbe(scope, ident, edition, probeId) {
  const key = probeStorageKey(scope, ident, edition);
  const next = readStorage(key, []).filter((x) => x.id !== probeId);
  writeStorage(key, next);
  return next;
}

export function renderProbeCard(probe, { resolver, onInspectRef, onEscalateWhole, onRemove } = {}) {
  const card = el("aside", "ij-probe-card");
  applyEpistemicLayer(card, "reader", "就地追查 · 读者问题");

  const refs = [...new Set(probe.refs || [])];
  const refStrip = refs.length && onInspectRef
    ? el(
        "div",
        "ed-refs",
        ...refs.map((r) => {
          const label = resolver?.resolveRef?.(r)?.ref?.locator || r;
          return btn(label + " ↗", () => onInspectRef(r, probe.excerpt || probe.answer || ""), "ed-cite");
        }),
      )
    : null;

  const foot = el(
    "div",
    "ij-probe-foot",
    el("span", "ed-caption", probe.at ? `追查于 ${new Date(probe.at).toLocaleString()}` : "就地追查结果"),
    el(
      "div",
      "ed-actions",
      onEscalateWhole ? btn("带着此问重编全篇 →", () => onEscalateWhole(probe), "ed-link") : null,
      onRemove ? btn("收起此卡片", () => onRemove(probe.id), "ed-link") : null,
    ),
  );

  card.append(
    el("div", "ij-probe-head", el("span", "ij-probe-q", `问：${probe.question}`), el("small", "", "基于档案就地查证")),
    probe.excerpt ? el("blockquote", "ij-excerpt", probe.excerpt) : null,
    el("p", "ij-probe-a", probe.answer || ""),
    probe.boundary ? el("p", "ij-probe-boundary", `证据限度：${probe.boundary}`) : null,
    refStrip,
    foot,
  );
  return card;
}

export function renderPartProbes(slot, probes, partIndex, handlers = {}) {
  if (!slot) return;
  const matching = (probes || []).filter((p) => Number(p.part) === Number(partIndex));
  slot.hidden = matching.length === 0;
  slot.replaceChildren(
    ...matching.map((p) =>
      renderProbeCard(p, {
        ...handlers,
        onRemove: handlers.onRemove ? (id) => handlers.onRemove(id, slot, partIndex) : null,
      }),
    ),
  );
}

export function openInterjectModal({
  scope = "work",
  ident = "",
  edition = "",
  fingerprint = "",
  part = 1,
  ref = "",
  figure = "",
  excerpt = "",
  seed = "",
  resolver = null,
  apiCall,
  onProbeAttached,
  onWholeStarted,
} = {}) {
  const dialog = el("dialog", "ij-dialog");
  dialog.setAttribute("aria-label", "从此处插问");
  const close = () => dialog.close();
  dialog.addEventListener("close", () => dialog.remove());

  const textarea = el("textarea", "ij-textarea");
  textarea.placeholder = "写下你在这里停下来想核查或反问的问题……";
  textarea.value = seed || "";
  textarea.maxLength = 2000;

  const chips = [
    "这一判断的原件文字究竟怎么写？",
    "如果把这里理解为相反方向，哪些依据会失效？",
    "精读笔记是否把作者的推测写成了定论？",
  ];
  const promptRow = el(
    "div",
    "ij-prompts",
    ...chips.map((c) =>
      btn(c, () => {
        textarea.value = c;
        textarea.focus();
      }, "ij-chip"),
    ),
  );

  const errorBox = el("p", "ed-error");
  errorBox.setAttribute("role", "status");

  const refLabel = ref ? resolver?.resolveRef?.(ref)?.ref?.locator || ref : "";

  const probeBtn = btn("就地追查这一处", async () => {
    const question = textarea.value.trim();
    if (!question) {
      errorBox.textContent = "请先写下要追查的问题。";
      textarea.focus();
      return;
    }
    probeBtn.disabled = true;
    wholeBtn.disabled = true;
    probeBtn.textContent = "正在查证这一处…";
    errorBox.textContent = "";
    try {
      const payload = {
        scope,
        ident,
        edition,
        part: Number(part) || 1,
        ref: ref || "",
        excerpt: excerpt || "",
        question,
      };
      const res = await apiCall("probe", payload);
      const data = res.probe || res;
      const record = {
        id: "pr-" + Date.now() + "-" + Math.random().toString(36).slice(2, 6),
        part: Number(part) || 1,
        ref: ref || "",
        figure: figure || "",
        excerpt: excerpt || "",
        question,
        answer: data.answer || data.text || data.reply || JSON.stringify(data),
        refs: Array.isArray(data.refs) ? data.refs : ref ? [ref] : [],
        boundary: data.boundary || data.epistemicNote || "",
        at: new Date().toISOString(),
      };
      saveProbe(scope, ident, edition, record);
      onProbeAttached?.(record);
      close();
    } catch (e) {
      errorBox.textContent = e.message || "就地追查失败";
      probeBtn.disabled = false;
      wholeBtn.disabled = false;
      probeBtn.textContent = "就地追查这一处";
    }
  }, "ij-btn-primary");

  const wholeBtn = btn("带着这个问题重编全篇", async () => {
    const question = textarea.value.trim();
    if (!question) {
      errorBox.textContent = "请先写下要重编全篇的问题。";
      textarea.focus();
      return;
    }
    probeBtn.disabled = true;
    wholeBtn.disabled = true;
    wholeBtn.textContent = "正在提交重编…";
    errorBox.textContent = "";
    try {
      const endpoint = scope === "concept" ? "concept/compose" : "compose";
      const payload =
        scope === "concept"
          ? {
              slug: ident,
              concept: ident,
              edition,
              whole: true,
              question,
              ref: ref || "",
              scene: Math.max(0, (Number(part) || 1) - 1),
            }
          : {
              id: ident,
              fingerprint,
              edition,
              whole: true,
              question,
              ref: ref || "",
              figure: figure || "",
              scene: Math.max(0, (Number(part) || 1) - 1),
            };
      const job = await apiCall(endpoint, payload);
      onWholeStarted?.(job, payload);
      close();
    } catch (e) {
      errorBox.textContent = e.message || "重编提交失败";
      probeBtn.disabled = false;
      wholeBtn.disabled = false;
      wholeBtn.textContent = "带着这个问题重编全篇";
    }
  }, "ij-btn-secondary");

  const body = el(
    "div",
    "ij-dialog-body",
    refLabel ? el("div", "ed-caption", `定位：第 ${part} 节 · ${refLabel}`) : el("div", "ed-caption", `定位：第 ${part} 节`),
    excerpt ? el("blockquote", "ij-excerpt", excerpt.slice(0, 320)) : null,
    promptRow,
    textarea,
    errorBox,
    el(
      "div",
      "ij-speeds",
      el(
        "div",
        "ij-speed-card",
        el("div", "", el("h3", "", "快：就地追查这一处"), el("p", "", "立刻调取本处原文与笔记核实，把追查卡片直接贴在段落旁，不打断当前阅读。")),
        probeBtn,
      ),
      el(
        "div",
        "ij-speed-card",
        el("div", "", el("h3", "", "深：带着这个问题重编全篇"), el("p", "", "保留当前旧版，让编辑从这一问题重新组织整部作品或概念的阅读与图台，并附变化对照。")),
        wholeBtn,
      ),
    ),
  );

  dialog.append(
    el("header", "ij-dialog-head", el("h2", "", "从这里插问"), btn("关闭", close, "ep-drawer-close")),
    body,
  );
  document.body.append(dialog);
  dialog.showModal();
  textarea.focus();
  return dialog;
}

export function attachSelectionPopover(container, onPick) {
  let pop = null;
  function clearPop() {
    pop?.remove();
    pop = null;
  }

  function handleMouseUp() {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) {
      clearPop();
      return;
    }
    const text = sel.toString().trim();
    if (text.length < 4 || text.length > 500) {
      clearPop();
      return;
    }
    const anchorEl = sel.anchorNode?.nodeType === 3 ? sel.anchorNode.parentElement : sel.anchorNode;
    if (!anchorEl || !container.contains(anchorEl)) {
      clearPop();
      return;
    }
    const hostPart = anchorEl.closest("[data-part-index]");
    const hostRef = anchorEl.closest("[data-primary-ref]");
    const range = sel.getRangeAt(0);
    const rect = range.getBoundingClientRect();
    if (!rect.width && !rect.height) return;

    clearPop();
    pop = btn("从选句插问", () => {
      const part = hostPart ? Number(hostPart.dataset.partIndex) + 1 : 1;
      const ref = hostRef?.dataset.primaryRef || hostPart?.dataset.primaryRef || "";
      clearPop();
      onPick({ part, ref, excerpt: text });
    }, "ij-selection-pop");
    pop.style.left = `${Math.max(70, Math.min(window.innerWidth - 70, rect.left + rect.width / 2))}px`;
    pop.style.top = `${Math.max(48, rect.top - 8)}px`;
    document.body.append(pop);
  }

  container.addEventListener("mouseup", handleMouseUp);
  const onDocDown = (ev) => {
    if (pop && !pop.contains(ev.target)) clearPop();
  };
  document.addEventListener("mousedown", onDocDown);
  return () => {
    clearPop();
    container.removeEventListener("mouseup", handleMouseUp);
    document.removeEventListener("mousedown", onDocDown);
  };
}
