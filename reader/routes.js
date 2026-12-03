const kinds = {
  source: "原文", note: "精读", chapter: "章综合", map: "论证脉络",
  synthesis: "全篇综合", contradictions: "核对记", atlas: "精选图读",
};
const stepNumber = i => String(i + 1).padStart(2, "0");
const distinct = values => [...new Set(values.filter(Boolean))];

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child != null && child !== ""));
  return node;
}

function button(label, className, action) {
  const node = element("button", className, label);
  node.type = "button";
  node.onclick = action;
  return node;
}

function fold(label, ...content) {
  return element("details", "mp-routes-fold", element("summary", "", label), ...content);
}

function excerpt(text, limit = 160) {
  const line = String(text || "").trim().replace(/\s+/g, " ");
  return line.length <= limit ? line : line.slice(0, limit) + "…";
}

function chapterTag(chapter, index) {
  if (chapter.id === "intro") return "引言";
  if (chapter.id === "front") return "卷首";
  const match = /^(?:ch|chapter)[-_.]?(\d+)$/i.exec(chapter.id);
  return match ? "第 " + Number(match[1]) + " 章" : "篇章 " + (index + 1);
}

function uses(part) {
  return [
    ...(part.paragraphs || []).map(p => ({label: "正文释读", text: p.text, refs: p.refs})),
    part.quotation?.ref && {
      label: "摘录与译段",
      text: part.quotation.translation || part.quotation.excerpt,
      refs: [part.quotation.ref],
    },
    ...(part.graph?.sources || []).map(s => ({label: "推论前提", text: s.detail || s.label, refs: s.refs})),
    ...(part.visual?.items || []).map(i => ({label: "图中对象", text: i.detail || i.label, refs: [i.ref]})),
  ].filter(Boolean);
}

function indexReading(folio, parts, survey) {
  const sections = new Map(folio.sections.map(s => [s.id, s]));
  const references = folio.references || {};
  const chapters = folio.chapters || [];
  const rows = new Map(chapters.map((c, i) =>
    [c.id, {chapter: c, label: chapterTag(c, i), scenes: new Map(), leads: []}]));
  const general = [];

  function chapterIds(refs, actualUse) {
    return distinct(refs.flatMap(id => {
      const ref = references[id];
      if (!ref || actualUse && !["source", "note"].includes(ref.kind)) return [];
      return (ref.sectionIds || []).map(sid => sections.get(sid)?.chapter);
    })).filter(id => rows.has(id));
  }

  parts.forEach((part, index) => {
    for (const use of uses(part)) {
      const ids = distinct(use.refs || []);
      for (const chapterId of chapterIds(ids, true)) {
        const row = rows.get(chapterId);
        const citations = ids.filter(id => chapterIds([id], true).includes(chapterId));
        if (!row.scenes.has(index)) row.scenes.set(index, {refs: new Set(), uses: []});
        const scene = row.scenes.get(index);
        scene.uses.push({...use, refs: citations});
        citations.forEach(id => scene.refs.add(id));
      }
    }
  });

  for (const lead of survey) {
    if (!lead.thought?.trim()) continue;
    const item = {thought: lead.thought, refs: distinct(lead.refs || []).filter(id => references[id])};
    const ids = chapterIds(item.refs, false);
    if (ids.length) ids.forEach(id => rows.get(id).leads.push(item));
    else general.push(item);
  }
  return {sections, references, rows, general};
}

/** Index the citations made by the selected edition, then let the reader trace them back. */
export function renderRoutes(host, folio, content, {state = {}, change, inspect, browse, ask, read} = {}) {
  const root = element("section", "mp-routes");
  if (!content || (folio.sections || []).length <= 6) return null;
  host.append(root);
  root.setAttribute("aria-label", "沿原书再读");

  const parts = content.parts || [];
  const {sections, references, rows, general} = indexReading(folio, parts, content.survey || []);
  if (!rows.size) {
    root.append(element("p", "", "当前档案尚无可定位的原书章节。"));
    return root;
  }
  if (!rows.has(state.chapter)) {
    state.chapter = [...rows].find(([, row]) => row.scenes.size)?.[0] || rows.keys().next().value;
  }
  const cellControls = new Map();
  const chapterControls = new Map();
  const panel = element("aside", "mp-routes-panel");
  panel.tabIndex = -1;
  panel.setAttribute("aria-label", "所选章节");
  let opener;

  function refLinks(refs) {
    const list = element("div", "mp-routes-links");
    for (const id of refs) {
      const ref = references[id];
      if (!inspect || !ref) continue;
      const label = [kinds[ref.kind] || "材料", ref.locator].filter(Boolean).join(" · ");
      const control = button(label + " ↗", "mp-routes-link", () => inspect(id));
      control.title = excerpt(ref.quote || ref.text);
      list.append(control);
    }
    return list;
  }

  function follow(index, type = "mp-routes-link") {
    return read ? button(stepNumber(index) + "　" + parts[index].title + " ↗", type, () => read(index))
      : element("span", "", stepNumber(index) + "　" + parts[index].title);
  }

  function leadList(leads) {
    return element("div", "mp-routes-leads", ...leads.map(item => element("article", "mp-routes-lead",
      element("p", "", item.thought),
      refLinks(item.refs),
      ask && item.refs.length ? button("以这条线索起草续问 ↗", "mp-routes-link", () => ask(item.refs, item.thought)) : null
    )));
  }

  function drawPanel() {
    const selected = rows.get(state.chapter);
    const {chapter, label, scenes, leads} = selected;
    const title = element("header", "",
      element("div", "mp-routes-label", label),
      element("h3", "", chapter.title)
    );
    const steps = element("section", "mp-routes-from",
      element("h4", "", "本次怎样读到这里")
    );
    const firstToOpen = state.step == null ? scenes.keys().next().value : state.step;
    if (!scenes.size) steps.append(element("p", "mp-routes-note", "本次各步没有直接引用本章原文或节笔记。"));
    for (const [index, use] of scenes) {
      const details = fold("查看引用怎样使用",
        ...use.uses.map(row => element("div", "mp-routes-use",
          element("strong", "", row.label),
          element("p", "", excerpt(row.text)),
          refLinks(row.refs)
        ))
      );
      details.open = index === firstToOpen;
      steps.append(element("article", "mp-routes-step",
        follow(index, "mp-routes-step-title"),
        element("p", "mp-routes-note", use.refs.size + " 处直接引用"),
        details
      ));
    }
    const available = (chapter.sectionIds || []).map(id => sections.get(id)).filter(Boolean);
    const notes = available.filter(s => s.noteIds?.length || s.workUrl);
    const originals = notes.length && browse ? fold("打开本章精读 · " + notes.length + " 节",
      ...notes.map(s => button(s.title + " ↗", "mp-routes-unit", () => browse(s.id)))
    ) : null;
    if (originals && !scenes.size) originals.open = true;
    const ideas = leads.length ? fold("通读线索 · " + leads.length,
      element("p", "mp-routes-note", "以下由模型通读提出，尚未按研读步骤分别复核。"), leadList(leads)
    ) : null;
    if (ideas && !scenes.size) ideas.open = true;
    const back = opener ? button("回到章目表 ↖", "mp-routes-link mp-routes-back", () => opener.focus()) : null;
    panel.replaceChildren(...[title, steps, originals, ideas, back].filter(Boolean));
  }

  function select(chapter, step, origin) {
    opener = origin;
    state.chapter = chapter;
    state.step = step;
    mark();
    drawPanel();
    change?.(state);
    panel.focus({preventScroll: true});
    const box = panel.getBoundingClientRect();
    if (box.top < 0 || box.top > window.innerHeight - 150) panel.scrollIntoView({block: "start"});
  }

  function mark() {
    for (const [id, control] of chapterControls) {
      control.setAttribute("aria-pressed", String(state.chapter === id));
      control.closest("tr").classList.toggle("is-selected", state.chapter === id);
    }
    for (const [id, cells] of cellControls) {
      for (const [i, control] of cells) {
        control.setAttribute("aria-pressed", String(state.chapter === id && state.step === i));
      }
    }
  }

  const title = element("header", "mp-routes-head",
    element("div", "mp-routes-label", folio.title),
    element("h1", "", "沿原书再读"),
    element("p", "", "从原书章节找回本次研读用过的材料，也可以从还未展开的通读线索继续。")
  );

  const colHead = element("tr", "", element("th", "", "原书章节"));
  colHead.firstChild.scope = "col";
  parts.forEach((part, i) => {
    const step = button(stepNumber(i), "mp-routes-col", () => read?.(i));
    step.setAttribute("aria-label", "第 " + (i + 1) + " 步　" + part.title);
    step.title = part.title;
    if (!read) step.disabled = true;
    const column = element("th", "", step);
    column.scope = "col";
    colHead.append(column);
  });
  const tableBody = element("tbody", "");
  for (const [id, row] of rows) {
    const title = element("span", "mp-routes-chapter-text", row.chapter.title);
    const chapter = button(title, "mp-routes-row-button", event => select(id, null, event.currentTarget));
    if (row.leads.length) chapter.append(element("small", "mp-routes-hits", "线索 " + row.leads.length));
    chapter.title = row.chapter.title;
    chapterControls.set(id, chapter);
    const titleCell = element("th", "", chapter);
    titleCell.scope = "row";
    const tableRow = element("tr", "", titleCell);
    const cells = new Map();
    parts.forEach((part, i) => {
      const connection = row.scenes.get(i);
      if (connection) {
        const count = connection.refs.size;
        const click = button(element("span", "", count), "mp-routes-count",
          event => select(id, i, event.currentTarget));
        click.setAttribute("aria-label", row.chapter.title + "、第 " + (i + 1) + " 步，" + count + " 处直接引用");
        click.title = part.title + " · " + count + " 处直接引用";
        cells.set(i, click);
        tableRow.append(element("td", "", click));
      } else {
        const empty = element("span", "mp-routes-zero", "·");
        empty.setAttribute("aria-label", "没有直接引用");
        tableRow.append(element("td", "", empty));
      }
    });
    cellControls.set(id, cells);
    tableBody.append(tableRow);
  }
  const table = element("table", "mp-routes-table", element("thead", "", colHead), tableBody);
  const scroller = element("div", "mp-routes-scroll", table);
  scroller.tabIndex = 0;
  scroller.setAttribute("role", "region");
  scroller.setAttribute("aria-label", "原书章节与研读步骤对照");

  const matrix = element("div", "mp-routes-matrix",
    element("p", "mp-routes-note", "横看研读步骤，纵读原书章节。数字是本步实际引用的原文和节笔记数。"),
    scroller,
    fold("研读步骤名称", ...parts.map((_, i) => follow(i, "mp-routes-unit")))
  );
  root.append(title, element("div", "mp-routes-layout", matrix, panel));
  if (general.length) root.append(fold("尚未指向具体章节的通读线索 · " + general.length,
    element("p", "mp-routes-note", "这组线索还需要落到原文或精读段落，方可判断。"), leadList(general)));
  mark();
  drawPanel();
  return root;
}
