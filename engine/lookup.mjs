// Share the learner's actual retrieval index. No server or model is needed for a published topic.
import {readFileSync} from "node:fs";
import {makeCatalog} from "../web/catalog.js";

const [query,count]=process.argv.slice(2);
const topic=JSON.parse(readFileSync(0,"utf8"));
const catalog=makeCatalog(topic,null,[],false);
const exact=catalog.places.find(p=>[p.id,p.landmark,p.title].includes(query));
// A single incidental pair of Chinese characters can match a long unrelated question.
const normalized=query.normalize("NFKC").toLowerCase().trim();
const common=new Set(["如何","判断","什么","是否","需要","为何","哪个","一个","哪些","怎样","说明","这种","认为","可以","能否","材料","何种"]);
const chinese=new Set();
for(const [span] of normalized.matchAll(/[\p{Script=Han}]+/gu)){
  for(let i=0;i+1<span.length;i++){
    const pair=span.slice(i,i+2);
    if(!common.has(pair) && !/[的了吗呢]/.test(pair))chinese.add(pair);
  }
}
const english=normalized.match(/[a-z][a-z0-9-]{2,}/g)||[];
const stopEnglish=new Set(["the","and","are","from","that","what","which","how","have","with","can","does","was","who","why","could","would","this","there"]);
function supported(doc){
  const text=doc.heading+" "+doc.body;
  if(text.includes(normalized))return true;
  if(english.some(word=>!stopEnglish.has(word)&&text.includes(word)))return true;
  let count=0;
  for(const pair of chinese)if(text.includes(pair)&&++count>=2)return true;
  return false;
}
const matches=catalog.search(query).filter(supported);
const choices=new Map();
if(exact)choices.set(exact.id,{place:exact,match:exact.id});
for(const match of matches){
  const owners=match.type==="place"?[catalog.placesById.get(match.id)]:
    catalog.places.filter(place=>place.evidence.includes(match.id));
  for(const place of owners)if(!choices.has(place.id))choices.set(place.id,{place,match:match.id});
  if(choices.size>=Number(count))break;
}
const selected=[...choices.values()].slice(0,Number(count));
const wanted=new Set();
for(const {place} of selected)for(const id of place.evidence)for(const ancestor of catalog.ancestors(id))wanted.add(ancestor);
const evidence=topic.evidence.filter(e=>wanted.has(e.id));
const sourceIds=new Set(evidence.map(e=>e.source));
console.log(JSON.stringify({query,release:topic.release,status:selected.length?"candidates":"no_match",
  places:selected.map(({place,match})=>({id:place.id,title:place.title,match,question:place.question,
    explanation:place.explanation,conditions:place.conditions,alternative:place.alternative,update:place.update,
    evidence:place.evidence})),evidence,sources:topic.sources.filter(s=>sourceIds.has(s.id))},null,2));
