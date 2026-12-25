// Theater Hall (/studio home when no ?id= or ?concept=)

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

function anchor(label, href, cls = "ed-link") {
  const a = el("a", cls, label);
  a.href = href;
  return a;
}

function normalizeList(res, keys = ["verifiedInvitations", "candidates", "suggestions", "items", "matches", "results", "concepts"]) {
  if (Array.isArray(res)) return res;
  if (!res || typeof res !== "object") return [];
  const combined = [];
  const seen = new Set();
  for (const k of keys) {
    if (Array.isArray(res[k])) {
      for (const row of res[k]) {
        const dedupeKey = row?.id || row?.slug || `${row?.newWorkId || ""}:${row?.targetWorkId || row?.workId || ""}:${row?.title || ""}`;
        if (dedupeKey && seen.has(dedupeKey)) continue;
        if (dedupeKey) seen.add(dedupeKey);
        combined.push(k === "verifiedInvitations" ? { ...row, _verified: true } : row);
      }
    }
  }
  return combined;
}

export async function renderTheatreHome(
  host,
  {
    works = [],
    concepts = [],
    apiCall,
    onOpenWork,
    onOpenConcept,
    onJobStarted,
    onRefreshCorpus,
    tip,
  } = {},
) {
  const shell = el("div", "th-shell");

  // 1. Editorial welcome
  const hero = el(
    "header",
    "th-hero",
    el("div", "th-kicker", "Locus · 视觉研读剧场"),
    el("h1", "", "让作品自己展开全篇的形状"),
    el(
      "p",
      "th-lead",
      "交出一本已做完精读的书，或者只带一个跨书追问进来。先看清它的结构与张力，再随时沿原句、图版与材料边界慢慢推敲。",
    ),
  );

  // 2. Two primary entry cards
  // Card A: Hand over a work
  const workSelect = el("select");
  const refreshSelect = (list) => {
    workSelect.replaceChildren(
      ...(list.length
        ? list.map((w) => {
            const opt = el(
              "option",
              "",
              `${w.title}${w.creator ? " · " + w.creator : ""}${w.composed ? "（已有读法）" : "（待编创）"}`,
            );
            opt.value = w.id;
            return opt;
          })
        : [el("option", "", "尚未发现精读档案，请在下方关联或导入")]),
    );
    workSelect.disabled = !list.length;
  };
  refreshSelect(works);

  const workQuestion = el("textarea");
  workQuestion.placeholder = "可选：带一个你最关心的切入问题（留空则由编辑自行定题编创）";
  workQuestion.maxLength = 1600;
  const workError = el("p", "ed-error");

  const openOrComposeBtn = btn("打开或编创这部作品", async () => {
    const wid = workSelect.value;
    if (!wid) return;
    const w = works.find((x) => x.id === wid);
    const customQ = workQuestion.value.trim();
    if (w?.composed && !customQ) {
      onOpenWork?.(wid);
      return;
    }
    openOrComposeBtn.disabled = true;
    workError.textContent = "";
    try {
      const ed = await apiCall(`edition?${new URLSearchParams({ id: wid })}`);
      const payload = {
        id: wid,
        fingerprint: ed.book.fingerprint,
        ...(customQ ? { question: customQ, whole: Boolean(w?.composed) } : {}),
      };
      const job = await apiCall("compose", payload);
      onJobStarted?.({ ...job, wid, question: customQ || w?.title || "", input: payload, scope: "work" });
    } catch (e) {
      workError.textContent = e.message || "无法启动编创";
    } finally {
      openOrComposeBtn.disabled = false;
    }
  }, "th-btn-primary");

  const composeFreshBtn = btn("重新自主编创全篇", async () => {
    const wid = workSelect.value;
    if (!wid) return;
    composeFreshBtn.disabled = true;
    workError.textContent = "";
    try {
      const ed = await apiCall(`edition?${new URLSearchParams({ id: wid })}`);
      const customQ = workQuestion.value.trim();
      const payload = {
        id: wid,
        fingerprint: ed.book.fingerprint,
        ...(customQ ? { question: customQ, whole: Boolean(ed.edition) } : {}),
      };
      const job = await apiCall("compose", payload);
      onJobStarted?.({ ...job, wid, question: customQ || ed.book.title || "", input: payload, scope: "work" });
    } catch (e) {
      workError.textContent = e.message || "无法启动编创";
    } finally {
      composeFreshBtn.disabled = false;
    }
  }, "th-btn-secondary");

  function syncWorkButton() {
    const w = works.find((x) => x.id === workSelect.value);
    const hasQ = Boolean(workQuestion.value.trim());
    openOrComposeBtn.textContent = !w ? "选择作品" : w.composed && !hasQ ? "进入剧场阅读 →" : "开始自主编创 →";
    composeFreshBtn.hidden = !(w?.composed && !hasQ);
  }
  workSelect.addEventListener("change", syncWorkButton);
  workQuestion.addEventListener("input", syncWorkButton);
  syncWorkButton();

  // Link local project drawer
  const linkPath = el("input");
  linkPath.placeholder = "/Users/.../your-research-project";
  const linkStatus = el("p", "ed-caption");
  const linkBtn = btn("关联目录并扫描", async () => {
    const p = linkPath.value.trim();
    if (!p) {
      linkStatus.textContent = "请填写本地研究目录路径。";
      return;
    }
    linkBtn.disabled = true;
    linkStatus.textContent = "正在关联并扫描精读档案…";
    try {
      await apiCall("link", { path: p, initManifest: true });
      await apiCall("compile", {});
      const updated = await onRefreshCorpus?.();
      if (updated?.works) {
        works = updated.works;
        refreshSelect(works);
        syncWorkButton();
        renderWorksGallery();
      }
      linkStatus.textContent = "已关联目录并更新馆藏。";
      loadResonance();
    } catch (e) {
      linkStatus.textContent = e.message || "关联失败";
    } finally {
      linkBtn.disabled = false;
    }
  }, "th-btn-secondary");

  // Ingest markdown drawer
  const ingTitle = el("input");
  ingTitle.placeholder = "作品或材料标题";
  const ingCreator = el("input");
  ingCreator.placeholder = "作者（可选）";
  const ingText = el("textarea");
  ingText.placeholder = "粘贴 Markdown 或纯文本原文/笔记…";
  const ingStatus = el("p", "ed-caption");
  const ingBtn = btn("收入馆藏", async () => {
    if (!ingTitle.value.trim() || !ingText.value.trim()) {
      ingStatus.textContent = "请填写标题和文本内容。";
      return;
    }
    ingBtn.disabled = true;
    try {
      const created = await apiCall("ingest", {
        title: ingTitle.value.trim(),
        creator: ingCreator.value.trim(),
        markdown: ingText.value,
      });
      onOpenWork?.(created.id);
    } catch (e) {
      ingStatus.textContent = e.message || "导入失败";
      ingBtn.disabled = false;
    }
  }, "th-btn-secondary");

  const scanBtn = btn("重新扫描当前馆藏", async () => {
    scanBtn.disabled = true;
    try {
      await apiCall("compile", {});
      const updated = await onRefreshCorpus?.();
      if (updated?.works) {
        works = updated.works;
        refreshSelect(works);
        syncWorkButton();
        renderWorksGallery();
      }
      tip?.("已重新整理本地馆藏。");
    } catch (e) {
      tip?.(e.message || "扫描失败");
    } finally {
      scanBtn.disabled = false;
    }
  }, "ed-link");

  const workCard = el(
    "section",
    "th-entry-card",
    el("h2", "", "交给它一部作品"),
    el("p", "th-entry-desc", "选择馆藏中的一部精读档案，自主策划整篇叙事视角、入场全景与各节可交互图台。"),
    el("label", "th-field", el("span", "", "选择馆藏作品"), workSelect),
    el("label", "th-field", el("span", "", "切入问题（可选）"), workQuestion),
    workError,
    el("div", "th-entry-actions", openOrComposeBtn, composeFreshBtn),
    el(
      "div",
      "th-drawers",
      el(
        "details",
        "th-drawer",
        el("summary", "", "关联本机研究目录"),
        el("div", "th-drawer-body", el("label", "th-field", el("span", "", "目录路径"), linkPath), linkBtn, linkStatus),
      ),
      el(
        "details",
        "th-drawer",
        el("summary", "", "导入一段文本或笔记"),
        el(
          "div",
          "th-drawer-body",
          el("label", "th-field", el("span", "", "标题"), ingTitle),
          el("label", "th-field", el("span", "", "作者"), ingCreator),
          el("label", "th-field", el("span", "", "文本内容"), ingText),
          ingBtn,
          ingStatus,
        ),
      ),
      scanBtn,
    ),
  );

  // Card B: Start with a Concept
  const conceptPrompt = el("textarea");
  conceptPrompt.placeholder = "例如：礼仪声景（soundscape）如何在两部考古研究里改变边界？或写下一个核心概念与追问…";
  conceptPrompt.maxLength = 1600;
  const conceptError = el("p", "ed-error");
  const selectedConceptWorks = new Set(works.slice(0, 4).map((w) => w.id));

  const workFilterBox = el(
    "div",
    "th-work-pills",
    ...works.map((w) => {
      const cb = el("input");
      cb.type = "checkbox";
      cb.checked = selectedConceptWorks.has(w.id);
      cb.addEventListener("change", () => {
        if (cb.checked) selectedConceptWorks.add(w.id);
        else selectedConceptWorks.delete(w.id);
      });
      return el("label", "th-work-chip", cb, el("span", "", w.title));
    }),
  );

  const conceptGoBtn = btn("编创跨书概念剧场 →", async () => {
    const q = conceptPrompt.value.trim();
    if (!q) {
      conceptError.textContent = "请先写下一个概念或跨书追问。";
      conceptPrompt.focus();
      return;
    }
    conceptGoBtn.disabled = true;
    conceptError.textContent = "";
    try {
      const payload = {
        question: q,
        concept: q.split(/[？?。\n]/)[0].slice(0, 80),
        works: [...selectedConceptWorks],
      };
      const res = await apiCall("concept/compose", payload);
      if (res.job) {
        onJobStarted?.({
          ...res,
          wid: res.slug || payload.concept,
          question: q,
          input: payload,
          scope: "concept",
        });
      } else if (res.slug || res.id) {
        onOpenConcept?.(res.slug || res.id);
      }
    } catch (e) {
      conceptError.textContent = e.message || "无法启动概念编创";
    } finally {
      conceptGoBtn.disabled = false;
    }
  }, "th-btn-primary is-ember");

  const conceptCard = el(
    "section",
    "th-entry-card is-concept",
    el("h2", "", "带着一个 Concept 出发"),
    el("p", "th-entry-desc", "输入一个核心概念或问题，跨越多部作品追踪它的锚定、拆分、边界与重读变化，再带你回到第一本书重看原句。"),
    el("label", "th-field", el("span", "", "概念或跨书问题"), conceptPrompt),
    works.length
      ? el("details", "th-drawer", el("summary", "", "限定参考作品（默认全馆自动遴选）"), el("div", "th-drawer-body", workFilterBox))
      : null,
    conceptError,
    el("div", "th-entry-actions", conceptGoBtn),
  );

  // 3. Resonance Banner ("因新书而值得重开")
  const resonanceBox = el("section", "th-resonance");
  resonanceBox.hidden = true;

  async function loadResonance(triggerCheck = false) {
    try {
      const res = triggerCheck
        ? await apiCall("resonance/check", {})
        : await apiCall("resonance");
      if (triggerCheck && res?.job) {
        onJobStarted?.({ ...res, scope: "resonance", question: "跨书呼应深度核查" });
        return;
      }
      const items = normalizeList(res);
      if (!items.length && !triggerCheck) {
        resonanceBox.hidden = true;
        return;
      }
      resonanceBox.hidden = false;
      const checkBtn = btn("深度核查跨书呼应", () => {
        checkBtn.disabled = true;
        checkBtn.textContent = "正在核查…";
        loadResonance(true).finally(() => {
          checkBtn.disabled = false;
          checkBtn.textContent = "深度核查跨书呼应";
        });
      }, "th-btn-secondary");

      resonanceBox.replaceChildren(
        el(
          "div",
          "th-resonance-head",
          el("div", "", el("div", "th-kicker", "新旧作品相互照亮"), el("h2", "", "因新书而值得重开")),
          checkBtn,
        ),
        items.length
          ? el(
              "div",
              "th-resonance-list",
              ...items.map((item) => {
                const wid = item.workId || item.targetWorkId || item.targetWork || "";
                const targetUrl = wid
                  ? `/studio?${new URLSearchParams({ id: wid })}${item.part ? "#p" + item.part : ""}`
                  : item.concept
                    ? `/studio?${new URLSearchParams({ concept: item.concept })}`
                    : "/studio";
                const srcLabel = item.sparkedBy || item.sourceWork || item.newWorkTitle || item.newWorkId || "新入馆藏启发";
                return el(
                  "article",
                  "th-resonance-item",
                  el("small", "", `${item._verified ? "✓ 已深度核查 · " : ""}${srcLabel}`),
                  el("strong", "", item.title || item.targetWorkTitle || item.workTitle || wid || "值得重开的一处"),
                  item.reason || item.summary || item.detail ? el("p", "th-card-q", item.reason || item.summary || item.detail) : null,
                  anchor("前往这一处重读 →", targetUrl),
                );
              }),
            )
          : el("p", "ed-caption", "目前馆藏尚无新的跨书冲突或重开建议。"),
      );
    } catch {
      // Quietly hide if resonance endpoint has no findings yet
    }
  }

  // 4. Works Gallery & Concept Readings Gallery
  const worksSection = el("section");
  const worksGrid = el("div", "th-gallery");
  function renderWorksGallery() {
    worksSection.replaceChildren(
      el("div", "th-section-head", el("h2", "", "馆藏作品"), el("small", "", `共 ${works.length} 部`)),
      worksGrid,
    );
    worksGrid.replaceChildren(
      ...works.map((w) => {
        const card = el(
          "article",
          "th-card",
          el(
            "div",
            "",
            el(
              "div",
              "th-card-meta",
              el("span", "", [w.creator, w.year].filter(Boolean).join(" · ") || "馆藏档案"),
              el("span", "th-card-badge", w.composed ? "已有剧场读法" : `${w.counts?.sections || 0} 节档案`),
            ),
            el("h3", "", w.title),
            w.question || w.thesis ? el("p", "th-card-q", w.question || w.thesis) : null,
          ),
          el(
            "div",
            "th-card-foot",
            anchor(w.composed ? "进入剧场阅读 →" : "打开档案与编创 →", `/studio?${new URLSearchParams({ id: w.id })}`),
            w.domain ? el("small", "", w.domain) : null,
          ),
        );
        return card;
      }),
    );
  }
  renderWorksGallery();

  const conceptsSection = el("section");
  async function loadConcepts() {
    let list = Array.isArray(concepts) ? concepts : [];
    if (!list.length) {
      try {
        const res = await apiCall("concepts");
        list = normalizeList(res);
      } catch {
        list = [];
      }
    }
    if (!list.length) return;
    conceptsSection.replaceChildren(
      el("div", "th-section-head", el("h2", "", "跨书 Concept 研读"), el("small", "", `共 ${list.length} 篇`)),
      el(
        "div",
        "th-gallery",
        ...list.map((c) => {
          const slug = c.slug || c.id;
          return el(
            "article",
            "th-card",
            el(
              "div",
              "",
              el(
                "div",
                "th-card-meta",
                el("span", "", (c.works || []).join(" · ") || "跨书概念"),
                el("span", "th-card-badge", "Concept 剧场"),
              ),
              el("h3", "", c.title || slug),
              c.question ? el("p", "th-card-q", c.question) : null,
            ),
            el("div", "th-card-foot", anchor("打开概念剧场 →", `/studio?${new URLSearchParams({ concept: slug })}`)),
          );
        }),
      ),
    );
  }

  // 5. Quiet footer links
  const footerLinks = el(
    "nav",
    "th-footer-links",
    anchor("参考图鉴与旧版工具 ↗", "/studio/reference"),
    anchor("精选图读 ↗", "/atlas"),
    anchor("专题推理 ↗", "/inquiry"),
    anchor("原书档案浏览 ↗", "/works"),
    anchor("地标专题 ↗", "/"),
  );

  shell.append(hero, el("div", "th-entries", workCard, conceptCard), resonanceBox, worksSection, conceptsSection, footerLinks);
  host.replaceChildren(shell);

  loadResonance(false);
  loadConcepts();
  return shell;
}
