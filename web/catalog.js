function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function words(value) {
  if (Array.isArray(value)) return value.map(words).join("、");
  if (value && typeof value === "object") return Object.values(value).map(words).join(" · ");
  return String(value ?? "");
}

function safeUrl(value) {
  if (!value) return "";
  try {
    const url = new URL(value, window.location.href);
    return ["http:", "https:"].includes(url.protocol) ? url.href : "";
  } catch {
    return "";
  }
}

function pageRange(pages = []) {
  const ordered = [...new Set(pages.map(Number).filter(n => Number.isInteger(n) && n > 0))].sort((a, b) => a - b);
  const ranges = [];
  for (const n of ordered) {
    const last = ranges.at(-1);
    if (last && last[1] + 1 === n) last[1] = n;
    else ranges.push([n, n]);
  }
  return ranges.map(([a, b]) => a === b ? String(a) : `${a}–${b}`).join("、");
}

function folio(evidence) {
  const bits = [];
  if (evidence.pages?.length) bits.push(`PDF ${pageRange(evidence.pages)}`);
  if (evidence.printed) {
    const label = words(evidence.printed);
    bits.push(/^[\d\s,，、–—~～.\-]+$/.test(label) ? `印本 ${label}` : label);
  }
  return bits.join(" / ");
}

function author(source) {
  return words(source?.creator || source?.creators || source?.title || "来源");
}

function evidenceName(record, source) {
  return `${author(source)} · ${folio(record) || record.locator || record.id}`;
}

function matchingTerms(query) {
  const stop = new Set(["如何", "是否", "可以", "哪些", "什么", "怎么", "说明", "问题", "一个", "的是", "能够", "的证", "据是", "这个"]);
  const terms = new Set();
  const parts = query.match(/[a-z0-9]+|[\p{Script=Han}]+/gu) || [];
  for (const part of parts) {
    if (/^[a-z0-9]+$/.test(part)) {
      terms.add(part);
    } else {
      if (part.length <= 12) terms.add(part);
      for (let i = 0; i + 1 < part.length; i++) terms.add(part.slice(i, i + 2));
    }
  }
  return [...terms].filter(term => !stop.has(term));
}

function normalized(value) {
  return words(value).normalize("NFKC").toLowerCase().replace(/\s+/g, " ").trim();
}

function makeCatalog(topic, requestedIds, rememberedOrder, study) {
  const placesById = new Map(topic.places.map(p => [p.id, p]));
  const evidenceById = new Map(topic.evidence.map(item => [item.id, item]));
  const sources = new Map(topic.sources.map(s => [s.id, s]));
  const order = [...new Set([...rememberedOrder, ...placesById.keys()])].filter(id => placesById.has(id));
  const slots = new Map(order.map((id, index) => [id, index]));
  const places = order.filter(id => !requestedIds || requestedIds.has(id)).map(id => placesById.get(id));
  const placeIds = new Set(places.map(p => p.id));
  const evidenceIds = requestedIds
    ? new Set(places.flatMap(p => p.evidence || []))
    : new Set(evidenceById.keys());
  if (requestedIds) {
    // An unassigned source record (for example a shared excavation report) can
    // support this pack. Keep material assigned only to another station closed.
    const assigned = new Set(topic.places.flatMap(p => p.evidence || []));
    for (const id of evidenceIds) {
      for (const dep of evidenceById.get(id)?.dependsOn || []) {
        if (!assigned.has(dep)) evidenceIds.add(dep);
      }
    }
  }
  const evidence = [...evidenceIds].map(id => evidenceById.get(id)).filter(Boolean);
  const visibleSourceIds = new Set(evidence.map(e => e.source));
  const restricted = study || requestedIds !== null;

  function dependencies(item) {
    return (item.dependsOn || []).filter(id => evidenceIds.has(id)).map(id => evidenceById.get(id)).filter(Boolean);
  }

  function ancestors(id) {
    const result = new Set();
    const queue = [id];
    while (queue.length) {
      const next = queue.pop();
      if (result.has(next) || !evidenceIds.has(next)) continue;
      result.add(next);
      const record = evidenceById.get(next);
      if (record) queue.push(...dependencies(record).map(x => x.id));
    }
    return result;
  }

  function owner(id, prefer) {
    if (placeIds.has(prefer) && placesById.get(prefer).evidence.includes(id)) return placesById.get(prefer);
    return places.find(p => p.evidence.includes(id));
  }

  function links(item) {
    const input = [...(Array.isArray(item.links) ? item.links : [])];
    if (!restricted) {
      const url = item.url || sources.get(item.source)?.url;
      if (url && !input.some(link => safeUrl(link.url) === safeUrl(url))) {
        input.push({ label: "来源入口", url });
      }
    }
    return input.filter(link => safeUrl(link.url) && (!restricted || (link.study === true && link.kind === "page")));
  }

  const docs = [
    ...places.map(p => ({
      type: "place", id: p.id, title: `${p.landmark} · ${p.title}`, group: p.landmark,
      summary: p.question,
      terms: [p.question, p.prediction, p.explanation, p.conditions, p.alternative, p.update, p.recall,
        p.comparison?.caption, p.comparison?.headers, p.comparison?.rows]
    })),
    ...evidence.map(e => ({
      type: "evidence", id: e.id, title: evidenceName(e, sources.get(e.source)), group: owner(e.id)?.landmark || "来源核证",
      summary: e.locator || e.observation,
      terms: [e.kind, e.locator, e.observation, e.check, sources.get(e.source)?.title, e.pages, e.printed]
    }))
  ].map(doc => ({ ...doc, heading: normalized([doc.id, doc.title, doc.group]), body: normalized(doc.terms) }));

  function search(input) {
    const query = normalized(input);
    if (!query) return docs.filter(d => d.type === "place");
    const terms = matchingTerms(query);
    const ranked = [];
    for (const doc of docs) {
      let score = 0;
      if (doc.heading.includes(query)) score += 24;
      if (doc.body.includes(query)) score += 10;
      for (const term of terms) {
        if (doc.heading.includes(term)) score += 5;
        if (doc.body.includes(term)) score += 2;
      }
      if (score) ranked.push({ doc, score });
    }
    return ranked.sort((a, b) => b.score - a.score).map(x => x.doc);
  }

  return { order, slots, places, placeIds, placesById, evidence, evidenceIds, evidenceById, sources,
    visibleSourceIds, restricted, dependencies, ancestors, owner, links, search };
}

export { escapeHtml, words, safeUrl, pageRange, folio, author, evidenceName, makeCatalog };
