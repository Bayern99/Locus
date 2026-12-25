// Sandboxed custom HTML/CSS/JS exhibit host using <iframe sandbox="allow-scripts"> + locus-bridge postMessage.

const CSP =
  "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data: blob:;";

let sandboxSeq = 0;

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

function sanitizeFragment(str, kind) {
  const s = String(str || "");
  if (kind === "css") return s.replace(/<\/style/gi, "<\\/style");
  if (kind === "js") return s.replace(/<\/script/gi, "<\\/script");
  return s
    .replace(/<script\b[^>]*\bsrc\b[^>]*>[\s\S]*?<\/script>/gi, "")
    .replace(/<iframe\b[^>]*>[\s\S]*?<\/iframe>/gi, "")
    .replace(/<object\b[^>]*>[\s\S]*?<\/object>/gi, "")
    .replace(/<embed\b[^>]*\/?>/gi, "")
    .replace(/<link\b[^>]*\bhref\b[^>]*>/gi, "");
}

function safeJsonForScript(value) {
  return JSON.stringify(value)
    .replace(/<\//g, "<\\/")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

async function cropFigureToDataUri(fig) {
  if (!fig?.url) return "";
  if (fig.url.startsWith("data:")) return fig.url;
  try {
    const res = await fetch(fig.url, { cache: "force-cache" });
    if (!res.ok) return "";
    const blob = await res.blob();
    const imgUrl = URL.createObjectURL(blob);
    try {
      const img = await new Promise((resolve, reject) => {
        const im = new Image();
        im.onload = () => resolve(im);
        im.onerror = reject;
        im.src = imgUrl;
      });
      const box =
        Array.isArray(fig.box) &&
        fig.box.length === 4 &&
        fig.box.every(Number.isFinite) &&
        fig.box[2] > 0 &&
        fig.box[3] > 0
          ? fig.box
          : [0, 0, 1, 1];
      const sx = Math.max(0, Math.round(img.naturalWidth * box[0]));
      const sy = Math.max(0, Math.round(img.naturalHeight * box[1]));
      const sw = Math.max(1, Math.min(img.naturalWidth - sx, Math.round(img.naturalWidth * box[2])));
      const sh = Math.max(1, Math.min(img.naturalHeight - sy, Math.round(img.naturalHeight * box[3])));
      const scale = Math.min(1, 920 / Math.max(sw, sh));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(sw * scale));
      canvas.height = Math.max(1, Math.round(sh * scale));
      const ctx = canvas.getContext("2d");
      ctx.drawImage(img, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL("image/jpeg", 0.86);
    } finally {
      URL.revokeObjectURL(imgUrl);
    }
  } catch {
    return "";
  }
}

function buildThemeVars(palette = {}) {
  const paper = palette.paper || "#faf8f2";
  const paperAlt = palette.paperAlt || "#f2eee3";
  const surface = palette.surface || paper;
  const ink = palette.ink || "#172e31";
  const inkMuted = palette.inkMuted || "#526663";
  const accent = palette.accent || "#17655c";
  const counter = palette.counter || "#99402b";
  const voidTone = palette.voidTone || "#e6e1d4";
  const border = palette.border || "color-mix(in srgb, var(--locus-ink-muted) 28%, transparent)";
  const borderSubtle = palette.borderSubtle || "color-mix(in srgb, var(--locus-ink-muted) 16%, transparent)";
  return [
    `--locus-paper:${paper}`,
    `--locus-paper-alt:${paperAlt}`,
    `--locus-surface:${surface}`,
    `--locus-ink:${ink}`,
    `--locus-ink-muted:${inkMuted}`,
    `--locus-accent:${accent}`,
    `--locus-counter:${counter}`,
    `--locus-void:${voidTone}`,
    `--locus-border:${border}`,
    `--locus-border-subtle:${borderSubtle}`,
    `--locus-ep-source:#1f5c4d`,
    `--locus-ep-note:#53665b`,
    `--locus-ep-author:#17655c`,
    `--locus-ep-editor:#9a6d28`,
    `--locus-ep-reader:#564c82`,
    `--locus-ep-hypothesis:#99402b`,
  ].join(";");
}

function buildSrcdoc(sandbox, token, initPayload) {
  const html = sanitizeFragment(sandbox.html, "html");
  const css = sanitizeFragment(sandbox.css, "css");
  const js = sanitizeFragment(sandbox.js, "js");
  const palette = initPayload.palette || {};
  const themeVars = `:root{${buildThemeVars(palette)};}`;

  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="${CSP}">
<style>
${themeVars}
html{margin:0;padding:0;background:transparent;font-size:16px;-webkit-text-size-adjust:100%;}
body{margin:0;padding:0;min-width:0;min-height:0;background:transparent;color:var(--locus-ink);font-family:system-ui,"PingFang SC","Noto Serif CJK SC",serif;font-size:max(12px, 0.94rem);line-height:1.6;overflow-x:hidden;}
*,*::before,*::after{box-sizing:border-box;min-width:0;}
img,svg,canvas{max-width:100%;height:auto;}
svg text{font-size:max(12px, 0.78rem);}
button,input,select{font:inherit;color:inherit;}
.locus-tabs{display:flex;flex-wrap:nowrap;gap:0.4rem;overflow-x:auto;white-space:nowrap;scrollbar-width:thin;padding-bottom:0.25rem;}
${css}
</style>
</head>
<body>
${html}
<script>
(function(){
  const BRIDGE_TOKEN = ${JSON.stringify(token)};
  let initData = ${safeJsonForScript(initPayload)};
  window.__LOCUS_INIT__ = initData;
  const initListeners = [];
  const stateListeners = [];
  const themeListeners = [];
  function emit(type, payload) {
    parent.postMessage(Object.assign({ channel: "locus-bridge", source: "locus-bridge", token: BRIDGE_TOKEN, type }, payload || {}), "*");
  }
  function applyPalette(palette) {
    if (!palette || typeof palette !== "object") return;
    const map = {
      paper: "--locus-paper",
      paperAlt: "--locus-paper-alt",
      surface: "--locus-surface",
      ink: "--locus-ink",
      inkMuted: "--locus-ink-muted",
      accent: "--locus-accent",
      counter: "--locus-counter",
      voidTone: "--locus-void",
      border: "--locus-border",
      borderSubtle: "--locus-border-subtle",
    };
    const root = document.documentElement.style;
    for (const [k, cssVar] of Object.entries(map)) {
      if (typeof palette[k] === "string" && palette[k]) root.setProperty(cssVar, palette[k]);
    }
    window.dispatchEvent(new CustomEvent("themechange", { detail: { palette } }));
    for (const fn of themeListeners) {
      try { fn(palette); } catch (e) {}
    }
  }
  const bridge = {
    onInit(fn) { if (typeof fn === "function") { if (initData) fn(initData); else initListeners.push(fn); } },
    onState(fn) { if (typeof fn === "function") stateListeners.push(fn); },
    onThemeChange(fn) { if (typeof fn === "function") themeListeners.push(fn); },
    inspectRef(ref, excerpt) { emit("locus:inspectRef", { ref, excerpt: excerpt || "" }); },
    openFigure(figure) { emit("locus:openFigure", { figure }); },
    askFromHere(refOrDetail, maybeExcerpt) {
      const detail = typeof refOrDetail === "string"
        ? { ref: refOrDetail, excerpt: maybeExcerpt || "" }
        : (refOrDetail || {});
      emit("locus:askFromHere", detail);
    },
    stateChange(stateIdOrIndex, index, caption) {
      if (typeof stateIdOrIndex === "number") {
        const st = (initData.states || [])[stateIdOrIndex] || {};
        emit("locus:stateChange", { stateId: st.id || "", index: stateIdOrIndex, stateIndex: stateIdOrIndex, caption: st.caption || "" });
      } else {
        emit("locus:stateChange", { stateId: stateIdOrIndex, index, stateIndex: index, caption: caption || "" });
      }
    },
    resize(height) { emit("locus:resize", { height: Number(height) || document.documentElement.scrollHeight }); },
  };
  window.locusBridge = bridge;
  window.LocusBridge = bridge;

  document.addEventListener("click", function(ev) {
    const refEl = ev.target && ev.target.closest ? ev.target.closest("[data-ref]") : null;
    if (refEl && refEl.getAttribute("data-ref")) {
      bridge.inspectRef(refEl.getAttribute("data-ref"), refEl.textContent || "");
      return;
    }
    const figEl = ev.target && ev.target.closest ? ev.target.closest("[data-figure]") : null;
    if (figEl && figEl.getAttribute("data-figure")) {
      bridge.openFigure(figEl.getAttribute("data-figure"));
    }
  });

  window.addEventListener("message", function(ev) {
    const msg = ev.data;
    if (!msg || (msg.channel !== "locus-bridge" && msg.source !== "locus-bridge")) return;
    if (msg.token && msg.token !== BRIDGE_TOKEN) return;
    if (msg.type === "locus:init") {
      initData = msg;
      window.__LOCUS_INIT__ = msg;
      if (msg.palette) applyPalette(msg.palette);
      while (initListeners.length) {
        try { initListeners.shift()(msg); } catch (e) {}
      }
      reportHeight();
    } else if (msg.type === "locus:themeChange") {
      applyPalette(msg.palette || {});
      reportHeight();
    } else if (msg.type === "locus:stateChange" || msg.type === "locus:setState") {
      for (const fn of stateListeners) {
        try { fn(msg.stateId || (msg.state && msg.state.id), msg.stateIndex ?? msg.index, msg); } catch (e) {}
      }
      reportHeight();
    }
  });

  function reportHeight() {
    const bodyH = document.body ? document.body.scrollHeight : 0;
    const docH = document.documentElement ? document.documentElement.scrollHeight : 0;
    const raw = Math.max(bodyH, docH);
    const h = Math.max(180, Math.ceil(raw));
    emit("locus:resize", { height: h });
  }
  if (typeof ResizeObserver === "function") {
    new ResizeObserver(reportHeight).observe(document.body || document.documentElement);
  }
  window.addEventListener("load", function() {
    emit("locus:init", { ready: true });
    reportHeight();
  });
})();
</script>
<script>
try {
${js}
} catch (err) {
  console.error("Locus sandbox error:", err);
}
</script>
</body>
</html>`;
}

export function mountSandboxExhibit(
  host,
  item,
  {
    palette = {},
    typography = "editorial-serif",
    resolver = null,
    onInspectRef = null,
    onOpenFigure = null,
    onAskFromHere = null,
    onStateChange = null,
    state = {},
  } = {},
) {
  const sandbox = item?.sandbox;
  if (!sandbox) return null;
  const bridgeToken = `locus-sbx-${++sandboxSeq}-${Math.random().toString(36).slice(2, 8)}`;
  const states = Array.isArray(sandbox.states) && sandbox.states.length ? sandbox.states : item?.data?.states || [];
  let activeIndex = Number.isInteger(state.index) && states[state.index] ? state.index : 0;

  const wrapper = el("div", "ex-sandbox-shell");
  const controls = states.length ? el("div", "ex-state-tabs") : null;
  const captionBox = el("p", "ex-state-caption");
  captionBox.setAttribute("aria-live", "polite");

  const iframe = el("iframe", "ex-sandbox-frame");
  iframe.setAttribute("sandbox", "allow-scripts");
  iframe.title = item.title || "互动展演";
  iframe.style.height = "340px";

  const stateButtons = states.map((st, idx) => {
    const b = btn(st.label || `状态 ${idx + 1}`, () => selectState(idx, true), "ex-state-tab");
    b.setAttribute("aria-pressed", String(idx === activeIndex));
    controls.append(b);
    return b;
  });

  function updateHostChrome(idx, customCaption = "") {
    activeIndex = idx;
    state.index = idx;
    stateButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === idx)));
    const st = states[idx];
    captionBox.textContent = customCaption || st?.caption || "";
  }

  let preparedPayload = null;
  async function ensureInitPayload() {
    if (preparedPayload) return preparedPayload;
    const refs = {};
    for (const rid of sandbox.bindings?.refs || []) {
      const r = resolver?.resolveRef?.(rid);
      if (r?.ref) refs[rid] = { id: rid, locator: r.ref.locator, kind: r.ref.kind, excerpt: (r.ref.text || "").slice(0, 260) };
    }
    const figures = {};
    await Promise.all(
      (sandbox.bindings?.figures || []).map(async (fid) => {
        const res = resolver?.resolveFigure?.(fid);
        if (res?.figure) {
          const dataUri = await cropFigureToDataUri(res.figure);
          figures[fid] = {
            id: fid,
            locator: res.figure.locator || "",
            text: res.figure.text || "",
            caption: res.figure.text || res.figure.locator || fid,
            src: dataUri,
            dataUri,
          };
        }
      }),
    );
    preparedPayload = {
      channel: "locus-bridge",
      source: "locus-bridge",
      token: bridgeToken,
      type: "locus:init",
      palette,
      typography,
      states,
      stateIndex: activeIndex,
      state: states[activeIndex] || null,
      initialState: states[activeIndex]?.id || "",
      initialIndex: activeIndex,
      bindings: sandbox.bindings || { refs: [], figures: [] },
      refs,
      figures,
    };
    return preparedPayload;
  }

  function selectState(idx, notifyFrame = true) {
    if (!states[idx]) return;
    updateHostChrome(idx);
    if (notifyFrame && iframe.contentWindow) {
      iframe.contentWindow.postMessage(
        {
          channel: "locus-bridge",
          source: "locus-bridge",
          token: bridgeToken,
          type: "locus:stateChange",
          stateId: states[idx].id,
          stateIndex: idx,
          index: idx,
          state: states[idx],
          states,
          palette,
        },
        "*",
      );
    }
    onStateChange?.(states[idx], idx);
  }

  async function onMessage(ev) {
    if (!wrapper.isConnected) {
      window.removeEventListener("message", onMessage);
      return;
    }
    if (ev.source !== iframe.contentWindow) return;
    const msg = ev.data;
    if (!msg || (msg.channel !== "locus-bridge" && msg.source !== "locus-bridge") || (msg.token && msg.token !== bridgeToken)) return;
    if (msg.type === "locus:init") {
      const payload = await ensureInitPayload();
      if (iframe.contentWindow) iframe.contentWindow.postMessage(payload, "*");
    } else if (msg.type === "locus:inspectRef" && msg.ref) {
      onInspectRef?.(msg.ref, msg.excerpt || "");
    } else if (msg.type === "locus:openFigure" && msg.figure) {
      onOpenFigure?.(msg.figure);
    } else if (msg.type === "locus:askFromHere") {
      onAskFromHere?.(msg);
    } else if (msg.type === "locus:stateChange") {
      const idx = Number.isInteger(msg.stateIndex ?? msg.index)
        ? msg.stateIndex ?? msg.index
        : states.findIndex((s) => s.id === msg.stateId);
      if (idx >= 0) updateHostChrome(idx, msg.caption || "");
      onStateChange?.(states[idx] || { id: msg.stateId }, idx);
    } else if (msg.type === "locus:resize" && Number.isFinite(Number(msg.height))) {
      const clamped = Math.max(180, Math.min(1200, Math.ceil(Number(msg.height))));
      iframe.style.height = `${clamped}px`;
      if (expandBtn) expandBtn.hidden = clamped < 520;
    }
  }

  function onHostThemeChange(ev) {
    if (!wrapper.isConnected) {
      window.removeEventListener("locus:themechange", onHostThemeChange);
      return;
    }
    const nextPalette = ev?.detail?.palette || palette;
    if (iframe.contentWindow) {
      iframe.contentWindow.postMessage(
        {
          channel: "locus-bridge",
          source: "locus-bridge",
          token: bridgeToken,
          type: "locus:themeChange",
          palette: nextPalette,
        },
        "*",
      );
    }
  }

  window.addEventListener("message", onMessage);
  window.addEventListener("locus:themechange", onHostThemeChange);

  const expandBtn = btn(
    "全幅展开查看 ⤢",
    async () => {
      const opener = document.activeElement;
      const dlg = el("dialog", "ed-modal ex-expand-modal");
      const closeBtn = btn("关闭", () => dlg.close(), "ep-drawer-close");
      const body = el("div", "ed-body");
      const modalFrame = el("iframe", "ex-sandbox-frame ex-sandbox-frame-modal");
      modalFrame.setAttribute("sandbox", "allow-scripts");
      modalFrame.title = (item.title || "互动展演") + "（全幅）";
      modalFrame.style.height = "min(76vh, 720px)";
      const payload = await ensureInitPayload();
      modalFrame.srcdoc = buildSrcdoc(sandbox, `${bridgeToken}-modal`, { ...payload, stateIndex: activeIndex, state: states[activeIndex] || null });
      body.append(modalFrame);
      dlg.append(el("header", "", el("h2", "", item.title || "互动展演"), closeBtn), body);
      dlg.addEventListener("close", () => {
        dlg.remove();
        if (opener?.isConnected) opener.focus({ preventScroll: true });
      });
      document.body.append(dlg);
      dlg.showModal();
    },
    "ex-btn-inline ex-expand-trigger",
  );
  expandBtn.hidden = true;

  // Build initial payload with synchronously known refs, then refresh with figure data URIs if any
  const syncInit = {
    channel: "locus-bridge",
    source: "locus-bridge",
    token: bridgeToken,
    type: "locus:init",
    palette,
    typography,
    states,
    stateIndex: activeIndex,
    state: states[activeIndex] || null,
    initialState: states[activeIndex]?.id || "",
    initialIndex: activeIndex,
    bindings: sandbox.bindings || { refs: [], figures: [] },
    refs: {},
    figures: {},
  };
  if (sandbox.bindings?.figures?.length) {
    ensureInitPayload().then((full) => {
      if (!wrapper.isConnected) return;
      iframe.srcdoc = buildSrcdoc(sandbox, bridgeToken, full);
    });
  } else {
    iframe.srcdoc = buildSrcdoc(sandbox, bridgeToken, syncInit);
  }
  updateHostChrome(activeIndex);

  const topRow = controls ? el("div", "ex-sandbox-controls-row", controls, expandBtn) : null;
  wrapper.append(topRow || expandBtn, captionBox.textContent ? captionBox : null, iframe);
  host.append(wrapper);
  return wrapper;
}
