// Reuse the learner's search index. Only return evidence from the selected release.
import { readFileSync } from "node:fs";
import { makeCatalog } from "../reader/bridge.js";

const [input, limit] = process.argv.slice(2);
const query = input.trim();
const topic = JSON.parse(readFileSync(0, "utf8"));
const catalog = makeCatalog(topic, null, [], false);
const exact = catalog.places.find(p => [p.id, p.landmark, p.title].includes(query));
const normalized = query.normalize("NFKC").toLowerCase();
const common = new Set(["如何","判断","什么","是否","需要","为何","哪个","一个","哪些","怎样","说明","这种","认为","可以","能否","材料","何种"]);
const stopEnglish = new Set(["the","and","are","from","that","what","which","how","have","with","can","does","was","who","why","could","would","this","there"]);
const named = (normalized.match(/[a-z][a-z0-9-]{2,}/g) || []).filter(w => !stopEnglish.has(w));
const chinese = [];
for (const match of normalized.matchAll(/[\p{Script=Han}]+/gu)) {
  const span = match[0];
  for (let i = 0; i + 1 < span.length; i++) {
    const pair = span.slice(i, i + 2);
    if (!common.has(pair) && !/[的了吗呢]/.test(pair)) {
      chinese.push({pair, at: match.index + i});
    }
  }
}

function supported(doc) {
  const text = doc.heading + " " + doc.body;
  if (text.includes(normalized) || named.some(word => text.includes(word))) return true;
  // For free-form Chinese questions, two overlapping bigrams can be the same incidental phrase.
  let first;
  for (const item of chinese) {
    if (!text.includes(item.pair)) continue;
    if (!first) first = item;
    else if (item.at >= first.at + 2 && item.pair !== first.pair) return true;
  }
  return false;
}

const choices = new Map();
if (exact) choices.set(exact.id, {place: exact, match: exact.id});
for (const doc of catalog.search(query).filter(supported)) {
  const owners = doc.type === "place" ? [catalog.placesById.get(doc.id)] :
    catalog.places.filter(place => place.evidence.includes(doc.id));
  if (doc.owner) owners.sort((a, b) => Number(b.id === doc.owner) - Number(a.id === doc.owner));
  for (const place of owners) {
    if (!choices.has(place.id)) choices.set(place.id, {place, match: doc.id});
  }
  if (choices.size >= Number(limit)) break;
}
const selected = [...choices.values()].slice(0, Number(limit));
const included = new Set(selected.map(({place}) => place.id));
const wanted = new Set();
// Follow declared premises even if the search limit selected a single conclusion.
const premises = [];
for (const id of included) {
  const p = catalog.placesById.get(id);
  for (const edge of p.reasoning?.requires || []) {
    if (!included.has(edge.id)) {
      included.add(edge.id);
      premises.push({place:catalog.placesById.get(edge.id),match:id});
    }
  }
}
for (const {place} of [...selected, ...premises]) {
  for (const id of place.evidence) {
    for (const parent of catalog.ancestors(id)) wanted.add(parent);
  }
}
const evidence = topic.evidence.filter(e => wanted.has(e.id));
const sources = new Set(evidence.map(e => e.source));
const excerpt = ({place, match}) => ({
  id: place.id, title: place.title, match, question: place.question,
  explanation: place.explanation, conditions: place.conditions,
  alternative: place.alternative, update: place.update, evidence: place.evidence,
  reasoning: place.reasoning, comparison: place.comparison
});
const places = selected.map(excerpt);
console.log(JSON.stringify({
  query, release: topic.release, status: places.length ? "candidates" : "no_match",
  places, premises: premises.map(excerpt), evidence, sources: topic.sources.filter(s => sources.has(s.id))
}, null, 2));
