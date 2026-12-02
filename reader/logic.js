// Existence of a usable reason, under this reconstruction. Never a truth score.
export function model(answer) {
  const {sources, rules, claims} = answer;
  const nodes = new Map([...sources, ...rules, ...claims].map(n => [n.id, n]));
  const incoming = new Map(claims.map(n => [n.id, rules.filter(r => r.to === n.id)]));
  const parents = id => incoming.get(id)?.map(r => r.id) || nodes.get(id).from || [];
  const compiled = new Map();
  function visit(id) {
    if (compiled.has(id)) return;
    parents(id).forEach(visit);
    compiled.set(id, parents(id));
  }
  visit(answer.root); // The server has verified acyclicity and reachability.

  function run(off = new Set()) {
    const out = new Map();
    for (const [id, ids] of compiled) {
      let value;
      if (incoming.has(id)) {
        value = Math.max(...ids.map(p => out.get(p)));
        if (off.has(id)) value = Math.min(1, value);
      } else {
        value = off.has(id) ? 0 : Math.min(2, ...ids.map(p => out.get(p)));
      }
      out.set(id, value);
    }
    return out;
  }

  const bits = new Map(sources.map((s, i) => [s.id, 1 << i]));
  const decode = mask => sources.filter(s => bits.get(s.id) & mask).map(s => s.id);
  const minimal = masks => {
    // For <=12 sources a subset always has a smaller mask than its supersets.
    const kept = [];
    for (const mask of [...new Set(masks)].sort((a,b) => Number(a-b))) {
      if (!kept.some(k => (mask & k) === k)) kept.push(mask);
    }
    return kept;
  };
  function sets(focus, off = new Set()) {
    const memo = new Map();
    function supports(id) {
      if (off.has(id)) return [];
      if (bits.has(id)) return [bits.get(id)];
      if (!memo.has(id)) {
        const rows = compiled.get(id).map(supports);
        const ways = incoming.has(id) ? minimal(rows.flat()) :
          rows.reduce((prev, row) => minimal(prev.flatMap(a => row.map(b => a | b))), [0]);
        memo.set(id, ways);
      }
      return memo.get(id);
    }
    const ways = supports(focus);
    // To stop every remaining way, hit each of its minimal source sets at least once.
    let cuts = ways.length ? [0] : [];
    for (const way of ways) {
      const members = decode(way).map(id => bits.get(id));
      cuts = minimal(cuts.flatMap(mask => mask & way ? [mask] : members.map(b => mask | b)));
    }
    const ordered = masks => masks.map(decode).sort((a,b) => a.length-b.length);
    return {supports:ordered(ways), cuts:ordered(cuts)};
  }

  function ancestors(id, found = new Set()) {
    if (!found.has(id)) {
      found.add(id);
      parents(id).forEach(p => ancestors(p, found));
    }
    return found;
  }

  // Work back from a blocked judgment. Each list names just the assumptions
  // that have to be undone together; shared premises count only once.
  function repairs(id, off) {
    const unavailable = [...off];
    const bits = new Map(unavailable.map((k,i)=>[k,1n << BigInt(i)]));
    const memo = new Map();
    function find(key) {
      if(memo.has(key))return memo.get(key);
      const own=bits.get(key)||0n;
      const rows=parents(key).map(find);
      const sets=incoming.has(key)?minimal(rows.flat().map(b=>b | own)):
        rows.reduce((prev,row)=>minimal(prev.flatMap(a=>row.map(b=>a | b))),[own]);
      memo.set(key,sets);
      return sets;
    }
    return find(id).filter(Boolean).map(mask=>unavailable.filter(k=>mask & bits.get(k)))
      .sort((a,b)=>a.length-b.length);
  }
  return {nodes, incoming, parents, ancestors, run, sets, repairs};
}
