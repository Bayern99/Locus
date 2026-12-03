/*
 * Run from memory-palace with an available Argdown Core and TSX:
 *   tsx bench/studio/legacy-argdown.mts /path/to/argdown-core/src/index.ts
 * Also accepts the built index.js from an installed @argdown/core.
 */
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {resolve} from "node:path";
import {fileURLToPath, pathToFileURL} from "node:url";

const core = process.argv[2];
if (!core) throw Error("Pass an Argdown Core entry file.");
const {ArgdownApplication, ParserPlugin, DataPlugin, ModelPlugin} = await import(pathToFileURL(resolve(core)).href);
const studio = new URL("../../reader/studio-logic.js", import.meta.url);
const {compileModel} = await import(studio.href);
const script = fileURLToPath(new URL("legacy-check.py", import.meta.url));
const records = JSON.parse(execFileSync("python3", ["-B", script, "--json"], {encoding: "utf8", maxBuffer: 20 * 1024 * 1024}));
const app = new ArgdownApplication();
app.addPlugin(new ParserPlugin(), "parse-input");
app.addPlugin(new DataPlugin(), "build-model");
app.addPlugin(new ModelPlugin(), "build-model");

const norm = (str: string) => str.replace(/\s+/g, " ").trim();
for (const {id, text, graph, expected} of records) {
  const result = app.run({input: text, process: ["parse-input", "build-model"]});
  assert.deepEqual(result.parserErrors, [], id);
  assert.deepEqual(result.lexerErrors, [], id);
  assert.deepEqual(Object.keys(result.arguments || {}).sort(), graph.rules.map(r => r.id).sort(), id);
  assert.deepEqual(Object.keys(result.statements || {}).sort(),
    [...graph.sources, ...graph.claims, ...graph.challenges].map(n => n.id).sort(), id);
  for (const claim of [...graph.sources, ...graph.claims, ...graph.challenges]) {
    const actual = result.statements[claim.id];
    if (claim.refs?.length) assert.deepEqual(actual.data.refs, claim.refs, claim.id);
  }
  for (const rule of graph.rules) {
    const reconstructed = result.arguments[rule.id].pcs;
    assert.deepEqual(reconstructed.map(s => s.title), [...rule.from, rule.to], rule.id);
    assert.equal(norm(reconstructed.at(-1).inference.inferenceRules.join(" ")), norm(rule.warrant), rule.id);
  }
  for (const challenge of graph.challenges) {
    const matches = result.relations.filter(relation => relation.from.title === challenge.id);
    assert.equal(matches.length, 1, challenge.id);
    const rule = result.arguments[challenge.target];
    if (rule) {
      assert.equal(matches[0].relationType, "undercut", challenge.id);
      assert.equal(matches[0].to, rule.pcs.at(-1).inference, challenge.id);
    } else {
      assert.equal(matches[0].relationType, "contrary", challenge.id);
      assert.equal(matches[0].to.title, challenge.target, challenge.id);
    }
  }

  const model = compileModel(graph);
  for (const [off, states, sets] of expected || []) {
    assert.deepEqual(Object.fromEntries(model.run(new Set(off))), states, id);
    assert.deepEqual(model.sets(graph.root, new Set(off)), sets, id);
  }
  console.log(id + " · verified Argdown model" + (expected ? " and " + expected.length + " browser evaluator cases" : ""));
}
