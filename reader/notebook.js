function element(tag, className, ...children) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.append(...children.filter(child => child != null));
  return node;
}

function action(label, fn, className = "ed-link") {
  const button = element("button", className, label);
  button.type = "button";
  button.addEventListener("click", fn);
  return button;
}

function link(label, href, className = "ed-link") {
  const anchor = element("a", className, label);
  anchor.href = href;
  return anchor;
}

function disclosure(label, ...children) {
  return element("details", "ed-fold", element("summary", "", label), ...children);
}

function cite(refs, folio, inspect) {
  return element("div", "ed-refs", ...(refs || [])
    .filter(ref => folio.references[ref])
    .map(ref => action(folio.references[ref].locator + " ↗", () => inspect(ref), "ed-cite")));
}

function readingLabel(row) {
  return row.title + (row.visibility === "personal" ? " · 个人读法" : "") +
    (row.stale ? " · 待重核" : "");
}

function renderEntry(entry, options) {
  const {folio, inspect, read, explore, browse, sectionTitles, entriesById} = options;
  const meta = [entry.kind,entry.findingKind,entry.alignment,entry.origin,entry.status,entry.locator].filter(Boolean);
  const card = element("article", "ed-notebook-entry",
    element("small", "", meta.join(" · ")),
    element("h3", "", entry.title),
    element("p", "ed-prose", entry.text),
    cite(entry.refs, folio, inspect));
  const sections = (entry.sections || []).filter(id => sectionTitles.has(id));
  if (sections.length) card.append(disclosure("回看所属原章", ...sections.map(id =>
    action(sectionTitles.get(id) + " ↗", () => browse(id), "ed-work"))));
  const progress = (entry.progress || []).map(id => entriesById.get(id)).filter(Boolean);
  if (progress.length) card.append(disclosure("后来的读法怎样回答",
    ...progress.map(item => element("div", "ed-record",
      element("small", "", item.status), element("p", "ed-prose", item.text),
      cite(item.refs, folio, inspect)))));
  const actions = element("div", "ed-actions");
  for (const location of entry.locations || []) {
    if (location.edition && location.active !== false) {
      const alt = Number.isInteger(location.lens);
      const label = alt ? "回到全篇异读 ↗" : location.part ? "回到研读第 " + location.part + " 步 ↗" : "回到全篇 ↗";
      const hash = alt ? "lens-"+location.lens+"-"+location.movement : stepHash(location.part,location.claim);
      actions.append(link(label, read(location.edition,hash)));
    }
  }
  if (explore && entry.status !== "待重核") actions.append(
    action("从这里重读全篇 ↗", () => explore(entry)));
  if (actions.childElementCount) card.append(actions);
  return card;
}

function readingColumn(version, title, read) {
  const column = element("article", "ed-comparison-reading",
    element("small", "", title),
    element("h3", "", version.title),
    link("打开完整读法 ↗", read(version.id)));
  if (version.question) column.append(element("p", "ed-deck", version.question));
  if (version.opening) column.append(element("p", "ed-prose", version.opening));
  if (version.throughline) column.append(element("p", "ed-prose", version.throughline));
  if (version.returnTo) column.append(disclosure("回到开篇时的判断",
    element("p", "ed-prose", version.returnTo)));
  return column;
}

function renderComparison(result, options) {
  const {folio, inspect, read} = options;
  const {before, after, materials = {}, comparable, parts = [], changed = []} = result;
  const detail = element("section", "ed-notebook-comparison",
    element("h2", "", "两种完整读法"),
    element("div", "ed-comparison-columns", readingColumn(before, "对照读法", read),
      readingColumn(after, "当前读法", read)));
  if (changed.length) detail.append(element("p", "ed-caption", "成稿有变化的地方 · " + changed.join("、")));
  if (result.readings?.length) {
    for (const reading of result.readings) renderResearch(detail,reading,{folio,inspect,read,current:reading.edition});
  } else if (comparable) detail.append(element("p","ed-caption",
    "下方按相同内容、标题或引文对齐。两份成稿之间还没有保存的模型比较，措辞和画面差别本身不能说明观点改变。"));
  if (comparable === false) detail.append(element("p", "ed-caption",
    "两份读法所据的档案不同。材料与步骤的对应需要重核。"));
  if (materials.unknownBefore || materials.unknownAfter) detail.append(element("p", "ed-caption",
    "当前档案无法定位的材料 · 对照读法 " + materials.unknownBefore + " 段，当前读法 " + materials.unknownAfter + " 段"));
  if (materials.added?.length || materials.removed?.length || materials.shared?.length) {
    detail.append(disclosure("两份读法怎样取材",
      ...[["本版新增", "added"], ["只见于对照版", "removed"], ["两版共用", "shared"]]
        .filter(([, key]) => materials[key]?.length)
        .map(([label, key]) => element("section", "ed-record",
          element("h3", "", label + " · " + materials[key].length + " 段"),
          cite(materials[key], folio, inspect)))));
  }
  if (parts.length) detail.append(disclosure("对照研读步骤",
    ...parts.map(part => element("article", "ed-record",
      element("div", "ed-actions",
        part.before ? link(part.before + " · " + part.beforeTitle, read(before.id, "p" + part.before)) : element("small", "", "对照版无对应步骤"),
        part.after ? link(part.after + " · " + part.afterTitle, read(after.id, "p" + part.after)) : element("small", "", "当前版无对应步骤")),
      part.changed?.length ? element("p", "ed-caption", "变动 · " + part.changed.join("、")) : null,
      part.moved ? element("p","ed-caption","这一段在全篇中的次序变了。") : null,
      cite(part.refs, folio, inspect)))));
  return detail;
}

function versionPicker(host, versions, options) {
  const {edition, read, compare, defaultAgainst, compareAgain} = options;
  const alternatives = versions.filter(version => version.id !== edition);
  if (!alternatives.length) return;
  const select = element("select", "");
  for (const version of alternatives) {
    const item = element("option", "", readingLabel(version));
    item.value = version.id;
    select.append(item);
  }
  if (alternatives.some(version => version.id === defaultAgainst)) select.value = defaultAgainst;
  const output = element("div", "");
  const status = element("p", "ed-caption");
  status.setAttribute("role", "status");
  let sequence = 0;
  async function showComparison() {
    const request = ++sequence;
    const against = select.value;
    status.textContent = "正在读取两份作品版本…";
    output.replaceChildren();
    try {
      const result = await compare(against);
      if (sequence !== request) return;
      status.textContent = "";
      output.append(renderComparison(result, options));
      if (compareAgain && !alternatives.find(version => version.id === against)?.stale) {
        output.append(action("结合两种读法重读全篇 ↗", () => compareAgain(against)));
      }
    } catch (error) {
      if (sequence === request) status.textContent = error.message;
    }
  }
  host.append(element("section", "ed-notebook-versions",
    element("h2", "", "对照读法"),
    element("div", "ed-actions",
      element("label", "ed-label", "选择同一部作品的另一版", select),
      action("查看变化", showComparison, "ed-button")),
    status, output,
    disclosure("直接打开其他读法", ...alternatives.map(version =>
      link(readingLabel(version), read(version.id), "ed-work")))));
  if (alternatives.some(version => version.id === defaultAgainst)) showComparison();
}

function compareLenses(host,{main,lenses,edition,read,studyLens}) {
  if(!main || !lenses?.length)return;
  const section=element("section","ed-notebook-versions",element("h2","","从两处回看同一部作品"));
  for (const [i,lens] of lenses.entries()){
    const column=(item,hash)=>element("article","ed-comparison-reading",
      link(item.title+" ↗",read(edition,hash)),element("p","ed-deck",item.question),
      element("p","ed-prose",item.returnTo));
    section.append(element("p","ed-prose",lens.relation),
      disclosure("并读两篇结尾",element("div","ed-comparison-columns",
        column(main,"home"),column(lens,"lens-"+i+"-0")),
        element("p","ed-prose",lens.disagreement)),
      element("p","ed-prose",lens.open),
      element("div","ed-actions",link("看图中的差别 ↗",read(edition,"lens-"+i+"-"+
        Math.max(0,lens.movements.findIndex(m=>m.visual.stage?.states?.length)))),
        action("结合这两种读法重读全篇 ↗",()=>studyLens(i))));
  }
  host.append(section);
}

export async function renderNotebook(host, options) {
  const {folio, load, personal, personalNotes, openReading, selectedKind = ""} = options;
  const root = element("section", "ed-notebook",
    element("header", "ed-title", element("div", "ed-kicker", folio.title),
      element("h1", "", "作品底稿"),
      element("p", "ed-deck", "从精读中留下的线索、问题和相互质疑的判断里，找到值得重新读全篇的一处。")),
    element("div", "ed-actions", link("返回全篇 ↗", openReading), action("打开我的思路 ↗", personalNotes)));
  const status = element("p", "ed-caption", "正在整理作品底稿…");
  status.setAttribute("role", "status");
  root.append(status);
  host.append(root);
  try {
    const {entries = [], versions = []} = await load();
    if (!root.isConnected) return;
    status.remove();
    const allVersions = new Map(personal.map(version => [version.id, version]));
    for (const version of versions) allVersions.set(version.id, version);
    compareLenses(root,options);
    versionPicker(root, [...allVersions.values()], options);
    const priority=["问题进展","研究理解","图中发现","分歧","附读待查","未用线索"];
    const rank=entry=>{
      const order=priority.indexOf(entry.kind);
      return order<0?100:(entry.locations?.some(l=>l.edition===options.edition)?0:10)+order;
    };
    entries.sort((a,b)=>rank(a)-rank(b));
    const kinds = [...new Set(entries.map(entry => entry.kind))];
    const origins = [...new Set(entries.map(entry => entry.origin).filter(Boolean))];
    const entryOptions = {...options, entriesById:new Map(entries.map(entry => [entry.id, entry])),
      sectionTitles:new Map(folio.sections.map(section => [section.id, section.title]))};
    const kind = element("select", "", element("option", "", "所有条目"));
    kind.options[0].value = "";
    for (const value of kinds) kind.append(element("option", "", value));
    if (kinds.includes(selectedKind)) kind.value = selectedKind;
    const origin = element("select", "", element("option", "", "所有来源"));
    origin.options[0].value = "";
    for (const value of origins) origin.append(element("option", "", value));
    const search = element("input", "");
    search.type = "search";
    search.placeholder = "搜标题、内容或出处";
    const results = element("div", "ed-notebook-results");
    const count = element("p", "ed-caption");
    count.setAttribute("role", "status");
    let limit = 30;
    const render = () => {
      const query = search.value.trim().toLowerCase();
      const matches = entries.filter(entry =>
        (!kind.value || entry.kind === kind.value) &&
        (!origin.value || entry.origin === origin.value) &&
        (!query || [entry.title, entry.text, entry.kind, entry.locator,
          ...(entry.refs || []).map(ref => folio.references[ref]?.locator)]
          .filter(Boolean).join(" ").toLowerCase().includes(query)));
      count.textContent = matches.length ? "显示 " + Math.min(limit, matches.length) + " 条，共 " + matches.length + " 条" : "没有符合条件的条目。";
      results.replaceChildren(...matches.slice(0, limit).map(entry => renderEntry(entry, entryOptions)),
        ...(matches.length > limit ? [action("再看 30 条", () => {
          const first = limit;
          limit += 30;
          render();
          const next = results.querySelectorAll("article.ed-notebook-entry")[first];
          if (next) {
            next.tabIndex = -1;
            next.focus();
          }
        })] : []));
    };
    const filter = () => {limit = 30; render();};
    kind.addEventListener("change", filter);
    origin.addEventListener("change", filter);
    search.addEventListener("input", filter);
    root.append(element("h2", "", "线索与判断"),
      element("div", "ed-notebook-filters", element("label", "ed-label", "类型", kind),
        element("label", "ed-label", "来源", origin), element("label", "ed-label", "查找", search)),
      count, results);
    render();
  } catch (error) {
    status.textContent = "暂时无法打开作品底稿。 " + error.message;
    if (!status.isConnected) root.append(status);
  }
}

function stepHash(step, claim) {
  return step ? "p" + step + (claim ? "-claim-" + claim : "") : "home";
}

export function renderResearch(host, research, {folio, inspect, read, current, part = null, openChanges} = {}) {
  if (!research) return;
  const findings = (research.findings || []).filter(entry => part === null || entry.parts?.includes(part));
  const issues = part === null ? (research.issues || []) : [];
  const reused = (research.reused || []).filter(entry => part === null || entry.step === part);
  if (!findings.length && !issues.length && !reused.length && (part !== null || !research.summary)) return;
  const section = element("section", "ed-research",
    element("h2", "", part === null ? "这次重读得到什么" : "这一步怎样改变"),
    part === null && research.summary ? element("p", "ed-prose", research.summary) : null);
  if (openChanges && part === null) section.append(action("对照完整读法 ↗", openChanges));
  if (part === null && research.observation) section.append(disclosure("从图上发现什么，又回书查了什么",
    element("p", "ed-prose", research.observation),
    ...(research.readings||[]).map(r=>element("article","ed-record",element("h3","",r.purpose),
      element("p","ed-prose",r.text),element("p","ed-prose",r.objection),cite(r.refs,folio,inspect))),
    element("p","ed-prose",research.reason),
    ...(research.decisions||[]).map(d=>element("p","ed-caption","第 "+d.step+" 步 · "+d.reason)),
    element("p","ed-caption",(research.visualReview==="raster"?"已附扉页实渲":"据扉页图注及局部图文")+
      " · 重读札记是模型的研究过程，读法比较另经复核。"),
    element("p","ed-caption",research.review?.note)));
  for (const item of findings) {
    const currentTargets = item.current?.length ? item.current : (item.parts || []).map(part => ({part}));
    section.append(element("article", "ed-notebook-entry",
      element("small", "", [item.kind,item.alignment,item.relation].filter(Boolean).join(" · ")),
      element("h3", "", item.title),
      element("p", "ed-prose", item.text), cite(item.refs, folio, inspect),
      element("div", "ed-actions", ...(item.previous || []).map(prior =>
        link(prior.part ? "参看此前第 " + prior.part + " 步" + (prior.claim ? "的判断 ↗" : " ↗") : "参看此前全篇 ↗",
          read(prior.edition, stepHash(prior.part, prior.claim)))),
      ...currentTargets.filter(target => part === null || target.part !== part || target.claim).map(target =>
        link(target.part?"看本版第 " + target.part + " 步" + (target.claim ? "的推理 ↗" : " ↗"):"看整篇 ↗",
          read(current, stepHash(target.part, target.claim)))))));
  }
  if (issues.length) section.append(disclosure("还要解决的问题",
    ...issues.map(issue => element("article", "ed-record",
      element("small", "", issue.status), element("h3", "", issue.question),
      element("p", "ed-prose", issue.resolution),
      issue.remaining ? element("p", "ed-caption", issue.remaining) : null,
      cite(issue.refs, folio, inspect)))));
  if (reused.length) section.append(disclosure("沿用的研读步骤", ...reused.map(item =>
    element("div", "ed-actions", link("原第 " + item.part + " 步 ↗", read(item.edition, "p" + item.part)),
      link("本版第 " + item.step + " 步 ↗", read(current, "p" + item.step))))));
  host.append(section);
}
