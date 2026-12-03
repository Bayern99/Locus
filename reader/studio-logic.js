// Client-side evaluation for validated Argdown graphs.
export const STATUS_LABEL = ["缺理由", "有争议", "有理由"];

export function compileModel(graph) {
  const sources = graph.sources || [];
  const rules = graph.rules || [];
  const claims = graph.claims || [];
  const nodes = new Map([...sources, ...rules, ...claims].map(n => [n.id, n]));
  if (nodes.size !== sources.length + rules.length + claims.length) throw Error("推演编号须唯一");
  const incoming = new Map(claims.map(n => [n.id, []]));
  const statements = new Set([...sources, ...claims].map(n => n.id));
  const byRule = new Map(rules.map(r => [r.id, r]));
  for (const rule of rules) {
    const premises = rule.from;
    if (!incoming.has(rule.to) || !premises.length || new Set(premises).size !== premises.length
        || premises.some(id => !statements.has(id))) throw Error(`推法缺少有效前提或结论 ${rule.id}`);
    incoming.get(rule.to).push(rule);
  }
  const parents = id => incoming.get(id)?.map(r => r.id) || byRule.get(id)?.from || [];
  const compiled = new Map();

  function visit(id, stack = new Set()) {
    if (compiled.has(id)) return;
    if (stack.has(id)) throw Error(`检测到循环推理 ${id}`);
    stack.add(id);
    parents(id).forEach(p => visit(p, stack));
    stack.delete(id);
    compiled.set(id, parents(id));
  }
  if (graph.root != null) {
    if (!incoming.has(graph.root)) throw Error("推演入口须是判断");
    visit(graph.root);
  }
  claims.forEach(c => visit(c.id));
  sources.forEach(s => visit(s.id));

  function run(off = new Set()) {
    const out = new Map();
    for (const [id, ids] of compiled) {
      let value;
      if (incoming.has(id)) {
        value = ids.length ? Math.max(...ids.map(p => out.get(p) ?? 0)) : 0;
        if (off.has(id)) value = Math.min(1, value);
      } else {
        value = off.has(id) ? 0 : (ids.length ? Math.min(2, ...ids.map(p => out.get(p) ?? 0)) : 2);
      }
      out.set(id, value);
    }
    return out;
  }

  const bits = new Map(sources.map((s, i) => [s.id, 1n << BigInt(i)]));
  const decode = mask => sources.filter(s => (bits.get(s.id) & mask) !== 0n).map(s => s.id);
  const minimal = masks => {
    const kept = [];
    for (const mask of [...new Set(masks)].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))) {
      if (!kept.some(k => (mask & k) === k)) kept.push(mask);
    }
    return kept;
  };

  function sets(focus, off = new Set()) {
    if (!compiled.has(focus)) return { supports: [], cuts: [] };
    const memo = new Map();
    function supports(id) {
      if (off.has(id)) return [];
      if (bits.has(id)) return [bits.get(id)];
      if (!memo.has(id)) {
        const pids = compiled.get(id) || [];
        const rows = pids.map(supports);
        const ways = incoming.has(id)
          ? minimal(rows.flat())
          : rows.reduce((prev, row) => minimal(prev.flatMap(a => row.map(b => a | b))), [0n]);
        memo.set(id, ways);
      }
      return memo.get(id);
    }
    const ways = supports(focus);
    let cuts = ways.length ? [0n] : [];
    for (const way of ways) {
      const members = decode(way).map(id => bits.get(id));
      cuts = minimal(cuts.flatMap(mask => (mask & way) !== 0n ? [mask] : members.map(b => mask | b)));
    }
    const ordered = masks => masks.map(decode).sort((a, b) => a.length - b.length);
    return { supports: ordered(ways), cuts: ordered(cuts) };
  }

  function ancestors(id, found = new Set()) {
    if (!found.has(id) && nodes.has(id)) {
      found.add(id);
      parents(id).forEach(p => ancestors(p, found));
    }
    return found;
  }

  function repairs(id, off) {
    if (!compiled.has(id)) return [];
    const unavailable = [...off];
    const uBits = new Map(unavailable.map((k, i) => [k, 1n << BigInt(i)]));
    const memo = new Map();
    function find(key) {
      if (memo.has(key)) return memo.get(key);
      const own = uBits.get(key) || 0n;
      const rows = (compiled.get(key) || []).map(find);
      const out = incoming.has(key)
        ? minimal(rows.flat().map(b => b | own))
        : rows.reduce((prev, row) => minimal(prev.flatMap(a => row.map(b => a | b))), [own]);
      memo.set(key, out);
      return out;
    }
    return find(id).filter(Boolean).map(mask => unavailable.filter(k => (mask & uBits.get(k)) !== 0n))
      .sort((a, b) => a.length - b.length);
  }

  return { nodes, incoming, parents, ancestors, run, sets, repairs };
}
