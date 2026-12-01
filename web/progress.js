function progressStore(key) {
  const prefix = key + "/";
  const written = new Map();
  const rowIds = new Set();

  function put(path, value) {
    const raw = JSON.stringify(value);
    if (written.get(path) !== raw) {
      localStorage.setItem(path, raw);
      written.set(path, raw);
    }
  }

  function writeRow(row) {
    if (rowIds.has(row.id)) return;
    localStorage.setItem(prefix + "event/" + row.id, JSON.stringify(row));
    rowIds.add(row.id);
  }

  function accept(state, path, raw, editing = "") {
    if (!path?.startsWith(prefix) || raw === null) return;
    const tail = path.slice(prefix.length), value = JSON.parse(raw);
    if (tail.startsWith("event/")) {
      if (value?.id && !rowIds.has(value.id)) {
        state.events.push(value);
        rowIds.add(value.id);
      }
      return;
    }
    if (tail.startsWith("station/")) {
      const id = tail.slice(8);
      if (id === state.active && ["prediction", "recall"].includes(editing)) return;
      state.records[id] = value;
    } else if (tail.startsWith("pair/")) {
      if (editing === "pair") return;
      state.pairs[tail.slice(5)] = value;
    } else if (tail === "walk") {
      if (editing === "walk") return;
      state.pathDraft = value;
    } else return;
    written.set(path, raw);
  }

  function read(blank) {
    const raw = localStorage.getItem(key);
    const saved = raw ? JSON.parse(raw) : blank;
    if (saved.schema !== 1 || saved.topic !== blank.topic || !Array.isArray(saved.events)) throw new Error("记录格式无法识别");
    const state = { ...blank, ...saved, records: Object.assign(Object.create(null), saved.records),
      pairs: Object.assign(Object.create(null), saved.pairs), events: [] };
    if (raw) written.set(key, raw);
    for (let i = 0; i < localStorage.length; i++) {
      const path = localStorage.key(i);
      if (path?.startsWith(prefix)) accept(state, path, localStorage.getItem(path));
    }
    for (const row of saved.events) {
      if (row?.id && !rowIds.has(row.id)) { writeRow(row); state.events.push(row); }
    }
    state.events.sort((a, b) => String(a.at).localeCompare(String(b.at)));
    return state;
  }

  function write(state, row) {
    if (row) writeRow(row);
    // Each submitted event has its own key. Drafts at different stations
    // also occupy different keys, so a second tab cannot erase that work.
    put(key, { schema: state.schema, topic: state.topic, context: state.context, route: state.route,
      active: state.active, seenRevision: state.seenRevision, mode: state.mode, events: [] });
    for (const [id, record] of Object.entries(state.records)) {
      if (record.visits || record.prediction || record.recallDraft || record.completed) put(prefix + "station/" + id, record);
    }
    put(prefix + "walk", state.pathDraft);
    for (const [id, draft] of Object.entries(state.pairs)) put(prefix + "pair/" + id, draft);
  }
  return { read, write, writeRow, accept };
}

export { progressStore };
