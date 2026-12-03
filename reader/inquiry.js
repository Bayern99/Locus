import {journal} from "./journal.js";
import {escapeHtml as h} from "/web/catalog.js";

const $=s=>document.querySelector(s);
const query=new URLSearchParams(location.search);
const params=x=>new URLSearchParams(x).toString();
const notify=text=>{$("#status").textContent=text};
const stepsLabel="沿着推导读";
const names={read:stepsLabel,compare:"对读材料",probe:"改变条件",apply:"换个案例",notes:"我的判断"};
const titles={prior:"已有认识",reason:"推导",premise:"必要前提",gain:"多解释的一步",
  alternative:"另一种解释",prediction:"可检验的预期",test:"检验办法",disconfirm:"什么会推翻它",
  reread:"回到原材料",next:"进一步追问"};
let row,d,j,view,stepId,probe,trialOpened,feedbackOpened,pair,prepared,continuing=false;
let excluded=new Set();
const scrolls=new Map();
const sources=new Map(), steps=new Map(), authors=new Map();
const paragraphs=lines=>lines.map(x=>`<p>${h(x)}</p>`).join("");
const name=s=>authors.get(s.book) || s.book;
const short=s=>name(s)+" · "+s.page+
  (d.sources.some(t=>t.id!==s.id&&t.book===s.book&&t.page===s.page)?" · "+s.title:"");
const folio=s=>name(s)+" · PDF "+s.page;
const work=(s,doc)=>"/works?"+params({book:s.book,...(doc || {page:s.page,quote:s.quote})});
const originals=s=>`<a data-work href="${h(work(s))}">原文与页图 ↗</a>`;
const refBtn=ref=>`<button class="citation" data-ref="${ref}" title="${h(sources.get(ref).title)}">${h(short(sources.get(ref)))}</button>`;
const refs=keys=>`<div class="refs">${keys.map(refBtn).join("")}</div>`;
const ordinal=id=>[...steps.keys()].indexOf(id)+1;
const go=(key,text)=>`<button class="forward" data-view="${key}">${h(text||names[key])} →</button>`;
const problem=s=>`<button class="link" data-note="${s.id}">质疑或补充这一步</button>`;
const stale=()=>Object.keys(row.changed).length!==0;
const workVersion=()=>"/inquiry?"+params({id:d.id,rev:row.previous});
const stored=(type,key)=>j.draft(type+"/"+key)||"";
async function api(path,body) {
  const opts=body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{};
  const r=await fetch("/api/"+path,opts);
  if (!r.ok) throw Error(await r.text());
  return r.json();
}
function noteLabel(link) {
  const doc=link.doc;
  const short=doc.split("/").pop().match(/^ch(\d+)(?:-s(\d+))?/);
  if (short) return `第 ${+short[1]} 章${short[2]?" · 精读单元 "+(+short[2]):"综合"}`;
  return ({"argument-map.md":"全篇论证","synthesis.md":"全篇综合","contradictions.md":"争议记录"})[doc]||doc;
}
function evidence(s, compact=false) {
  const content=`<p class="label">${h(folio(s))}</p>${s.title?'<h3>'+h(s.title)+'</h3>':''}
    <p>${h(s.reading)}</p>${s.context?'<p class="muted">'+h(s.context)+'</p>':''}
    <blockquote lang="en">${h(s.quote)}</blockquote><div class="refs">${originals(s)}
    ${(s.notes||[]).map(l=>`<a data-work href="${h(work(s,l))}">${h(noteLabel(l))} ↗</a>`).join("")}</div>`;
  if (compact) return content;
  const uses=d.steps.filter(x=>x.refs.includes(s.id));
  const edits=d.reread.filter(x=>x.ref===s.id);
  return content+`<h4>这条材料参与的推导</h4>${uses.map(t=>
    `<p><button class="link" data-step="${t.id}">${ordinal(t.id)}　${h(t.title)} →</button></p>`).join("")}
    ${edits.map(x=>'<p>'+h(x.now)+'</p>').join("")}
    ${feedbackOpened?paragraphs((d.trial?.adjustments||[]).filter(x=>x.ref===s.id).map(x=>"检验后提出　"+x.effect)):""}
    ${annotations(x=>x.refs?.includes(s.id))}`;
}
function annotations(filter) {
  const latest=new Map();
  for(const e of j.entries('review')) latest.set(e.parent,e);
  return [...latest.values()].filter(filter).map(e=>`<p class="personal"><b>我的核查 · ${h(e.decision)}</b><br>${h(e.note)}</p>`).join("");
}
function method() {
  return `<ol class="method">${d.method.map(x=>'<li>'+h(x)+'</li>').join("")}</ol>`;
}
function read() {
  return `<section class="intro">${paragraphs(d.summary)}</section>
   <section><h2>认识怎样改变</h2><ol class="sequence">${d.steps.map((s,i)=>
    `<li id="step-${s.id}"><span class="number">${String(i+1).padStart(2,"0")}</span>
     <h3>${h(s.title)}</h3>
     ${s.parents.length?'<div class="parents">用到 '+s.parents.map(id=>`<button class="link" data-step="${id}">第 ${ordinal(id)} 步</button>`).join("、")+'</div>':''}
     <p class="muted"><b>已有认识</b>　${h(s.prior)}</p><p>${h(s.reason)}</p>
     <p class="gain">${h(s.gain)}</p><p><b>成立条件</b>　${h(s.condition)}</p>
     ${refs(s.refs)}${exercise(s.id)}
     ${feedbackOpened?adjustments(s.id):""}${annotations(x=>x.step===s.id)}${problem(s)}
     </li>`).join("")}</ol></section>
   <section><h2>回到原文，哪些地方要重读</h2>${d.reread.map(r=>
    `<div class="reread">${refBtn(r.ref)}<p class="muted">${h(r.old)}</p><p>${h(r.now)}</p></div>`).join("")}</section>
   <section><h2>哪些方法可以带走</h2>${method()}<p class="muted">${h(d.limits)}</p>${trialLink()}</section>
   <section><h2>下一步想查什么</h2><p>${h(d.followup||d.question)}</p>${go('probe',"改一个条件试试")}</section>`;
}
function trialLink() {
  if(!d.trial) return '<p class="muted">这一版还没有独立案例的检验结果。</p>';
  return (feedbackOpened?'<p>'+h(d.trial.revise)+'</p>':'<p>还有一项用新案例作的检验。可以先作预测，再看它怎样改变这里的读法。</p>')+
    go('apply',trialOpened?'重看检验':'试一试');
}
function adjustments(id) {
  return (d.trial?.adjustments||[]).filter(x=>x.step===id).map(x=>
    `<p class="reflection"><b>检验后提出 · 待再验</b>　${h(x.effect)} ${refBtn(x.ref)}</p>`).join("");
}
function compare() {
  const cols=pair.map((ref,i)=>{
    const s=sources.get(ref);
    return `<article><label>${i?"第二":"第一"}份材料
     <select data-pair="${i}">${d.sources.map(x=>`<option value="${x.id}" ${ref===x.id?"selected":""}>${h(folio(x)+"　"+x.title)}</option>`).join("")}</select></label>
     ${evidence(s,true)}</article>`;
  });
  const relevant=d.steps.filter(s=>s.refs.some(id=>pair.includes(id)));
  function needs(id, seen=new Set()){
    if(seen.has(id))return seen;
    seen.add(id);
    steps.get(id).parents.forEach(k=>needs(k,seen));
    return seen;
  }
  const paths=pair.map(ref=>new Set(relevant.filter(s=>s.refs.includes(ref)).flatMap(s=>[...needs(s.id)])));
  const common=d.steps.filter(s=>paths.every(ids=>ids.has(s.id)));
  const dependencies=common.map(s=>{
    const both=pair.every(k=>s.refs.includes(k));
    return `<p><button class="link" data-step="${s.id}">第 ${ordinal(s.id)} 步 ↗</button>
      ${both?" 直接对照了这两处。":" 两条推理都用到这一步。"}${h(s.condition)}</p>`;
  }).join("");
  return `<section><h2>两处材料各自解释什么</h2><div class="duo">${cols.join("")}</div></section>
   <section><h2>两条推理在哪里相遇</h2>${dependencies||"<p>现有推导未登记共同前提，可以另提一种解释。</p>"}
   ${pair.every(k=>sources.get(k).book===sources.get(pair[0]).book&&sources.get(k).page===sources.get(pair[0]).page)?
      "<p>两段在同一作品的同一页。分别核对它们指向的观察，勿把重复转述当作独立支持。</p>":""}
   ${relevant.map(s=>
    `<article class="reread">${refs(s.refs.filter(k=>pair.includes(k)))}<h3>${h(s.title)}</h3>
    <p>${h(s.reason)}</p>${problem(s)}</article>`).join("")}
   <button data-pair-note class="primary">只用这两处，提出我的解释</button></section>`;
}
function affected() {
  const touched=new Map();
  for (const s of d.steps) {
    const direct=s.refs.filter(id=>excluded.has(id));
    const indirect=s.parents.filter(id=>touched.has(id));
    const changed=probe!=null && d.probes[probe].step===s.id;
    if(direct.length||indirect.length||changed) touched.set(s.id,{direct,indirect,changed});
  }
  return touched;
}
function lensLabel(e) {
  const rest=d.sources.filter(x=>!e.refs.includes(x.id)).map(short);
  if(rest.length>e.refs.length) return [d.probes[e.probe]?.title,
    e.refs.length?"只用 "+e.refs.map(id=>short(sources.get(id))).join("、"):"未选原页依据"].filter(Boolean).join(" · ");
  return [d.probes[e.probe]?.title,rest.length?"暂去掉 "+rest.join("、"):""].filter(Boolean).join(" · ")||"使用全部依据";
}
function constraints() {
  const touched=affected();
  return `<select id="scenario" aria-label="试改的条件"><option value="">保持原有条件</option>${d.probes.map((p,i)=>
    `<option value="${i}" ${i===probe?"selected":""}>${h(p.title)}</option>`).join("")}</select>
   ${probe==null?'':`<p class="gain">${h(d.probes[probe].effect)}</p>`}
   <details id="removals" ${excluded.size?"open":""}><summary>暂时拿掉依据 · 已去掉 ${excluded.size} 项</summary>
   ${d.sources.map(s=>`<label class="choice"><input type="checkbox" data-exclude="${s.id}" ${excluded.has(s.id)?"checked":""}>${h(short(s)+"　"+s.title)}</label>`).join("")}</details>
   <button class="link" data-action="reset">恢复全部依据和原有条件</button>
   <p class="muted small">按登记的前提逐步追查。提示复核的范围，结论是否改变仍由你判断。</p>
   <ul class="changes">${d.steps.map(s=>{
    const a=touched.get(s.id);
    const reason=!a?"没有受此变动影响": [a.changed?"条件变化":"",a.direct.length?"少了 "+a.direct.map(k=>short(sources.get(k))).join("、"):"",
       a.indirect.length?"依赖第 "+a.indirect.map(ordinal).join("、")+" 步":""].filter(Boolean).join(" · ");
    return `<li class="${a?"changed":""}"><span>${ordinal(s.id)}</span><div>${h(s.title)}<small>${h(reason)}</small></div>
     <button class="link" data-note="${s.id}">写判断</button></li>`;
   }).join("")}</ul>`;
}
function probeView() {
  return `<section><h2>哪种解释更有说服力</h2><div class="duo">${d.rivals.map(r=>
    `<article><h3>${h(r.title)}</h3><p>${h(r.explains)}</p><p><b>如何区分</b>　${h(r.test)}</p>${refs(r.refs)}</article>`).join("")}</div></section>
   <section><h2>改变条件，追查影响</h2><div id="constraints">${constraints()}</div></section>
   <section>${go('notes','用这些条件继续推导')}${go('apply')}</section>`;
}

function apply() {
  const t=d.trial, prediction=j.entries('prediction').at(-1);
  if(!t) return '<section><h2>把方法带走</h2>'+method()+trialLink()+go('notes','写下你想检验的案例')+'</section>';
  const revision=j.entries("revision").at(-1);
  const reference=rows=>rows.map(s=>evidence(s,true)).join('');
  const rules=t.criteria.map((c,i)=>`<label class="choice"><input type="checkbox" data-field="c${i}" ${j.draft('c'+i)?'checked':''}>
    <span>${h(c.item)}<small>${h(c.outcome)}</small></span></label>`).join("");
  return `<section><p class="label">迁移练习 · 先预测，再看新增材料</p><h2>${h(t.title)}</h2>
    <p>${h(t.prompt)}</p>
    <details><summary>回想刚才的方法</summary>${method()}</details>
    <details><summary>阅读题目所给的原文</summary>
    <p class="muted">打开整页或邻页可能提前看到答案。</p>${reference(t.before)}</details>
    ${trialOpened ? (prediction?`<h3>我的预测</h3><p class="personal">${h(prediction.note)}</p>`:
       '<p class="muted">本次直接查看了新增材料。</p>') :
    `<label for="prediction">你预计会看到什么？什么结果会让你改变看法？</label>
      <textarea data-field="prediction" id="prediction">${h(j.draft("prediction"))}</textarea>
      <button class="primary" data-action="predict">保存预测，查看新证据</button>
      <button class="link" data-action="reveal">直接看检验</button>`}
   </section>
   ${trialOpened?`<section id="new-case"><h2>后来查到了什么</h2>
    ${t.after.map(x=>'<p><b>'+h(short(x))+'</b>　'+h(x.reading)+'</p>').join("")}
    <details><summary>核对新增原页</summary>${reference(t.after)}</details>
    <label for="revision">哪些预测落空了？保留什么，改掉什么？</label>
    <textarea id="revision" data-field="revision">${h(j.draft("revision"))}</textarea>
    ${feedbackOpened?`<details><summary>逐项检查自己的回答</summary>${rules}</details>`:""}
    <button class="primary" data-action="revise">${revision?"保存新一次改判":"保存我的改判"}</button>
    ${feedbackOpened?"":'<button class="link" data-action="feedback">先看评析</button>'}
    <p class="muted small">自查和修订都保存在这台设备。这里不做自动评分。</p></section>`:""}
    ${feedbackOpened?`<section id="feedback"><h2>方法经受住检验了吗</h2><p>${h(t.finding)}</p><p><b>开封前的方法组预测</b>　${h(t.prediction)}</p>
    <p>${h(t.verdict)}</p><p class="gain">${h(t.revise)}</p>
    <details><summary>怎样检验的</summary><p>${h(t.reviewer)}</p>
    ${t.protocol?'<p>'+h(t.protocol)+'</p>':''}
    ${(t.replies||[]).map(r=>`<details><summary>${h(r.label)} · 查看原答</summary>
    <h4>开封前</h4>${paragraphs(r.before)}
    <h4>读后修订</h4><p class="verbatim">${h(r.after)}</p></details>`).join("")}
    <a href="/inquiry?${params({id:d.id,rev:t.basedOn})}" target="_blank" rel="noopener">开题前的推导 ↗</a></details>
    ${(t.adjustments||[]).map(x=>`<div class="reread"><p>${h(x.effect)}</p><button class="link" data-step="${x.step}">回到第 ${ordinal(x.step)} 步 →</button></div>`).join("")}
    ${revision?'<button class="forward" data-action="carry">带着我的改判继续推导 →</button>':go("notes","用修订过的方法想另一个问题")}</section>`:""}`;
}
function current() {
  return {id:d.id,release:row.release,step:stepId,probe,refs:d.sources.map(s=>s.id).filter(key=>!excluded.has(key))};
}
function answerHtml(res,same) {
  const a=res.answer;
  return `<article><h4>Codex 提议 · 待核</h4>${Object.keys(titles).map(k=>
     `<p><b>${titles[k]}</b>　${h(a[k])}</p>`).join("")}
     ${a.basis.map(b=>`<p>${h(b.role)}</p><blockquote>${h(b.quote)}</blockquote>
     ${same?originals({...sources.get(b.ref),quote:b.quote}):h(b.ref)}`).join("")}
     <small>程序核对了引句和已选依据。因果、含义与适用范围需要回查。</small></article>`;
}
function records() {
  const list=j.entries(null,true).filter(e=>["thought","candidate","prediction","revision","review"].includes(e.type)).reverse();
  const label={thought:"我的想法",candidate:"续问与候选",prediction:"预测",revision:"读后改判",review:"我的核查"};
  return `<h2>研判记录 <button class="link" data-action="download">导出 ↗</button></h2>
    ${list.length?list.map((e,i)=>{
    const same=e.version===row.release;
    const edit=same&&["candidate","thought"].includes(e.type);
    const feedback=list.find(v=>v.type==='review'&&v.parent===e.key);
    return `<details ${!i?"open":""}><summary>${h(label[e.type])}　${h(new Date(e.time).toLocaleString("zh-CN"))}
      ${same?'':' · 其他版本'}${feedback?' · '+h(feedback.decision):''}</summary>
      ${e.step && same?'<p class="muted">第 '+ordinal(e.step)+' 步 · '+h(lensLabel(e))+'</p>':""}
      ${!same?'<a href="/inquiry?'+params({id:d.id,rev:e.version})+'#notes">打开作答时的版本</a>':""}
      <p class="personal">${h(e.decision||"")} ${h(e.note)}</p>${e.result?answerHtml(e.result,same):""}
      ${edit?`<details><summary>核查并带回推导</summary>
        <fieldset><legend>勾选实际核对的页，可只记录推理检查</legend>
        <div class="refs">${e.refs.map(k=>`<span><input type="checkbox" data-checked-ref="${k}" aria-label="核查 ${h(folio(sources.get(k)))}">${refBtn(k)}</span>`).join("")}</div></fieldset>
        <label>请写出查了什么、判据和你现在的读法
        <textarea data-field="check-${e.key}">${h(j.draft("check-"+e.key))}</textarea></label>
        <label>我的结论 <select data-decision><option>仍待核实</option><option>有条件采纳</option><option>修正后采纳</option><option>放弃</option></select></label>
        <button class="primary" data-review="${e.key}">保存核查，回到对应步骤</button></details>`:""}
      ${e.step&&same?`<button class="link" data-follow="${e.key}">接着这条想法追问</button>`:""}</details>`;
  }).join(""):'<p class="muted">保存想法、预测或改判后，在这里回看。</p>'}`;
}
function notes() {
  const s=steps.get(stepId);
  const answer=stored("note",stepId);
  return `<section><h2>从哪一步继续</h2>
    <select id="focus" aria-label="选择推导步骤">${d.steps.map(x=>`<option value="${x.id}" ${x.id===stepId?"selected":""}>${ordinal(x.id)}　${h(x.title)}</option>`).join("")}</select>
    <p>${h(s.gain)}</p>${feedbackOpened?adjustments(stepId):''}
    ${j.draft('exercise')?.step===stepId?'<p>刚才的演算　'+h(j.draft('exercise').note)+'　<button class="link" data-action="add-exercise">写进我的提问</button></p>':''}
    <details><summary>带去其他问题的方法</summary>${method()}${feedbackOpened?'<p>'+h(d.trial.revise)+'</p>':''}</details>
    ${d.trial?.example?`<details><summary>看一次实际续问</summary>
      <p>${h(d.trial.example.note)}</p><p>这是程序试走时提出的假设，图像检验仍待做。</p>${answerHtml(d.trial.example.result,true)}</details>`:""}
    <p class="muted">${h(lensLabel(current()))}　<button class="link" data-view="probe">调整依据或条件</button></p>
    <label for="note">你想质疑、补充或用到哪里？</label>
    <textarea id="note" data-field="note/${stepId}" maxlength="3500" placeholder="可以从一个具体反例开始。">${h(answer)}</textarea>
    <button class="primary" data-action="save">保存我的想法</button>
    <small>文字保存在此浏览器。核查后的读法会出现在对应的推导与依据旁。</small>
    ${stale()||query.has("rev")?'<p>回到依据有效的当前版才能请求续问。</p>':
    `<details id="assistance" ${continuing?"open":""}><summary>和 Codex 继续推导</summary>
     <p>点击“发送”会把这条想法、所选原页文字、精读段落和既有推导交给本机登录的 Codex，使用账户额度。答复保留为个人候选。最多等待 7 分钟，期间可以继续阅读本题，请保留这个标签页。</p>
     <button class="primary" data-action="send" ${continuing?"disabled":""}>${continuing?"正在推导…":"发送给 Codex"}</button>
     <button data-action="prepare" class="link">查看材料，自己交回答复</button>
     <div id="manual" hidden><label>可复制到当前会话<textarea id="packet" readonly></textarea></label>
     <label>交回候选 JSON<textarea id="answer"></textarea></label><button data-action="supply">校验并保存</button></div>
    </details>`}
   </section><section id="records">${records()}</section>`;
}

const pages={read,compare,probe:probeView,apply,notes};
function show(key,remember=true,destination=null) {
  if(!Object.hasOwn(pages,key)) key="read";
  if (view) scrolls.set(view,scrollY);
  if(remember&&view!==key) history.pushState(null,"","#"+key);
  if(key==="apply" && view!=="apply") j.append("case-start");
  view=key;
  j.save("lens",{excluded:[...excluded],probe,pair,stepId});
  const body=$("#body");
  body.innerHTML=pages[key]();
  if(key==="read") restoreExercise();
  $("#tabs").querySelectorAll("button").forEach(b=>b.setAttribute("aria-current",String(b.dataset.view===key)));
  if(destination) document.getElementById(destination)?.scrollIntoView({block:"start"});
  else if(scrolls.has(key)) scrollTo(0,scrolls.get(key));
  else if(remember) $("#tabs").scrollIntoView({block:"start"});
}
function readStep(id) {
  stepId=id;
  if($("#detail").open) $("#detail").close();
  show("read",true,"step-"+id);
}
function addToDraft(id,text){
  const prev=stored("note",id);
  if(!prev.includes(text))j.save("note/"+id,[prev,text].filter(Boolean).join("\n")+"\n");
  noteFor(id);
}
let origin, beforeFrame;
function dialog(el,ref,href) {
  const dlg=$("#detail"), box=$("#inside");
  if(!dlg.open) {
    beforeFrame=null;
    origin={el,y:window.scrollY};
    dlg.showModal();
    document.body.classList.add("locked");
  } else {
    beforeFrame={el,nodes:[...box.childNodes],y:box.scrollTop};
  }
  $("#close").textContent=beforeFrame?"← 回到依据":"← 回到研读";
  dlg.classList.toggle("wide",!!href);
  $("#detail-title").textContent=href?"作品阅读":"依据与解释";
  $("#outside").hidden=!href;
  if (href) {
    $("#outside").href=href;
    box.innerHTML=`<iframe title="作品中的位置" src="${h(href)}"></iframe>`;
    box.firstChild.addEventListener("load",()=>{
      const win=box.querySelector("iframe")?.contentWindow;
      win?.addEventListener("keydown",e=>{ if(e.key==="Escape"&&!e.defaultPrevented) back(); });
    });
  } else box.innerHTML=evidence(sources.get(ref));
  box.scrollTop=0;
  $("#close").focus();
}
function back() {
  const prev=beforeFrame;
  if (!prev) {$("#detail").close(); return;}
  beforeFrame=null;
  $("#detail").classList.remove("wide");
  $("#inside").replaceChildren(...prev.nodes);
  $("#inside").scrollTop=prev.y;
  $("#detail-title").textContent="依据与解释";
  $("#outside").hidden=true;
  $("#close").textContent="← 回到研读";
  prev.el.focus({preventScroll:true});
}
$("#close").onclick=back;
$("#detail").oncancel=e=>{e.preventDefault();back()};
$("#detail").onclose=()=>{
  document.body.classList.remove("locked");
  $("#inside").replaceChildren(); beforeFrame=null;
  if(origin.el.isConnected) {origin.el.focus({preventScroll:true});scrollTo(0,origin.y)}
};
document.addEventListener("input",e=>{
  const field=e.target;
  if (field.type==="checkbox" && field.dataset.field) j.append("self-check",{item:field.dataset.field,checked:field.checked});
  if(field.dataset.field) j.save(field.dataset.field,field.type==="checkbox"?field.checked:field.value);
});
document.addEventListener("change",e=>{
  const el=e.target,{exclude,pair:index}=el.dataset;
  if(el.id==="scenario"||exclude) {
    if(exclude) el.checked?excluded.add(exclude):excluded.delete(exclude);
    else {probe=el.value===""?null:+el.value; if(probe!=null) stepId=d.probes[probe].step}
    const open=$("#removals").open;
    show("probe");
    $("#removals").open=open;
    (exclude?$('[data-exclude="'+exclude+'"]'):$("#scenario")).focus({preventScroll:true});
  } else if(index!=null) {
    const i=+index;
    if(pair[1-i]===el.value) pair[1-i]=pair[i];
    pair[i]=el.value; show("compare");
  } else if(el.id==="focus"){stepId=el.value;show("notes");}
});
function written(id) {
  const field=$(id), s=field.value.trim();
  if(!s) {field.focus();throw Error("请先写下你的想法。")}
  return s;
}
async function develop(mode) {
  const request={...current(),note:written("#note"),updated:!!feedbackOpened};
  if(!request.refs.length)throw Error("至少保留一处依据。");
  if (mode==="prepare") {
    prepared=await api("continue/prepare",request);
    if(!$("#manual"))return;
    $("#manual").hidden=false;
    $("#packet").value=prepared.prompt; $("#packet").select(); return;
  }
  if(continuing)return;
  if(mode==="supply")Object.assign(request,{input:prepared.input,answer:JSON.parse(written("#answer"))});
  continuing=true;
  if(mode==="run")show("notes");
  try {
    const result=await api("continue/"+mode,request);
    delete request.answer;
    j.append("candidate",{...request,result});
    notify("已保存候选。请核查后再决定如何使用。");
    continuing=false;
    if(view==="notes") show("notes",true,"records");
  } catch(error) {
    if (mode==="run") {
      j.append("failed",{step:request.step,error:error.message});
      throw Error(error.message+" 想法已暂存。可用下面的“查看材料”复制到当前会话，稍后交回。");
    }
    throw error;
  } finally {
    continuing=false;
    const b=$('[data-action="send"]');
    if(b){b.disabled=false;b.textContent="发送给 Codex";}
  }
}
function review(el,id) {
  const entry=j.entries().find(e=>e.key===id);
  const note=written('[data-field="check-'+id+'"]');
  const decision=el.closest("details").querySelector("select").value;
  const references=[...el.closest("details").querySelectorAll("[data-checked-ref]:checked")].map(b=>b.dataset.checkedRef);
  j.append("review",{note,decision,step:entry.step,probe:entry.probe,refs:references,parent:id});
  notify("已带回对应步骤。只有你在此浏览器可以看到。");
  readStep(entry.step);
}
function noteFor(id) {stepId=id; show("notes",true,"body");$("#note").focus({preventScroll:true});}
function follow(key) {
  const item=j.entries().find(e=>e.key===key);
  excluded=new Set(d.sources.filter(s=>!item.refs.includes(s.id)).map(s=>s.id));
  probe=item.probe;
  const old=stored("note",item.step);
  if(old&&old!==item.note&&!confirm("用所选记录替换当前步骤尚未提交的草稿？"))return;
  j.save("note/"+item.step,[item.note,item.result?.answer.gain].filter(Boolean).join("\n")+"\n");
  noteFor(item.step);
}
document.addEventListener("click",async e=>{
  const el=e.target.closest("button,a[data-work]");
  if(!el)return;
  const x=el.dataset;
  notify("");
  try {
    if(x.work!=null) {
      j.append("original",{url:el.href,view,unopened:view==="apply"&&!trialOpened});
      if(e.metaKey||e.ctrlKey||e.shiftKey)return;
      e.preventDefault();dialog(el,null,el.href);return;
    }
    if(x.ref)return dialog(el,x.ref);
    if(x.view)return show(x.view);
    if(x.step)return readStep(x.step);
    if(x.review)return review(el,x.review);
    if(x.follow)return follow(x.follow);
    if(x.note)return noteFor(x.note);
    if(x.pairNote!=null){
      excluded=new Set(d.sources.filter(s=>!pair.includes(s.id)).map(s=>s.id));probe=null;
      const target=d.steps.find(s=>pair.every(k=>s.refs.includes(k)))||d.steps.find(s=>s.refs.includes(pair[0]));
      return noteFor(target.id);
    }
    switch(x.action){
      case "reset":probe=null;excluded.clear();show("probe");break;
      case "download":j.download();break;
      case "predict":case "reveal":
        if(x.action==="predict")j.append("prediction",{note:written("#prediction")});
        j.append("open-case");trialOpened=true;
        if(x.action==="reveal"){j.append("feedback");feedbackOpened=true}
        show("apply",true,"new-case");break;
      case "revise":
        j.append("revision",{note:written("#revision"),checks:feedbackOpened ? d.trial.criteria.map((_,i)=>!!j.draft('c'+i)) : null});
        notify("已保存读后改判，可以在“我的判断”回看。");
        // Fall through to unlock the comparison after recording the answer.
      case "feedback":
        if(!feedbackOpened)j.append("feedback");
        feedbackOpened=true;show("apply",true,"feedback");break;
      case "carry":addToDraft(d.trial.adjustments[0].step,"读“"+d.trial.title+"”后，我的改判是 "+j.entries("revision").at(-1).note);break;
      case "add-exercise":addToDraft(stepId,j.draft("exercise").note);break;
      case "save":j.append("thought",{...current(),note:written("#note")});show("notes",true,"records");break;
      case "send":await develop("run");break;
      case "supply":case "prepare":await develop(x.action);break;
    }
  } catch(err){notify(err.message)}
});
window.addEventListener("popstate",()=>{if($("#detail").open)$("#detail").close();show(location.hash.slice(1),false)});

async function boot() {
  const links=await api("inquiries");
  if(!links.length) throw Error("还没有发布研读。先从作品阅读或地标学习进入。");
  const id=query.get("id")||links[0].id;
  row=await api("inquiry?"+params({id,rev:query.get("rev")||""}));
  d=row.reading;j=journal(id,row.release,notify);
  trialOpened=j.entries("open-case").length>0;
  feedbackOpened=j.entries("feedback").length>0;
  d.steps.forEach(s=>steps.set(s.id,s));
  d.sources.forEach(s=>sources.set(s.id,s));
  for (const [slug,author] of Object.entries(row.authors||{}))
    authors.set(slug,author==="Kirie Stromberg"?"Stromberg":author==="Li Min"?"李旻":author);
  const first=sources.get(d.steps[0].refs[0]);
  const state=j.draft("lens")||{};
  const partner=d.steps[0].refs.map(k=>sources.get(k)).find(s=>s.book!==first.book);
  pair=state.pair||[first.id,(partner||d.sources.find(s=>s.book!==first.book)||d.sources.find(s=>s!==first)||first).id];
  excluded=new Set(state.excluded||[]); probe=state.probe??null; stepId=state.stepId||d.steps[0].id;
  document.title=d.title+" · Locus";
  const items=links.map((x,i)=>`<a href="/inquiry?${params({id:x.id})}" ${id===x.id?'aria-current="page"':''}>
     <small>${String(i+1).padStart(2,"0")}</small><span>${h(x.title)}
     <span class="case-hint">${x.trial?"含新案例检验":"原文核查"}</span></span></a>`).join("");
  $("#issues").innerHTML=`<details ${matchMedia('(min-width:831px)').matches?'open':''}><summary>研读问题</summary>${items}</details>`;
  $("#main").innerHTML=`<header class="heading"><p class="label">${h(d.subtitle)}</p>
    <h1>${h(d.title)}</h1><p class="lead">${h(d.lead)}</p>
    <small>研读者的综合判断　·　${d.sources.length} 处引文　·　点击页码可查 PDF 原页</small>
    ${stale()?'<p class="warning">材料有变动，以下为当时的推论及检验，须重新核查。'+
      h(row.affected.map(id=>steps.get(id).title).join("、"))+' · '+h([...new Set(Object.values(row.changed))].join('、'))+'</p>':''}
    ${query.has("rev")?'<p>正在读封存版。<a href="/inquiry?id='+id+'">打开当前版</a></p>':''}</header>
    <nav id="tabs" aria-label="思考方式">${Object.entries(names).map(([key,text])=>`<button data-view="${key}">${text}</button>`).join('')}</nav>
    <div id="body"></div>
    <footer><details><summary>核查范围与修订记录</summary>
    <p>本页是基于原作与精读的新解释。${h(d.reviewer)}</p>
    <p>${h(row.reason)}　${h(row.reviewer)} · ${h(row.release)}</p>
    ${row.previous?`<a href="${workVersion()}">查看前一版</a>`:""}
    <p>已对照 ${sources.size} 处页段。关联的地标专题</p>
    ${d.topics.map(t=>`<a href="/?${params({topic:t,release:row.stamp["topic/"+t].release})}">${h(row.topics[t]||t)} ↗</a>`).join("　")}
    </details></footer>`;
  j.append("open");show(location.hash.slice(1),false);
  if(!location.hash&&steps.has(query.get("step"))) readStep(query.get("step"));
}
boot().catch(e=>$("#main").textContent=e.message);

function exercise(step) {
  const x=d.exercise||d.trial?.exercise;
  if(!x||x.step!==step)return "";
  if(x.kind==="count"){
    return `<figure class="experiment"><figcaption>${h(x.title)}</figcaption>
     <table><thead><tr><th>计入</th><th>记载</th>${x.columns.map(k=>'<th>'+h(k)+'</th>').join("")}</tr></thead>
      <tbody>${x.rows.map((r,i)=>`<tr><td><label><input type="checkbox" data-count="${i}" checked>${h(r.name)}</label></td>
        <td>${h(r.info)}</td>${r.values.map(b=>'<td>'+(b?"是":"未见")+'</td>').join("")}</tr>`).join("")}</tbody></table>
      <output id="total">${tally(x,x.rows)}</output><small>${h(x.note)}</small></figure>`;
  }
  if(x.kind==="deposition"){
    return `<figure class="experiment"><figcaption>思想实验　同样三个人、三件乐器</figcaption>
    <div class="duo"><label>生前怎样使用？<select id="playing"><option>三人合奏</option><option>各自独奏</option></select></label>
    <label>随谁入葬？<select id="burial"><option>分归三人</option><option>集中一处</option></select></label></div>
    <output id="graves">${allocation(false,false)}</output>
    <small>每个圆点代表一件器物，每格是一座墓。只改第一项，观察出土分布会不会变。这是反例推演，两地的实际保管方式仍待查。</small></figure>`;
  }
  return "";
}
function tally(x,rows) {
  if(!rows.length)return "没有计入任何记录，无法比较。";
  const result=x.columns.map((k,i)=>h(k)+" "+rows.filter(r=>r.values[i]).length+" / "+rows.length);
  if(x.rows[0].category) {
    const categories=a=>new Set(a.map(r=>r.category)).size;
    result.push("覆盖器类 "+categories(rows.filter(r=>r.values[0]))+" / "+categories(rows));
  }
  return result.join("　");
}
function allocation(solo,together) {
  const counts=together?[3,0,0]:[1,1,1];
  return counts.map(n=>'<span aria-label="'+n+' 件">'+("●".repeat(n)||"空")+'</span>').join("")+
    "<p>"+(solo?"各自独奏":"三人合奏")+"，"+(together?"仍可留下成组器物。":"也可只留下单件。")+"</p>";
}
function restoreExercise() {
  const prev=j.draft("exercise");
  if(!prev) return;
  if(prev.indices) {
    const x=d.exercise||d.trial.exercise;
    document.querySelectorAll("[data-count]").forEach(el=>el.checked=prev.indices.includes(+el.dataset.count));
    $("#total").innerHTML=tally(x,prev.indices.map(i=>x.rows[i]));
  } else {
    $("#playing").selectedIndex=prev.play;
    $("#burial").selectedIndex=prev.burial;
    $("#graves").innerHTML=allocation(prev.play,prev.burial);
  }
}
document.addEventListener("change",e=>{
  if(e.target.matches("[data-count]")){
    const x=d.exercise||d.trial.exercise;
    const indices=[...document.querySelectorAll("[data-count]:checked")].map(n=>+n.dataset.count);
    const rows=indices.map(i=>x.rows[i]);
    $("#total").innerHTML=tally(x,rows);
    j.save("exercise",{indices,step:x.step,note:(rows.length?"计入 "+rows.map(r=>r.name).join("、")+"。":"")+$("#total").textContent});
  }
  if(e.target.matches("#burial,#playing")){
    const play=$("#playing").selectedIndex, burial=$("#burial").selectedIndex;
    $("#graves").innerHTML=allocation(play,burial);
    j.save("exercise",{play,burial,step:(d.exercise||d.trial.exercise).step,
      note:"思想实验。"+$("#burial").value+"。"+$("#graves p").textContent});
  }
});

