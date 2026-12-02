// Run with node bench/round6/check.mjs. Checks each published reconstruction.
import assert from "node:assert/strict";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { model } from "../../reader/logic.js";

const graphDirectory = new URL("../../atlas/reasons/", import.meta.url);
const diagramDirectory = new URL("../../atlas/diagrams/", import.meta.url);
const read = path => JSON.parse(readFileSync(path, "utf8"));
const ids = entries => entries.map(entry => entry.id);

function structuralConditions(answer) {
  const targets = [...new Set(answer.challenges.map(challenge => challenge.target))];
  const conditions = [[], ...ids(answer.rules).map(id => [id]), ...ids(answer.claims).map(id => [id])];
  for (let mask = 1; mask < 2 ** targets.length; mask++) {
    const selected = targets.filter((_, index) => mask & (1 << index));
    if (selected.length > 1) conditions.push(selected);
  }
  return conditions;
}

// Compute existence of a derivation by saturation, independent of graph traversal or
// numeric propagation. The two runs ask whether disputed claims can be used at all.
function closure(answer, active, off, allowDispute) {
  const known = new Set(active);
  for (;;) {
    const before = known.size;
    for (const rule of answer.rules) {
      if (off.has(rule.id) || !rule.from.every(id => known.has(id))) continue;
      known.add(rule.id);
      if (allowDispute || !off.has(rule.to)) known.add(rule.to);
    }
    if (known.size === before) return known;
  }
}

function compareSets(result, expected, sourceBits, context) {
  const normalize = list => list.map(set => {
    let bits = 0;
    for (const id of set) {
      const bit = sourceBits.get(id);
      assert(bit, context + " includes a value that is not a source");
      assert(!(bits & bit), context + " repeats a source");
      bits |= bit;
    }
    return bits;
  }).sort((a, b) => a - b);
  assert.deepEqual(normalize(result.supports), expected.supports, context + " supports");
  assert.deepEqual(normalize(result.cuts), expected.cuts, context + " cuts");
}

// With challenges fixed, using more sources never removes an undisputed derivation.
// A minimum needs all of its one-source deletions to fail. A failing set is maximal
// within the active sources if every possible restoration would give it a derivation.
function oracleForSets(table, index, full) {
  const minimum = [];
  const failingRestorations = new Uint16Array(full + 1);
  for (let active = 0; active <= full; active++) {
    if (table[active][index] === 2) {
      let hasSupportedDeletion = false;
      for (let bits = active; bits; bits &= bits - 1) {
        const bit = bits & -bits;
        if (table[active ^ bit][index] === 2) {
          hasSupportedDeletion = true;
          break;
        }
      }
      if (!hasSupportedDeletion) minimum.push(active);
    } else {
      for (let bits = full ^ active; bits; bits &= bits - 1) {
        const bit = bits & -bits;
        if (table[active | bit][index] < 2) failingRestorations[active] |= bit;
      }
    }
  }
  return active => {
    if (table[active][index] < 2) return { supports: [], cuts: [] };
    const supports = minimum.filter(mask => (mask & active) === mask);
    const cuts = [];
    for (let remaining = active; ; remaining = (remaining - 1) & active) {
      if (table[remaining][index] < 2 && !(failingRestorations[remaining] & active)) {
        cuts.push(active ^ remaining);
      }
      if (!remaining) break;
    }
    cuts.sort((a, b) => a - b);
    return { supports, cuts };
  };
}

function oldViews(filename, selection) {
  const file = new URL(filename, diagramDirectory);
  if (!existsSync(file)) return null;
  const previous = read(file);
  if (JSON.stringify(selection.pages) !== JSON.stringify(previous.selection.pages)) return null;
  const shown = previous.answer.columns.flatMap(column => ids(column.nodes));
  const narrow = previous.answer.probe?.keep ?? shown;
  return {
    views: narrow.length < shown.length ? 2 : 1,
    activeCardsInCompleteView: shown.length,
    activeCardsInNarrowView: narrow.length,
    recomputesClaims: false,
  };
}

function check(filename) {
  const { answer, work, selection } = read(new URL(filename, graphDirectory));
  const logic = model(answer);
  const sources = ids(answer.sources);
  const claims = ids(answer.claims);
  const nodes = [...sources, ...ids(answer.rules), ...claims];
  const sourceBits = new Map(sources.map((id, index) => [id, 1 << index]));
  const full = 2 ** sources.length - 1;
  const rootIndex = nodes.indexOf(answer.root);
  const conditions = structuralConditions(answer);
  // For mixed interventions, enumerate every restoration and compare the
  // minimal successful ones with the backwards calculation.
  for (let i=0;i<sources.length;i++) {
    const pool = [...new Set([sources[i],sources[(i+1)%sources.length],
      ...answer.challenges.map(c=>c.target)])];
    const solved = [];
    for(let mask=0;mask<2**pool.length;mask++){
      const off = new Set(pool.filter((_,j)=>!(mask & 1<<j)));
      const derivable = closure(answer,sources.filter(k=>!off.has(k)),off,false);
      if(derivable.has(answer.root)) solved.push(mask);
    }
    const expected = solved.filter(m=>m && !solved.some(n=>n!==m && (m&n)===n));
    const got = logic.repairs(answer.root,new Set(pool)).map(list=>
      list.reduce((n,k)=>n | 1<<pool.indexOf(k),0)).sort((a,b)=>a-b);
    assert.deepEqual(got,expected,filename+" repairs "+pool.join(","));
  }
  const profiles = new Set();
  const sourceOnlyProfiles = new Set();
  const rootStatus = [0, 0, 0];
  const sourceOnlyRootStatus = [0, 0, 0];
  let stateChecks = 0;
  let sourceSetChecks = 0;
  let complete;

  for (const paused of conditions) {
    const offStructural = new Set(paused);
    const table = [];
    for (let active = 0; active <= full; active++) {
      const available = sources.filter(id => sourceBits.get(id) & active);
      const withheld = sources.filter(id => !(sourceBits.get(id) & active));
      const off = new Set([...offStructural, ...withheld]);
      const possible = closure(answer, available, offStructural, true);
      const proved = closure(answer, available, offStructural, false);
      const expected = Uint8Array.from(nodes, id => proved.has(id) ? 2 : possible.has(id) ? 1 : 0);
      const result = logic.run(off);
      const context = filename + " paused " + JSON.stringify([...off]);

      assert.equal(result.size, nodes.length, context + " state count");
      for (const [i, id] of nodes.entries()) {
        assert.equal(result.get(id), expected[i], context + " node " + id);
      }
      table.push(expected);
      const key = expected.slice(-claims.length).join("");
      profiles.add(key);
      rootStatus[expected[rootIndex]]++;
      if (!paused.length) {
        sourceOnlyProfiles.add(key);
        sourceOnlyRootStatus[expected[rootIndex]]++;
      }
      stateChecks++;
    }

    for (const [index, id] of nodes.entries()) {
      const expectedSets = oracleForSets(table, index, full);
      for (let active = 0; active <= full; active++) {
        const withheld = sources.filter(id => !(sourceBits.get(id) & active));
        const off = new Set([...offStructural, ...withheld]);
        const actual = logic.sets(id, off);
        compareSets(actual, expectedSets(active), sourceBits, filename + " focus " + id + " paused " + JSON.stringify([...off]));
        sourceSetChecks++;
      }
      if (!paused.length && id === answer.root) complete = logic.sets(id);
    }
  }
  return {
    case: filename.replace(/\.json$/, ""),
    work,
    samePagesBaseline: oldViews(filename, selection),
    availableSources: sources.length,
    claims: claims.length,
    individualSourceCombinations: full + 1,
    conditionsWithFixedChallenges: conditions.length,
    stateChecks,
    sourceSetChecks,
    distinctClaimStates: profiles.size,
    distinctClaimStatesWithSourceChangesAlone: sourceOnlyProfiles.size,
    totalRootStates: { missing: rootStatus[0], challenged: rootStatus[1], available: rootStatus[2] },
    rootStatesWithSourceChangesAlone: {
      missing: sourceOnlyRootStatus[0],
      challenged: sourceOnlyRootStatus[1],
      available: sourceOnlyRootStatus[2],
    },
    complete,
  };
}

const files = readdirSync(graphDirectory).filter(file => file.endsWith(".json")).sort();
assert(files.length, "No published reconstructions");
console.log(JSON.stringify(files.map(check), null, 2));
