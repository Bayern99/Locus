const PAGE_LENGTH = 1280;
const FIRST_SECTION = /^(?:front|back|notes|bib|index)$/;
const ABOUT = /^(?:source and coverage|coverage|source|reading boundary|bibliograph(?:y|ic details)|版本(?:与范围)?|版本及范围|来源(?:与覆盖)?|覆盖|阅读范围|书目信息)$/i;

function element(tag, cls = "", ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.append(...children.filter(child => child != null));
  return node;
}

function action(label, run, cls = "ed-link") {
  const node = element("button", cls, label);
  node.type = "button";
  node.addEventListener("click", run);
  return node;
}

function inline(node, text) {
  const tokens = text.split(/(!?\[[^\]\n]+\]\([^\)\n]+\)|\*\*[^*\n]+\*\*|(?<!\*)\*[^*\n]+\*(?!\*)|`[^`\n]+`)/g);
  for (const token of tokens) {
    if (!token) continue;
    const link = /^!?\[([^\]]+)\]\([^)]+\)$/.exec(token);
    if (link) node.append(link[1]);
    else if (token.startsWith("**") && token.endsWith("**")) node.append(element("strong", "", token.slice(2, -2)));
    else if (token[0] === "*" && token.endsWith("*") && token.length > 2) node.append(element("em", "", token.slice(1, -1)));
    else if (token[0] === "`" && token.endsWith("`") && token.length > 2) node.append(element("code", "", token.slice(1, -1)));
    else node.append(token);
  }
  return node;
}

function unmarked(text) {
  return text.replace(/[`*_]/g, "").trim();
}

function documentURL(record) {
  return (record.workUrl || "").replace(/&line=\d+(?=&|$)/, "").split("#", 1)[0];
}

function documents(refs, kind) {
  const groups = new Map();
  for (const entry of refs) {
    const [, row] = entry;
    if (row.kind !== kind || !row.text?.trim()) continue;
    const key = documentURL(row);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(entry);
  }
  return [...groups.values()];
}

function textBlocks(records) {
  const blocks = [];
  let prevLine = null;
  for (const [ref, row] of records) {
    const [start, end] = row.lines || [];
    const prior = blocks.at(-1);
    if (prior && start !== undefined && (start === prevLine || start === prevLine + 1)) {
      // A split inside a long block leaves no blank line between the records.
      // Rejoin those pieces before deciding where to stop reading.
      const separator = start !== prevLine ? "\n" :
        /[A-Za-z0-9]$/.test(prior.text) && /^[A-Za-z0-9]/.test(row.text) ? " " : "";
      prior.text += separator + row.text;
      prior.refs.push(ref);
    } else {
      blocks.push({text: row.text, refs: [ref]});
    }
    prevLine = end;
  }
  return blocks;
}

function readingPages(records, skipMetadata) {
  const groups = [];
  let group = {title: "", blocks: []};
  let hidden = false;
  for (const block of textBlocks(records)) {
    const lines = block.text.trim().split("\n");
    const heading = /^\s*(#{1,3})\s+(.+?)\s*#*$/.exec(lines[0]);
    if (heading) {
      if (group.blocks.length) groups.push(group);
      const title = unmarked(heading[2]);
      group = {title: heading[1].length > 1 ? title : "", blocks: []};
      hidden = skipMetadata && ABOUT.test(title);
      lines.shift();
    }
    const text = lines.join("\n").trim();
    if (!hidden && text && !(skipMetadata && /^(?:[-*] (?:作者|初版|来源指纹|综合依据|覆盖|定位|Status|Source span|Heading path)\s*[:：][^\n]*\n?)+$/.test(text))) {
      group.blocks.push({text, refs: block.refs});
    }
  }
  if (group.blocks.length) groups.push(group);
  const pages = [];
  for (const {title, blocks} of groups) {
    let page = [];
    let length = 0;
    for (const block of blocks) {
      if (page.length && length + block.text.length > PAGE_LENGTH) {
        pages.push({title, blocks: page});
        page = [];
        length = 0;
      }
      page.push(block);
      length += block.text.length;
    }
    if (page.length) pages.push({title, blocks: page});
  }
  return pages;
}

function appendPassage(parent, text, original = false) {
  let paragraph = [];
  let list = null, table = null, fence = null, code = [];
  function flush() {
    if (!paragraph.length) return;
    parent.append(inline(element("p", original ? "mp-overview-lines" : ""), paragraph.join(original ? "\n" : " ")));
    paragraph = [];
  }
  function row(cells) {
    const first = !table;
    if (!table) {
      table = element("table");
      const region = element("div", "mp-overview-table", table);
      region.tabIndex = 0;
      region.setAttribute("role", "region");
      region.setAttribute("aria-label", "笔记中的表格");
      parent.append(region);
    }
    const tr = element("tr");
    for (const cell of cells) {
      const node = inline(element(first ? "th" : "td"), cell);
      if (first) node.scope = "col";
      tr.append(node);
    }
    table.append(tr);
  }
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    const fenceLine = /^(`{3,}|~{3,})/.exec(trimmed);
    if (fenceLine && (!fence || fenceLine[1][0] === fence[0] && fenceLine[1].length >= fence.length)) {
      flush(); list = table = null;
      if (fence) {
        parent.append(element("pre", "", code.join("\n")));
        code = [];
        fence = null;
      } else fence = fenceLine[1];
      continue;
    }
    if (fence) { code.push(line); continue; }
    if (!trimmed || /^<!--.*-->$/.test(trimmed)) { flush(); list = table = null; continue; }
    const heading = /^(#{1,6})\s+(.+)$/.exec(trimmed);
    const bullet = /^(?:([-*+])|(\d+)[.)])\s+(.+)$/.exec(trimmed);
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      flush(); list = null;
      const cells = trimmed.slice(1, -1).split("|").map(cell => cell.trim());
      if (!cells.every(cell => /^:?-{2,}:?$/.test(cell))) row(cells);
      continue;
    }
    table = null;
    if (bullet) {
      flush();
      const tag = bullet[2] ? "ol" : "ul";
      if (!list || list.localName !== tag) {
        list = element(tag);
        if (bullet[2]) list.start = Number(bullet[2]);
        parent.append(list);
      }
      list.append(inline(element("li"), bullet[3]));
      continue;
    }
    list = null;
    if (heading) {
      flush(); parent.append(inline(element("h4"), heading[2]));
    } else if (trimmed.startsWith(">")) {
      flush(); parent.append(inline(element("blockquote"), trimmed.replace(/^>\s?/, "")));
    } else {
      paragraph.push(trimmed);
    }
  }
  flush();
  if (fence) parent.append(element("pre", "", code.join("\n")));
}

function shortSource(refs, sections) {
  if (sections.length > 2) return [];
  const source = refs.filter(([, row]) => row.kind === "source" && row.text?.trim());
  const units = source.filter(([, row]) => !/^#{1,6} [^\n]+$/.test(row.text.trim()));
  return units.reduce((length, [, row]) => length + row.text.length, 0) <= 480 ? units : [];
}

function relatedFigure(figures, sections) {
  return Object.entries(figures).find(([, item]) => item.box?.length === 4 &&
    item.box.every(Number.isFinite) && item.box[2] > 0 && item.box[3] > 0 &&
    item.url?.startsWith("/work/image?") && item.sectionIds?.some(id => sections.includes(id)));
}

function figureCard(id, asset, open) {
  const crop = element("span", "mp-overview-crop");
  const image = element("img");
  const frame = element("figure", "mp-overview-figure");
  const title = asset.locator ? "原版图 · " + asset.locator : "原版图";
  image.loading = "lazy";
  image.decoding = "async";
  image.alt = asset.text || title;
  const picture = action("", () => open(id), "mp-overview-picture");
  picture.setAttribute("aria-label", "打开" + title);
  picture.append(crop);
  crop.append(image);
  const [x, y, width, height] = asset.box;
  image.addEventListener("load", () => {
    if (!image.naturalWidth || !image.naturalHeight || width <= 0 || height <= 0) return;
    crop.style.aspectRatio = image.naturalWidth * width / (image.naturalHeight * height);
    crop.classList.add("mp-overview-cropped");
    Object.assign(image.style, {width: `${100 / width}%`, height: `${100 / height}%`,
      left: `${-100 * x / width}%`, top: `${-100 * y / height}%`});
  }, {once: true});
  image.addEventListener("error", () => { picture.hidden = true; }, {once: true});
  image.src = asset.url;
  frame.append(picture, element("figcaption", "", element("small", "", title),
    asset.text ? element("p", "", asset.text) : null, action("查看原版图", () => open(id))));
  return frame;
}

/** Present a reading front from the archive itself. No model edition is required. */
export function renderOverview(host, folio, {inspect, browse, figure} = {}) {
  const refs = Object.entries(folio.references || {});
  const sections = folio.sections || [];
  const byId = new Map(sections.map(section => [section.id, section]));
  const byRef = new Map(refs);
  const notes = sections.filter(section => section.noteIds?.length);
  const chapters = folio.chapters || [];
  const figures = folio.figures || {};
  const root = element("section", "mp-overview");
  const sources = shortSource(refs, sections);
  const reading = element("div", "mp-overview-reading");
  const content = element("article", "mp-overview-content");
  const panel = element("div", "mp-overview-panel");
  root.append(reading, panel);
  host.append(root);

  if (sources.length) {
    const original = element("section", "mp-overview-original", element("h2", "ed-kicker", "原文转写"));
    for (const [, row] of sources) appendPassage(original, row.text, true);
    if (inspect) original.append(action("查原文定位 ↗", () => inspect(sources[0][0])));
    reading.append(original);
  }

  if (!notes.length) {
    const hasSource = refs.some(([, row]) => row.kind === "source");
    if (!sources.length) reading.append(element("h2", "", hasSource ? "阅读原文" : "档案目录"));
    reading.append(element("p", "ed-caption", hasSource ? "这个档案目前提供原文索引，精读笔记尚待补充。"
      : "这个档案暂时没有可以直接展开的原文或精读段落。"));
    if (browse) reading.append(action(hasSource ? "打开原文目录 ↗" : "查看档案目录 ↗", () => browse()));
    return root;
  }

  const tracks = [];
  const first = notes.find(section => !FIRST_SECTION.test(section.chapter)) || notes[0];
  for (const [kind, title] of [["synthesis", "全篇综合"], ["map", "论证脉络"]]) {
    const records = documents(refs, kind)[0];
    if (records) tracks.push({title, records, sections: []});
  }
  if (sources.length || !tracks.length) {
    const records = first.noteIds.map(id => [id, byRef.get(id)]).filter(([, row]) => row?.text?.trim());
    tracks.unshift({title: "精读笔记", records, sections: [first.id]});
  }

  let current, pages, position;
  function show(track, shouldFocus = true) {
    current = track;
    pages = readingPages(track.records, true);
    position = 0;
    draw(shouldFocus);
  }
  function draw(shouldFocus) {
    const page = pages[position];
    const title = element("h2", "", current.title);
    title.tabIndex = -1;
    const selection = tracks.length > 1 && element("nav", "mp-overview-tracks", ...tracks.map(track => {
      const link = action(track.title, () => show(track));
      link.setAttribute("aria-pressed", String(track === current));
      return link;
    }));
    if (selection) selection.setAttribute("aria-label", "档案里的读法");
    const nodes = [title, selection || null];
    if (page?.title) nodes.push(element("h3", "", page.title));
    const body = element("div", "mp-overview-passage");
    if (page) {
      for (const block of page.blocks) appendPassage(body, block.text);
    } else {
      body.append(element("p", "", "此节没有可展开的档案段落。"));
    }
    const locator = page?.blocks[0]?.refs[0] || current.records[0]?.[0];
    const place = locator && byRef.get(locator);
    const controls = element("div", "mp-overview-controls");
    if (inspect && place) controls.append(action("在档案中定位 ↗", () => inspect(locator)));
    if (browse && current.sections.length) controls.append(action("查本节上下文与原文 ↗", () => browse(current.sections[0])));
    if (pages.length > 1) {
      const previous = action("前一段", () => { position--; draw(true); });
      const next = action("接着读", () => { position++; draw(true); });
      previous.disabled = position === 0;
      next.disabled = position === pages.length - 1;
      controls.append(element("span", "mp-overview-pager", previous,
        element("small", "", `${position + 1} / ${pages.length}`), next));
    }
    const ownFigure = figure && relatedFigure(figures, current.sections);
    nodes.push(body, controls, ownFigure ? figureCard(...ownFigure, figure) : null);
    content.replaceChildren(...nodes.filter(Boolean));
    if (shouldFocus) title.focus();
  }

  const navigation = element("details", "ed-fold mp-overview-navigation",
    element("summary", "", notes.length === 1 ? "浏览原书与相关材料" : "按原书章节阅读"));
  const chapterChoice = element("select");
  const sectionChoice = element("select");
  const chapterLabel = element("label", "ed-label", "原书章节", chapterChoice);
  const sectionLabel = element("label", "ed-label", "精读单元", sectionChoice);
  const choices = chapters.filter(chapter => chapter.sectionIds.some(id => byId.get(id)?.noteIds?.length));
  if (choices.length) {
    for (const chapter of choices) chapterChoice.add(new Option(chapter.title, chapter.id));
    chapterChoice.value = first.chapter;
  }
  function offerSections() {
    const chapter = choices.find(item => item.id === chapterChoice.value);
    const options = chapter ? chapter.sectionIds.map(id => byId.get(id)).filter(section => section?.noteIds?.length) : notes;
    sectionChoice.replaceChildren(...options.map(section => new Option(section.title, section.id)));
  }
  offerSections();
  sectionChoice.value = first.id;
  chapterChoice.addEventListener("change", offerSections);
  navigation.append(element("div", "mp-overview-jump", choices.length > 1 ? chapterLabel : null, sectionLabel,
    action("读这一节", () => {
      const section = byId.get(sectionChoice.value);
      if (!section) return;
      const records = section.noteIds.map(id => [id, byRef.get(id)]).filter(([, row]) => row?.text?.trim());
      show({title: section.title, sections: [section.id], records});
    }, "ed-button")));
  const allFigures = Object.keys(figures);
  if (browse || figure && allFigures.length) {
    navigation.append(element("div", "mp-overview-controls",
      browse ? action("打开资料目录 ↗", () => browse()) : null,
      figure && allFigures.length ? action("浏览原版图像 ↗", () => figure(allFigures[0])) : null));
  }
  reading.append(content);
  panel.append(navigation);
  if (tracks[0]) show(tracks[0], false);
  return root;
}
