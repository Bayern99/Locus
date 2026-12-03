const KIND_LABEL = {
  source: "原文", note: "精读笔记", map: "论证与阅读地图",
  synthesis: "全书综合", contradictions: "疑点与订正", chapter: "章节综合", atlas: "既有图读",
};
const STATUS_LABEL = {
  "verified-original": "已核对本地原件的版本指纹",
  unverified: "原件版本未核验",
  "text-only": "本机仅有原文转写",
  "notes-only": "本机仅有精读档案",
  unread: "待精读", "targeted-read": "按问题选读", "missing-note": "未找到笔记",
  unreadable: "档案标记为不可读", "in-progress": "精读进行中",
};
const PAGE_SIZE = 28;

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children);
  return node;
}

function button(label, action, className = "") {
  const target = element("button", className, label);
  target.type = "button";
  target.addEventListener("click", action);
  return target;
}

function workLink(url, label) {
  if (!url || !/^\/(?:works|atlas)(?:\?|$)/.test(url)) return element("span", "", "");
  const target = element("a", "", label + " ↗");
  target.href = url;
  target.target = "_blank";
  target.rel = "noopener";
  return target;
}

function loadStyles() {
  if (document.querySelector('link[href="/reader/evidence.css"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = "/reader/evidence.css";
  document.head.append(link);
}

function quoteMatcher(excerpt) {
  const tokens = typeof excerpt === "string" && excerpt.trim() ? excerpt.trim().slice(0, 2000).split(/\s+/) : [];
  const escape = word => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return tokens.length ? new RegExp(tokens.map(escape).join("\\s+"), "iu") : null;
}

function addText(target, text, matcher) {
  const match = matcher?.exec(text);
  if (!match) {
    target.append(text);
    return;
  }
  target.append(text.slice(0, match.index), element("mark", "", match[0]), text.slice(match.index + match[0].length));
}

function addInline(target, text, matcher) {
  // Render the note's own headings and emphasis. Archive text is always inserted as text nodes.
  const chunks = text.split(/(\*\*[^*]+\*\*|(?<!\*)\*[^*\n]+\*(?!\*)|`[^`]+`|\[[^\]]+\]\([^)]+\))/g);
  for (const chunk of chunks) {
    if (!chunk) continue;
    const link = /^\[([^\]]+)\]\(([^)]+)\)$/.exec(chunk);
    if (link) {
      addText(target, link[1], matcher);
    } else if (chunk.startsWith("**") && chunk.endsWith("**") && chunk.length > 4) {
      const strong = element("strong"); addText(strong, chunk.slice(2, -2), matcher); target.append(strong);
    } else if (chunk.startsWith("*") && chunk.endsWith("*") && chunk.length > 2) {
      const em = element("em"); addText(em, chunk.slice(1, -1), matcher); target.append(em);
    } else if (chunk.startsWith("`") && chunk.endsWith("`") && chunk.length > 2) {
      const code = element("code"); addText(code, chunk.slice(1, -1), matcher); target.append(code);
    } else {
      addText(target, chunk, matcher);
    }
  }
}

function renderPassage(raw, excerpt) {
  const root = element("div", "evidence-text");
  const matcher = quoteMatcher(excerpt);
  const lines = raw.split("\n");
  let paragraph = [];
  let list = null;
  let code = null;
  let fence = null;
  const flush = () => {
    if (!paragraph.length) return;
    const p = element("p");
    addInline(p, paragraph.join(" "), matcher);
    root.append(p);
    paragraph = [];
  };
  for (const line of lines) {
    const fenceMatch = /^ {0,3}(`{3,}|~{3,})/.exec(line);
    if (fenceMatch && (!fence || fence[0] === fenceMatch[1][0] && fenceMatch[1].length >= fence.length)) {
      flush();
      list = null;
      if (code) {
        addText(root.appendChild(element("pre")), code.join("\n"), matcher);
        code = null;
        fence = null;
      } else {
        code = [];
        fence = fenceMatch[1];
      }
      continue;
    }
    if (code) { code.push(line); continue; }
    if (!line.trim()) { flush(); list = null; continue; }
    const heading = /^ {0,3}(#{1,6})\s+(.+)$/.exec(line);
    const item = /^\s*(?:([-*+])|(\d+)\.)\s+(.+)$/.exec(line);
    if (heading) {
      flush(); list = null;
      addInline(root.appendChild(element(heading[1].length < 3 ? "h3" : "h4")), heading[2], matcher);
    } else if (item) {
      flush();
      const tag = item[2] ? "ol" : "ul";
      if (!list || list.localName !== tag) list = root.appendChild(element(tag));
      addInline(list.appendChild(element("li")), item[3], matcher);
    } else if (line.trim().startsWith(">")) {
      flush(); list = null;
      addInline(root.appendChild(element("blockquote")), line.trim().replace(/^>\s*/, ""), matcher);
    } else if (line.trim().startsWith("|")) {
      flush(); list = null;
      addText(root.appendChild(element("div", "evidence-table-row")), line.trim(), matcher);
    } else if (!/^<!--.+-->$/.test(line.trim())) {
      list = null;
      paragraph.push(line.trim());
    }
  }
  flush();
  if (code) addText(root.appendChild(element("pre")), code.join("\n"), matcher);
  return root;
}

function documentKey(url) {
  return (url || "").split(/[?&]line=|#/)[0];
}

export function evidenceDesk(folio, {onAsk, onFigureAsk, bookmarks, pin, recordsFor, revisit} = {}) {
  loadStyles();
  const references = new Map(Object.entries(folio.references || {}));
  const figures = new Map(Object.entries(folio.figures || {}));
  const sections = new Map((folio.sections || []).map(s => [s.id, s]));
  const first = [...sections.values()].find(s => /^ch\d|^intro/.test(s.id))?.id || sections.keys().next().value || "";
  const dialog = element("dialog", "evidence-desk");
  const container = element("div", "evidence-shell");
  const head = element("header", "evidence-head");
  const controls = element("div", "evidence-controls");
  const body = element("div", "evidence-scroll");
  const dialogTitle = element("h2", "", "原文与精读");
  dialogTitle.id = "studio-evidence-title";
  dialog.setAttribute("aria-labelledby", dialogTitle.id);
  head.append(element("div", "", dialogTitle, element("p", "", folio.title || "")),
              button("关闭", () => close(), "evidence-close"));
  container.append(head, controls, body);
  dialog.append(container);
  document.body.append(dialog);
  let opener = null;
  let state = {mode: "note", sectionId: first, selected: "", excerpt: "", query: "", start: 0};
  const sourceRows = [...references].filter(([, r]) => r.kind === "source");
  const bySection = new Map();
  for (const [key, row] of references) {
    for (const sid of row.sectionIds || []) {
      if (!bySection.has(sid)) bySection.set(sid, []);
      bySection.get(sid).push([key, row]);
    }
  }

  function close() {
    if (dialog.open) dialog.close();
  }

  function show() {
    if (!dialog.open) {
      opener = document.activeElement;
      dialog.showModal();
    }
    renderControls();
    renderBody(true);
  }

  function destroy() {
    close();
    dialog.remove();
  }

  dialog.addEventListener("close", () => {
    if (opener?.isConnected && document.activeElement === document.body) opener.focus({preventScroll: true});
    opener = null;
  });

  function inspect(refId, excerpt = "") {
    const row = references.get(refId);
    if (!row) return;
    const candidates = row.sectionIds || [];
    const sectionId = candidates.includes(state.sectionId) ? state.sectionId : candidates[0] || "";
    state = {mode: row.kind === "source" ? "source" : row.kind === "note" ? "note" : "archive",
             sectionId, selected: refId, excerpt: excerpt || row.quote || "", query: "", start: 0};
    show();
  }

  function figure(figureId) {
    const row = figures.get(figureId);
    if (!row) return;
    state = {...state, mode: "figures", sectionId: row.sectionIds?.[0] || "", selected: figureId, query: "", start: 0};
    show();
  }

  function browse(sectionId = first) {
    const section = sections.has(sectionId) ? sectionId : first;
    const mode = sections.get(section)?.noteIds?.length ? "note" : "source";
    state = {mode, sectionId: section, selected: "", excerpt: "", query: "", start: 0};
    show();
  }

  function renderControls() {
    const scope = element("select", "");
    const whole = element("option", "", "全书");
    whole.value = "";
    scope.append(whole);
    for (const section of sections.values()) {
      const option = element("option", "", section.title + (STATUS_LABEL[section.status] ? " · " + STATUS_LABEL[section.status] : ""));
      option.value = section.id;
      scope.append(option);
    }
    scope.value = state.sectionId;
    scope.addEventListener("change", () => {
      state = {...state, sectionId: scope.value, selected: "", excerpt: "", start: 0};
      renderBody(true);
    });
    const scopeLabel = element("label", "evidence-scope", element("span", "", "范围"), scope);
    const form = element("form", "evidence-search");
    const query = element("input");
    query.type = "search";
    query.value = state.mode === "search" ? state.query : "";
    query.placeholder = sourceRows.some(([, ref]) => ref.page) ? "搜全书或输入 PDF 页码" : "搜全书";
    query.setAttribute("aria-label", query.placeholder);
    const submit = element("button", "", "查找");
    form.append(query, submit);
    form.addEventListener("submit", event => {
      event.preventDefault();
      const value = query.value.trim();
      if (!value) return;
      const match = /^(?:PDF\s*(?:p\.?\s*)?)?(\d+)$/i.exec(value);
      const page = match && sourceRows.find(([, row]) => row.page === Number(match[1]));
      if (page) {
        inspect(page[0]);
        return;
      }
      state = {...state, mode: "search", sectionId: "", selected: "", excerpt: "", query: value, start: 0};
      renderControls();
      renderBody(true);
      controls.querySelector('input[type="search"]').focus();
    });
    const tabs = element("nav", "evidence-tabs");
    tabs.setAttribute("aria-label", "阅读资料");
    const views = [["note", "精读"], ["source", "原文"], ["archive", "全书资料"]];
    if (figures.size) views.push(["figures", "图版"]);
    for (const [mode, label] of views) {
      const tab = button(label, () => {
        state = {...state, mode, selected: "", excerpt: "", query: "", start: 0};
        renderControls();
        renderBody(true);
        controls.querySelector(`[data-mode="${mode}"]`)?.focus();
      });
      tab.dataset.mode = mode;
      tab.setAttribute("aria-pressed", state.mode === mode);
      tabs.append(tab);
    }
    controls.replaceChildren(element("div", "evidence-tools", scopeLabel, form), tabs);
  }

  function selectedFigure(id, row) {
    const image = element("img");
    image.src = row.url;
    image.alt = row.text || "原版图像";
    image.decoding = "async";
    const result = element("figure", "evidence-original", image, element("figcaption", "", row.text || row.locator));
    const box = row.box;
    if (box?.length === 4 && box.every(Number.isFinite) && box[2] > 0 && box[3] > 0) {
      const crop = element("div", "evidence-crop", image);
      image.style.width = `${100 / box[2]}%`;
      image.style.left = `${-100 * box[0] / box[2]}%`;
      image.style.top = `${-100 * box[1] / box[3]}%`;
      crop.style.aspectRatio = `${box[2]} / ${box[3]}`;
      image.addEventListener("load", () => {
        crop.style.aspectRatio = `${image.naturalWidth * box[2]} / ${image.naturalHeight * box[3]}`;
      }, {once: true});
      result.prepend(crop);
    }
    const actions = element("div", "evidence-actions",
      workLink(row.workUrl, "回原页正文"),
      button(box ? "看同版整页" : "打开原页图像", () => {
        result.querySelector(".evidence-crop")?.replaceWith(image);
        image.removeAttribute("style");
      })
    );
    if (onFigureAsk) actions.append(button("从这幅图重读全篇 ↗", () => {
      close();
      onFigureAsk(id);
    }));
    result.append(actions);
    return result;
  }

  function recordBlock(id, row) {
    const picked = id === state.selected;
    const caption = element("span", "evidence-locator", `${KIND_LABEL[row.kind] || ""} · ${row.locator}`);
    const article = element("article", "evidence-record", caption);
    article.dataset.ref = id;
    if (picked) {
      article.classList.add("evidence-selected");
      article.tabIndex = -1;
    }
    const highlight = picked && row.kind !== "atlas" ? state.excerpt : state.mode === "search" ? state.query : "";
    article.append(renderPassage(row.text, highlight));
    if (row.quote) article.append(element("blockquote", "evidence-original-quote", row.quote));
    const actions = element("div", "evidence-actions");
    if (pin) {
      const label=()=>bookmarks().includes(id)?"移出我的对读":"加入我的对读";
      const control=button(label(),()=>{
        if (!pin(id)) {control.textContent="已选满四处，请先移除一处";return;}
        control.textContent=label();
      });
      actions.append(control);
    }
    if (row.workUrl) actions.append(workLink(row.workUrl, row.kind === "atlas" ? "回既有图读" : "在作品阅读中定位"));
    if (onAsk && (row.kind === "source" || row.kind === "note")) {
      actions.append(button("从这里追问", () => {
        close();
        onAsk(id);
      }));
    }
    if (picked && row.imageUrl) actions.append(button("看同版原页", e => {
      const image = element("img", "evidence-page-image");
      image.src = row.imageUrl;
      image.alt = row.locator;
      e.currentTarget.disabled = true;
      article.append(image);
    }));
    if (state.mode === "search") actions.append(button("读前后段落", () => inspect(id, state.query)));
    if (actions.childElementCount) article.append(actions);
    const records = picked ? recordsFor?.(id) : null;
    if (records?.length) {
      const note = element("aside","evidence-personal",
        element("small","","你用过这处材料"), element("p","",records[0].thought),
        button("回看我的判断与当时的条件", () => {close();revisit(id);}));
      article.append(note);
    }
    return article;
  }

  function contextRows() {
    const row = references.get(state.selected);
    const rows = state.sectionId ? bySection.get(state.sectionId) || [] : [...references];
    if (state.mode === "note") return rows.filter(([, ref]) => ref.kind === "note");
    if (state.mode === "source") {
      const page = row?.page;
      if (row?.kind === "source" && page) return sourceRows.filter(([, ref]) => Math.abs(ref.page - page) <= 1);
      return rows.filter(([, ref]) => ref.kind === "source");
    }
    if (state.mode === "search") {
      const needle = state.query.toLocaleLowerCase();
      return rows.filter(([, ref]) => [ref.locator, ref.heading, ref.text, ref.quote].some(t => t?.toLocaleLowerCase().includes(needle)));
    }
    if (row) return [...references].filter(([, ref]) => ref.kind === row.kind && documentKey(ref.workUrl) === documentKey(row.workUrl));
    return [...references].filter(([, ref]) => ref.kind !== "source" && ref.kind !== "note" &&
      (!state.sectionId || !ref.sectionIds?.length || ref.sectionIds.includes(state.sectionId)));
  }

  function renderBody(reset, windowStart = null) {
    const status = STATUS_LABEL[folio.sourceStatus];
    const sectionHeader = sections.get(state.sectionId);
    const crumb = element("p", "evidence-state", [
      status, sectionHeader && sectionHeader.title, sectionHeader && STATUS_LABEL[sectionHeader.status],
      state.mode === "search" && `查找「${state.query}」`,
    ].filter(Boolean).join(" · "));
    const nodes = [crumb];
    if (state.mode === "figures") {
      const selected = figures.get(state.selected);
      if (selected) nodes.push(selectedFigure(state.selected, selected));
      const rows = [...figures].filter(([, row]) => !state.sectionId || row.sectionIds?.includes(state.sectionId));
      const shown = rows.slice(state.start, state.start + PAGE_SIZE);
      const list = element("div", "evidence-picture-list",
        ...shown.map(([id, row]) => button(`${row.locator} · ${row.text}`, () => figure(id))));
      nodes.push(list);
      nodes.push(pagination(rows.length, state.start));
      if (!rows.length) nodes.push(element("p", "evidence-empty", "此范围无已定位的原版图像。"));
    } else {
      const rows = contextRows();
      const i = rows.findIndex(([id]) => id === state.selected);
      const from = windowStart ?? (reset && i >= 0 ? Math.max(0, i - 4) : state.start);
      state.start = from;
      if (!rows.length) {
        const reason = state.mode === "source" && folio.sourceStatus === "notes-only"
          ? "本地档案没有原文转写，可以回到精读笔记。"
          : "此范围没有可展开的段落。";
        nodes.push(element("p", "evidence-empty", reason));
      }
      nodes.push(...rows.slice(from, from + PAGE_SIZE).map(([id, ref]) => recordBlock(id, ref)));
      nodes.push(pagination(rows.length, from));
    }
    body.replaceChildren(...nodes);
    if (reset) body.scrollTop = 0;
    if (reset && state.selected && state.mode !== "figures") {
      const active = [...body.querySelectorAll("[data-ref]")].find(node => node.dataset.ref === state.selected);
      active?.focus({preventScroll: true});
      active?.scrollIntoView({block: "start"});
    }
  }

  function pagination(total, start) {
    const lo = Math.min(start + 1, total);
    const hi = Math.min(start + PAGE_SIZE, total);
    const page = (which, index) => button(which, () => {
      state.start = index;
      renderBody(false, index);
      body.scrollTop = 0;
      body.querySelector(".evidence-pagination button:not(:disabled)")?.focus({preventScroll: true});
    });
    const prev = page("上段", Math.max(0, start - PAGE_SIZE));
    const next = page("下段", start + PAGE_SIZE);
    prev.disabled = start === 0;
    next.disabled = hi >= total;
    const footer = element("nav", "evidence-pagination", prev, element("span", "", `${lo}–${hi} / ${total}`), next);
    footer.hidden = total <= PAGE_SIZE;
    footer.setAttribute("aria-label", "浏览段落");
    return footer;
  }

  return {inspect, figure, browse, close, destroy};
}
