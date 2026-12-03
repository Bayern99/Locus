import {renderScene} from "./scene.js";
import {evidenceDesk} from "./evidence.js";
import {renderReason} from "./rehearse.js";
import {renderRoutes} from "./routes.js";
import {argumentStatus,renderMyArgument} from "./my-argument.js";
import {renderExperiment} from "./experiment.js";
import {renderFrontispiece} from "./frontispiece.js";
import {compileModel,STATUS_LABEL} from "./studio-logic.js";

const $ = id => document.getElementById(id);
const reader = $("reader"), api="/api/studio/";
const lang={source:"原文",note:"精读",map:"论证脉络",chapter:"章综合",synthesis:"全篇综合",contradictions:"核对记",atlas:"精选图读"};
const sourceStatus={"notes-only":"据精读笔记 · 未附原件","text-only":"据转写文本","verified-original":"已核版次","unverified":"原件指纹待核"};
let works=[], current, f, data, desk, session, row, page, key, tipTimer, pollTimer, notebookAgainst="";
let enhanced=null, renderNotebook, renderResearch, renderLenses, renderOverview;
const compatibility="当前以兼容模式打开，可阅读现有作品，在「我的思路」导出个人记录。新编创和续读请在新版服务中启动。";
const num=i=>String(i+1).padStart(2,"0");
function el(tag,cls="",...children) {
  const e=document.createElement(tag);
  if(cls) e.className=cls;
  e.append(...children.filter(x=>x!=null));
  return e;
}
function button(name,fn,cls="ed-link") {
  const b=el("button",cls,name); b.type="button"; b.onclick=fn;
  return b;
}
function anchor(name,href,cls="ed-link") {
  const a=el("a",cls,name); a.href=href;return a;
}
const route=(id,edition="",hash="")=>"/studio?"+new URLSearchParams({id,...(edition&&{edition})})+(hash?"#"+hash:"");
const refURL=()=>"/studio/reference?"+new URLSearchParams({id:f.id});
function tip(t) {
  clearTimeout(tipTimer); $("tip").hidden=false; $("tip").textContent=t;
  tipTimer=setTimeout(()=>$("tip").hidden=true,5500);
}
function read(k,def) {
  try {return JSON.parse(localStorage.getItem("edition:"+k))??def;} catch{return def;}
}
function store(k,v){
  try {localStorage.setItem("edition:"+k,JSON.stringify(v)); return true;}
  catch {tip("浏览器无法保存，请导出当前判断。"); return false;}
}
async function call(path,payload){
  if(enhanced===false&&payload)throw Error(compatibility);
  const res=await fetch(api+path,payload?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)}:{cache:"no-store"});
  if(!res.ok) throw Error(await res.text());
  return res.json();
}
function modal(title) {
  const box=el("dialog","ed-modal"), body=el("div","ed-body");
  const close=()=>box.close();
  box.append(el("header","",el("h2","",title),button("关闭",close)),body);
  box.onclose=()=>box.remove();
  document.body.append(box);
  box.showModal();
  return {body,close,box};
}
const sectionTitle=k=>f.sections.find(s=>s.id===k)?.title||k;
const status=()=>sourceStatus[f.sourceStatus]||"档案";
function proofButton(r,excerpt="",long=false) {
  const p=f.references[r];
  const desc=p.locator.startsWith(lang[p.kind])?p.locator:lang[p.kind]+" · "+p.locator;
  const label=long?desc:p.page?(lang[p.kind]+" "+p.page):lang[p.kind]+(p.lines?" "+p.lines[0]+" 行":"");
  const b=button(label+" ↗",()=>desk.inspect(r,excerpt),"ed-cite");
  b.title=desc+"\n"+p.text.slice(0,260);return b;
}
function references(keys) {
  return el("span","ed-refs",...Array.from(new Set(keys)).map(k=>proofButton(k)));
}
function prose(text,cls="ed-prose"){
  return el("p",cls,text);
}
function fold(title,...items) {
  return el("details","ed-fold",el("summary","",title),...items);
}
function downloadable(name,content) {
  const url=URL.createObjectURL(new Blob([content],{type:"text/plain;charset=utf-8"}));
  const link=anchor("",url);link.download=name;link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function shelf(){
  const {body,close}=modal("我的作品");
  for (const w of works) body.append(anchor(el("span","",el("small","",w.creator+" · "+w.counts.sections+" 节"+(w.composed?" · 已编创":"")),el("strong","",w.title)),route(w.id),"ed-work"));
  body.append(el("div","ed-actions",button("扫描精读档案",async ()=>{
    try{await call("compile",{}); works=(await call("corpus")).works; close(); shelf();tip("已扫描档案。");} catch(e){tip(e.message);}
  },"ed-button"), button("导入文本",()=>{close();ingest();})));
  body.append(prose("可将有 checkpoint.json 的精读目录放进 palace/readings/，也可用 PALACE_READINGS 指定其他目录，再扫描档案。","ed-caption"),
    el("footer","ed-actions",anchor("原版图读 ↗","/atlas"),anchor("专题推理 ↗","/inquiry"),anchor("地标学习 ↗","/")));
}
function ingest(){
  const {body}=modal("导入文本");
  const inputs={};
  for(const [k,t] of [["title","标题"],["creator","作者"],["markdown","Markdown 或纯文本"]]){
    inputs[k]=el(k==="markdown"?"textarea":"input");body.append(el("label","ed-label",t,inputs[k]));
  }
  body.append(prose("保存原文和行号。导入状态为待精读。","ed-caption"));
  const error=el("p","ed-error");
  body.append(error,button("保存到本机",async ()=>{
    try{const x=await call("ingest",Object.fromEntries(Object.entries(inputs).map(([k,e])=>[k,e.value])));location.assign(route(x.id));}
    catch(e){error.textContent=e.message;}
  },"ed-button"));
}
function saveState(){store(key,session);}
function getPart(i) {return session.parts[i]??={visual:{},reason:{},draft:"",revise:"",trial:""};}
function partTarget(){
  const match=/^p(\d+)(?:-claim-([A-Za-z0-9_-]+))?$/.exec(page);
  return match?{index:Number(match[1])-1,claim:match[2]||""}:null;
}
const partIndex=()=>partTarget()?.index??null;
function stateContext(){
  const i=partIndex();
  if (i!=null) {
    const s=getPart(i), part=data.parts[i], vis=part.visual, g=part.graph;
    const model=compileModel(g),off=new Set(s.reason.off||[]),out=model.run(off);
    const item=vis.items.find(x=>x.id===s.visual.item);
    return [part.title,vis.views[s.visual.view||0]?.label, item?.label,
      ...Array.from(off,k=>model.nodes.get(k)?.label).filter(Boolean).map(label=>"已暂停或质疑 "+label),
      "本图中的"+model.nodes.get(g.root).label+"："+STATUS_LABEL[out.get(g.root)]].filter(Boolean).join(" · ");
  }
  if(page==="lab")return [data.experiment.title,...(session.lab.selected||[]).map(i=>"假想发现 "+data.experiment.tests[i].label)].join(" · ");
  if(page==="return")return data.links[session.pair||0]?.title||"重读全篇";
  if(page==="mine"){
    const status=argumentStatus(data,session);
    return ["我的推论",status,...data.parts.flatMap((p,i)=>{
      const model=compileModel(p.graph);
      return (getPart(i).reason.off||[]).map(k=>"第"+num(i)+"节已暂停或质疑 "+model.nodes.get(k)?.label);
    })].filter(Boolean).join(" · ");
  }
  return "";
}
function suspended(record) {
  const states = record ? record.snapshot?.reasons || {
    [record.index]: record.snapshot?.reason,
  } : Object.fromEntries(Object.entries(session.parts).map(([index, part]) => [index, part.reason]));
  return Object.fromEntries(Object.entries(states).filter(([index, reason]) =>
    Number.isInteger(Number(index)) && reason?.off?.length)
    .map(([index, reason]) => [Number(index) + 1, reason.off]));
}
function personalReadings() {
  return read("branches:"+f.id,[]).filter(branch => branch.whole).map(branch => ({
    id:branch.edition,title:branch.title || branch.question,at:branch.started,visibility:"personal"
  }));
}
function rememberBranch(j){
  const k="branches:"+j.wid, branches=read(k,[]);
  const previous=branches.find(branch=>branch.edition===j.edition);
  const whole=Boolean(j.whole || j.input?.whole);
  if(!previous || (whole && !previous.whole)){
    const saved={edition:j.edition,question:j.question,whole,started:j.started};
    store(k,[saved,...branches.filter(branch=>branch.edition!==j.edition)]);
  }
}
function pending(j){
  clearTimeout(pollTimer);
  store("job",j);
  const box=$("activity");
  if(!j){box.replaceChildren();return;}
  const show=(msg,btn)=>box.replaceChildren(el("div","",el("span","",msg),btn));
  if(j.state==="ready"){
    if(j.question)rememberBranch(j);
    const whole=j.whole||j.input?.whole;
    show(whole?"已完成个人全篇读法":"已完成编创与对读",
      el("span","ed-actions",button("打开研读",()=>{pending(null); location.href=route(j.wid,j.edition);}),button("收起",()=>pending(null))));
    return;
  }
  if(j.state==="error"){
    show(j.message,el("span","ed-actions",button("重试",()=>submit(j.input).catch(e=>tip(e.message))),button("关闭",()=>pending(null))));
    return;
  }
  const preview=j.hasPreview?(j.wid===f.id?button("先看选段",()=>peek(j)):anchor("回到本作",route(j.wid))):null;
  const stop=j.stopping?el("small","","本次调用结束后暂停"):button("暂停",async ()=>{
    try{pending({...j,...await call("job",{job:j.job,action:"stop"})});}catch(e){tip(e.message);}
  });
  show((j.whole||j.input?.whole?"重读全篇":j.question?"续读":"全篇")+" · "+(j.message||"正在读取")+" · 已完成 "+j.steps+" 次阅读",el("span","ed-actions",preview,stop));
  pollTimer=setTimeout(async ()=>{
    try{pending({...j,...await call("job",{job:j.job})});}
    catch(e){show("连接暂时中断",button("继续查看进度",()=>pending(j)));}
  },2600);
}
async function peek(job){
  try{
    const draft=await call("job",{job:job.job,action:"preview"});
    if(draft.fingerprint!==f.fingerprint){tip("任务状态已更新。");return;}
    const {body}=modal("预览选段");
    if(!draft.steps){
      body.append(prose("分批通读的线索，尚待对照原文复核。","ed-caption"));
      for(const k of Object.keys(draft).filter(k=>k.startsWith("batch-")).sort((a,b)=> +a.slice(6)- +b.slice(6))){
        body.append(fold("第 "+k.slice(6)+" 批",...draft[k].map(p=>el("div","",prose(p.thought),references(p.refs)))));
      }
      return;
    }
    body.append(prose(draft.question));
    draft.steps.forEach((step,i)=>{
      const part=draft[i],d=fold(step.title+(part?" · 已对读":" · 编创中"),references(step.refs));
      body.append(d);
      if(part){
        renderScene(d,part.visual,{figures:f.figures,inspect:r=>desk.inspect(r),figure:k=>desk.figure(k)});
        for(const line of part.paragraphs)d.append(prose(line.text),references(line.refs));
      }
    });
  }catch(e){tip(e.message);}
}
async function submit(input){
  const j=await call("compose",input); pending({...j,input,question:input.question,wid:input.id});
}
function bookmarks(){return read("marks:"+f.fingerprint,[]);}
function pin(id){
  const ids=new Set(bookmarks());
  if(ids.has(id))ids.delete(id);else if(ids.size<4)ids.add(id);else return false;
  store("marks:"+f.fingerprint,[...ids]); tools();
  return true;
}
function compose({ref="",seed="",initial=false,related=[],record=null,whole=false,figure="",entry="",against="",lens,scene=null,context}={}){
  if(enhanced===false){tip(compatibility);return;}
  const {body,close}=modal(initial?"编创全篇":"带着问题研读");
  const input={id:f.id,fingerprint:f.fingerprint};
  const error=el("p","ed-error");
  error.setAttribute("role","status");
  let question, couldReadWhole=null;
  const submitButton=button("发送给 Codex",async ()=>{
    if(question&&!question.value.trim()){error.textContent="请写下问题。";question.focus();return;}
    const payload={...input};
    if(question)payload.question=question.value.trim();
    if(couldReadWhole?.()){
      Object.assign(payload,{whole:true,off:suspended(record)});
      if(figure)payload.figure=figure;
      if(entry)payload.entry=entry;
      if(against)payload.against=against;
      if(Number.isInteger(lens))payload.lens=lens;
    }
    submitButton.disabled=true;
    error.textContent="";
    try{await submit(payload);close();}
    catch(e){error.textContent=e.message;submitButton.disabled=false;}
  },"ed-button");
  if(initial){
    body.append(prose("先通读精读资料，再为本作选择问题、次序和图形，逐段回读依据，另开会话检查。"));
  }else{
    const edition=record?.version ?? row?.id ?? "";
    const conditions=(record?.context ?? context ?? stateContext()).slice(0,2200);
    const i=record ? record.index : scene ?? partIndex();
    const refs=[...new Set([ref,...related])].filter(r=>f.references[r]).slice(0,4);
    Object.assign(input,{ref:refs[0]||"",related:refs.slice(1),scene:i,edition,conditions});
    if(conditions)body.append(prose(conditions,"ed-caption"));
    if(figure&&f.figures[figure]) body.append(prose("所选图版 · "+f.figures[figure].locator,"ed-caption"));
    for(const r of refs)body.append(fold(f.references[r].locator,prose(f.references[r].text)));
    question=el("textarea");
    const draft="asking:"+key+":"+(record?.at||entry||page)+":"+refs.join()+":"+figure+":"+(Number.isInteger(lens)?lens+":"+seed:"")+":"+against;
    question.maxLength=2400;
    if(!seed&&whole){
      if(Object.keys(suspended(record)).length) seed="暂缓这些推法或材料之后，哪些判断还有别的依据？请据此重新讲清整部作品。";
      else if(figure)seed="从这幅图回看全篇。它显出了什么，又把哪些差别画在了一起？";
      else seed="请从本作尚未展开、最值得深究的一处细节，重新理解整部作品。";
    }
    question.value=read(draft,seed).slice(0,question.maxLength);
    question.oninput=()=>store(draft,question.value);
    body.append(el("label","ed-label","想检验的解释或问题",question));
    {
      const picker=el("fieldset","ed-mode-picker",el("legend","","用这个问题做什么"));
      const choices=figure||entry||against||Number.isInteger(lens) ?
        [["whole","从这里重读全篇"]] : [["local","就这处继续读"],["whole","从这里重读全篇"]];
      let selected;
      for(const [value,label] of choices){
        const option=el("input");
        option.type="radio"; option.name="reading-length"; option.value=value;
        option.checked=whole||choices.length===1?value==="whole":value==="local";
        if(value==="whole")selected=option;
        picker.append(el("label","",option,label));
      }
      const warning=prose("将另编一份个人全篇读法。会使用较多模型额度，长篇可能需要几十分钟或更久。","ed-caption");
      const update=()=>{
        warning.hidden=!selected.checked;
        submitButton.textContent=selected.checked?"发送问题并重读全篇":"发送给 Codex";
      };
      couldReadWhole=()=>selected.checked;
      picker.addEventListener("change",update);update();
      body.append(picker,warning);
    }
  }
  body.append(prose("将通过已登录的 Codex（"+current.model+"）发送本作的精读、底稿、选出的原文、原页图像和示意图"+(!initial?"，以及提问、推理条件和所选读法（包括关联的个人续读）":"")+"。这会使用模型额度。已完成的步骤会缓存在本机。","ed-caption"),error,submitButton);
  question?.focus();
}

function go(hash){location.hash=hash;}
function journal() {return read("records:"+f.id,[]);}
function saveRecord(thought,reason,refs,index,prompt,context=stateContext(),lens){
  if(!thought.trim()){tip("先写下自己的判断。"); return;}
  const list=journal(), snapshot=index!=null?{...getPart(index)}:{lab:session.lab,pair:session.pair};
  snapshot.reasons=(data?.parts||[]).map((_,step)=>session.parts[step]?.reason||{});
  if(Number.isInteger(lens))snapshot.lenses=session.lenses;
  if(page==="mine"){
    snapshot.derivation=session.derivation;
  }
  list.unshift({fingerprint:f.fingerprint,version:row?.id||"",at:new Date().toISOString(),page,index,
    title:index!=null?data.parts[index].title:current.lenses?.[lens]?.title||data?.title||f.title,thought,reason,prompt,refs,context,lens,snapshot});
  const saved=store("records:"+f.id,list);
  if(saved)tip("已保存这次判断和当时的条件。");
  return saved;
}

const backupLimit=6*1024*1024;
const editionToken=/^[a-f0-9]{40}$/;
const archiveHash=/^[a-f0-9]{64}$/;
const refToken=/^[a-z][a-f0-9]{12}(?:-[0-9]{1,5})?$/;
const stateKey=/^[A-Za-z0-9_-]{1,80}$/;
const isObject=value=>value!==null&&typeof value==="object"&&!Array.isArray(value);
const isIndex=value=>Number.isInteger(value)&&value>=0&&value<200;

function backupCheck(valid,message="个人记录的内容或格式不完整。"){
  if(!valid)throw Error(message);
}
function boundedList(value,limit,parse){
  backupCheck(Array.isArray(value)&&value.length<=limit);
  return value.map(parse);
}
function backupText(value,limit=60000){
  backupCheck(typeof value==="string"&&value.length<=limit);
  return value;
}
function backupId(value,pattern){
  backupCheck(typeof value==="string"&&pattern.test(value));
  return value;
}
function backupIndex(value){
  backupCheck(isIndex(value));
  return value;
}
function backupFlag(value){
  backupCheck(typeof value==="boolean");
  return value;
}
function backupFields(value,fields){
  backupCheck(isObject(value));
  return Object.fromEntries(Object.entries(fields).filter(([name])=>Object.hasOwn(value,name)&&value[name]!=null)
    .map(([name,parse])=>[name,parse(value[name])]));
}
function backupSteps(value,parse){
  backupCheck(isObject(value)||Array.isArray(value));
  return Object.fromEntries(Object.entries(value).map(([step,state])=>{
    backupCheck(/^\d{1,3}$/.test(step)&&isIndex(Number(step)));
    return [step,parse(state)];
  }));
}
const backupReason=value=>backupFields(value,{off:rows=>boundedList(rows,100,id=>backupId(id,stateKey)),focus:id=>backupId(id,stateKey)});
const backupVisual=value=>backupFields(value,{view:backupIndex,previous:backupIndex,item:id=>backupId(id,stateKey)});
const backupLab=value=>backupFields(value,{selected:rows=>boundedList(rows,20,backupIndex),
  previous:rows=>boundedList(rows,20,backupIndex),focus:id=>backupId(id,stateKey)});
const backupDraft=value=>backupFields(value,{draft:backupText,revise:backupText,trial:backupText,body:backupText});
function backupDerivation(value){
  return backupFields(value,{thought:backupText,condition:backupText,activeReason:backupIndex,pickPart:backupIndex,
    reasons:rows=>boundedList(rows,2,reason=>backupFields(reason,{method:backupText,
      premises:items=>boundedList(items,80,item=>{
        backupCheck(isObject(item)&&isIndex(item.part));
        return {part:item.part,id:backupId(item.id,stateKey)};
      })}))});
}
function backupLenses(value){
  backupCheck(isObject(value));
  return Object.fromEntries(Object.entries(value).map(([id,steps])=>{
    backupCheck(stateKey.test(id)&&!["__proto__","constructor","prototype"].includes(id));
    return [id,boundedList(steps,200,step=>step===null?null:backupFields(step,{selected:backupIndex,draft:backupText}))];
  }));
}
function backupSnapshot(value){
  return backupFields(value,{...Object.fromEntries(["draft","revise","trial"].map(name=>[name,backupText])),
    visual:backupVisual,reason:backupReason,lab:backupLab,pair:backupIndex,graphOpen:backupFlag,
    reasons:rows=>backupSteps(rows,backupReason),derivation:backupDerivation,lenses:backupLenses});
}
function backupSession(value){
  const session=backupFields(value,{parts:rows=>backupSteps(rows,item=>({
    visual:{},reason:{},...backupSnapshot(item)
  })),lab:backupLab,position:backupIndex,pair:backupIndex,markDraft:backupDraft,labDraft:backupDraft,
    routes:routes=>backupFields(routes,{chapter:backupText,step:backupIndex}),
    derivation:backupDerivation,lenses:backupLenses});
  for(const [name,draft] of Object.entries(value)){
    if(/^(?:return\d{0,3}|home|lab|mine|routes)Draft$/.test(name))session[name]=backupDraft(draft);
  }
  return {parts:{},lab:{},...session};
}
function backupRecord(value){
  backupCheck(isObject(value)&&Number.isFinite(Date.parse(value.at)));
  backupCheck(typeof value.version==="string"&&(value.version===""||editionToken.test(value.version)));
  backupCheck(value.index==null||isIndex(value.index));
  backupCheck(typeof value.page==="string"&&/^(?:home|return|lab|mine|routes|notebook|p\d+(?:-claim-[A-Za-z0-9_-]+)?|lens-\d+-\d+)$/.test(value.page));
  return {
    fingerprint:backupId(value.fingerprint,archiveHash),version:value.version,at:backupText(value.at,80),
    page:value.page,index:value.index??null,title:backupText(value.title,6000),thought:backupText(value.thought),
    reason:backupText(value.reason??""),prompt:backupText(value.prompt??""),context:backupText(value.context??""),
    refs:[...new Set(boundedList(value.refs,300,id=>backupId(id,refToken)))],
    snapshot:backupSnapshot(value.snapshot),...(value.lens!=null&&{lens:backupIndex(value.lens)})
  };
}
function backupBranch(value){
  backupCheck(isObject(value));
  return {edition:backupId(value.edition,editionToken),question:backupText(value.question,2400),whole:value.whole===true,
    started:backupText(value.started??"",80),...(typeof value.title==="string"&&{title:backupText(value.title,6000)})};
}
function addedOnly(existing,incoming,identity){
  const seen=new Set(existing.map(identity));
  return incoming.filter(item=>{
    const id=identity(item);
    if(seen.has(id))return false;
    seen.add(id);
    return true;
  });
}
function writeBackup(changes){
  const written=[];
  try{
    for(const [key,value] of changes){
      const name="edition:"+key, before=localStorage.getItem(name);
      localStorage.setItem(name,JSON.stringify(value));
      written.push([name,before]);
    }
  }catch{
    for(const [name,before] of written.reverse()){
      if(before===null)localStorage.removeItem(name);
      else localStorage.setItem(name,before);
    }
    throw Error("浏览器空间不足或禁止存储，未能导入。");
  }
}
async function importPersonal(file){
  backupCheck(file?.size>0&&file.size<=backupLimit,"请选择本工具导出的 JSON，文件不能超过 6 MiB。");
  let backup;
  try{backup=JSON.parse(await file.text());}
  catch{throw Error("文件不是可读的 JSON。");}
  backupCheck(isObject(backup)&&typeof backup.work==="string");
  backupCheck(backup.work===f.id,"文件属于另一部作品。请切换到对应作品再导入。");
  if(backup.edition!=null&&backup.edition!=="")backupId(backup.edition,editionToken);
  if(backup.fingerprint!=null)backupId(backup.fingerprint,archiveHash);
  const records=boundedList(backup.list,2000,backupRecord);
  const branches=boundedList(backup.branches,1000,backupBranch);
  const marks=boundedList(backup.marks,4,id=>backupId(id,refToken));
  const draft=backupSession(backup.session);
  const oldRecords=journal(), branchKey="branches:"+f.id, oldBranches=read(branchKey,[]);
  const recordId=item=>JSON.stringify([item.fingerprint,item.version,item.at,item.page,item.thought,item.reason]);
  const newRecords=addedOnly(oldRecords,records,recordId);
  const newBranches=addedOnly(oldBranches,branches,item=>item.edition);
  const oldMarks=bookmarks(), remaining=Math.max(0,4-oldMarks.length);
  const knownMarks=backup.fingerprint&&backup.fingerprint!==f.fingerprint?[]:marks.filter(id=>Object.hasOwn(f.references,id));
  const newMarks=addedOnly(oldMarks,knownMarks,id=>id).slice(0,remaining);
  const sameDraft=backup.edition===row?.id&&(!backup.fingerprint||backup.fingerprint===f.fingerprint);
  const installDraft=sameDraft&&localStorage.getItem("edition:"+key)===null;
  const changes=[];
  if(newRecords.length)changes.push(["records:"+f.id,[...oldRecords,...newRecords]
    .sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))]);
  if(newBranches.length)changes.push([branchKey,[...oldBranches,...newBranches]]);
  if(newMarks.length)changes.push(["marks:"+f.fingerprint,[...oldMarks,...newMarks]]);
  if(installDraft)changes.push([key,draft]);
  writeBackup(changes);
  if(installDraft)session=draft;
  return "新增 "+newRecords.length+" 条判断、"+newBranches.length+" 个研读链接、"+newMarks.length+" 处对读材料。"+
    (installDraft?"已带入草稿。":sameDraft?"已保留当前浏览器中的同版草稿。":"请在对应版本打开后导入草稿。")+
    (marks.length>newMarks.length?" 已选过、无法定位或超出四处的材料没有重复加入。":"");
}
function backupControls(close,branches){
  const select=el("input");
  select.type="file";
  select.accept=".json,application/json";
  const status=el("p","ed-caption");
  status.setAttribute("role","status");
  const confirm=button("合并到这部作品",async ()=>{
    if(!select.files[0]){status.textContent="请先选择个人记录 JSON。";return;}
    confirm.disabled=true;
    try{
      const report=await importPersonal(select.files[0]);
      close();tools();render();notebook(undefined,report);
    }catch(error){status.textContent=error.message;confirm.disabled=false;}
  },"ed-button");
  return el("div","",
    button("导出个人记录",()=>downloadable(f.id+"-notes.json",JSON.stringify({
      work:f.id,edition:row?.id,fingerprint:f.fingerprint,session,list:journal(),branches,marks:bookmarks()
    },null,2)),"ed-button"),
    fold("从其他端口导入记录",prose("选择在另一端口导出的 JSON。已保存的判断和链接会合并，同版已有草稿保留在此浏览器。","ed-caption"),
      el("label","ed-label","个人记录 JSON",select),confirm,status));
}

function notebook(ref,report=""){
  const {body,close}=modal("我的思路");
  const all=journal(), branches=read("branches:"+f.id,[]);
  const list=typeof ref==="string"?all.filter(x=>x.refs.includes(ref)):all;
  if(list!==all)body.append(button("查看整部作品的记录 ↗",()=>{close();notebook();}));
  const marks=bookmarks();
  if(row)body.append(button("用书中前提推一步 ↗",()=>{close();go("mine");}));
  if(report){
    const result=prose(report,"ed-caption");
    result.setAttribute("role","status");
    body.append(result);
  }
  body.append(prose("记录保存在当前端口的浏览器空间，可连同本版草稿、出处和推演条件一起导出。","ed-caption"),
    backupControls(close,branches));
  body.append(el("h3","","我的对读"));
  if(marks.length){
    for(const id of marks){
      body.append(fold(f.references[id].locator,prose(f.references[id].text),
        proofButton(id,"",true),button("移出对读",()=>{pin(id);close();notebook();})));
    }
    const draft=(session.markDraft??={});
    body.append(field("把这些材料放在一起，我想到……",draft,"body"),el("div","ed-actions",
      button("记下这次对读",()=>{if(!draft.body?.trim())return;
        saveRecord(draft.body,"",marks,partIndex());close();notebook();
      },"ed-button"),button("带着这些材料继续读 ↗",()=>{close();compose({ref:marks[0],seed:draft.body||"",related:marks.slice(1)});})));
  }else body.append(prose("在原文或精读段落旁选“加入我的对读”。可把四处材料带在一起，自己推想，或请模型从全书找新线索。","ed-caption"));
  if(branches.length)body.append(el("h3","","继续研读的记录"),...branches.map(b=>
    anchor((b.whole?"全篇 · ":"续读 · ")+b.question+" ↗",route(f.id,b.edition),"ed-work")));
  if(!list.length)body.append(prose("在研读、对读或演练中写下判断，再点“保存这次判断”，这里就会保留当时的解释、条件和依据。"));
  for(const entry of list){
    const stale=entry.fingerprint!==f.fingerprint||entry.refs.some(id=>!Object.hasOwn(f.references,id));
    const same=entry.version===(row?.id||"");
    const back=button("重看当时条件",()=>{
      const draft=entry.index!=null?getPart(entry.index):session;
      for(const k of ["visual","reason","lab","pair","derivation","lenses"]) if(entry.snapshot[k]!=null)draft[k]=entry.snapshot[k];
      if(entry.snapshot.reasons)for(const [step,value] of Object.entries(entry.snapshot.reasons)){
        if(value&&data?.parts[step])getPart(step).reason=value;
      }
      if(entry.index!=null)draft.graphOpen=true;
      saveState();close();if(entry.page===page)render();else go(entry.page);
    });
    body.append(el("section","ed-record",el("small","",entry.title+" · "+new Date(entry.at).toLocaleString()),
      prose(entry.thought),prose(entry.reason),prose(entry.context,"ed-caption"),
      stale?prose("资料版次已变，原判断待重核。","ed-error"):references(entry.refs),
      !stale?el("div","ed-actions",same?back:anchor("回到这一版",route(f.id,entry.version,entry.page)),
        button("以此追问",()=>{close();compose({ref:entry.refs[0],seed:entry.prompt||entry.thought+"\n"+entry.reason,
          related:[...new Set(entry.refs)].slice(1,4),record:entry,lens:entry.lens});})) : null));
  }
}
function field(label,state,k){
  const t=el("textarea");t.value=state[k]||"";t.rows=3;
  t.oninput=()=>{state[k]=t.value;saveState();};
  return el("label","ed-label",label,t);
}
function writebox(index,refs,topic="我的判断"){
  const s=index!=null?getPart(index):(session[page+(page==="return"?session.pair||0:"")+"Draft"]??={});
  const box=el("div","ed-writing",field("我现在怎样解释",s,"draft"),
    field("什么发现会让我改判",s,"revise"));
  const actions=el("div","ed-actions",
    button("保存这次判断",()=>saveRecord(s.draft||"",s.revise||"",refs,index),"ed-button"),
    button("用这个判断继续研读 ↗",()=>compose({ref:refs[0],seed:[s.draft,s.revise].filter(Boolean).join("\n"),
      related:[...new Set(refs)].slice(1,4)})),
    button("看历次记录",notebook));
  const d=fold(topic,box,actions);
  d.open=Boolean(s.draft||s.revise);
  return d;
}
function reviewNote(review) {
  const d=fold("查看对读意见"+(review.edits.length?"与 "+review.edits.length+" 处修订":""),prose(review.note));
  for(const e of review.edits)d.append(el("section","ed-record",prose("原稿　"+e.before),prose("改稿　"+e.text),prose(e.reason,"ed-caption")));
  const aliases=[...new Set((review.note+" "+review.edits.map(e=>e.reason).join(" ")).match(/\b[RF]\d+\b/g)||[])];
  if(aliases.length){
    const lookup={R:Object.keys(f.references),F:Object.keys(f.figures)},links=el("div","ed-refs");
    for(const a of aliases){
      const id=lookup[a[0]][Number(a.slice(1))-1];
      if(!id)continue;
      const isText=a[0]==="R",label=(isText?f.references:f.figures)[id].locator;
      links.append(button(a+" · "+label+" ↗",()=>isText?desk.inspect(id):desk.figure(id),"ed-cite"));
    }
    d.append(links);
  }
  return d;
}
function editionInfo(){
  const {body}=modal("编创记录");
  body.append(prose(f.title+" · "+status()),prose(f.edition,"ed-caption"));
  if(row){
    if(row.surveyFrom)body.append(anchor("沿用了这份同版研读的通读线索 ↗",route(f.id,row.surveyFrom)));
    const calls=Object.values(row.calls);
    const cli=calls.filter(c=>!c.origin);
    const ids=new Set(data.parts.flatMap(p=>p.readRefs));
    const pages=new Set(data.parts.flatMap(p=>p.imagePages||[]));
    const fragments=[...ids].filter(k=>f.references[k].kind==="source");
    body.append(prose("编创资料包括 "+row.notesCount+" 段档案文字。逐段展开时另选 "+fragments.length+" 段原文，附 "+pages.size+" 页图像。"),
      prose("共 "+calls.length+" 步。"+cli.length+" 步由 "+(cli[0]?.model||"Codex")+" 生成或复用，"+(calls.length-cli.length)+" 步由编创包提供。","ed-caption"),
      prose("段落、引句、推理依赖与图中对象通过程序校验。文字和连线包含模型的解释，仍须对照作品判断。","ed-caption"),
      reviewNote(data.review));
    if(data.art?.review)body.append(fold("扉页图的检查",prose(data.art.review.note)));
    if(data.survey.length)body.append(fold("分批通读留下的线索",...data.survey.map(p=>el("div","ed-record",prose(p.thought),references(p.refs)))));
    body.append(prose("研读版本 "+row.id.slice(0,14)+" · 资料版本 "+data.fingerprint.slice(0,14),"ed-caption"));
  }
  const versions=current.versions||[];
  if(versions.length>1)body.append(fold("历次全篇读法",...versions.map(x=>anchor(x.title+" · "+new Date(x.at).toLocaleDateString(),route(f.id,x.id),"ed-work"))));
  body.append(el("footer","ed-actions",button(row?"从新问题重读全篇":"编创全篇",()=>{
    body.closest("dialog").close();
    compose(row?{whole:true}:{initial:true});
  },"ed-button"),
    f.curatedRelease?anchor("已核读的精选图读 ↗",refURL()):null));
}
function openChanges(against=""){
  notebookAgainst=against;
  if(page==="notebook")render();
  else go("notebook");
}
function archiveNotebook(){
  if(!renderNotebook){
    reader.append(header(f.title,"作品底稿"),prose(compatibility),button("打开我的思路与导出 ↗",notebook));
    return;
  }
  const edition=row?.id||new URLSearchParams(location.search).get("edition")||"";
  const against=notebookAgainst;
  notebookAgainst="";
  renderNotebook(reader,{
    folio:f,edition,main:data,lenses:current.lenses,defaultAgainst:against,
    studyLens:index=>compose({whole:true,lens:index,seed:current.lenses[index].open}),
    load:()=>call("notebook?"+new URLSearchParams({id:f.id,...(edition&&{edition})})),
    personal:personalReadings(),personalNotes:notebook,
    read:(token,hash)=>route(f.id,token,hash),
    openReading:route(f.id,edition),
    compare:token=>call("compare?"+new URLSearchParams({id:f.id,edition,against:token})),
    compareAgain:row?token=>compose({whole:true,against:token,seed:"请对照这两种全篇读法。哪处材料在两边起了不同的作用？回到原作，看这种差别怎样改变全篇解释。"}):null,
    browse:id=>desk.browse(id),inspect:ref=>desk.inspect(ref),
    explore:entry=>{
      const location=entry.locations?.find(item=>item.edition===edition);
      compose({whole:true,entry:entry.id,ref:entry.refs?.[0],related:entry.refs?.slice(1,4),
        scene:location?.part?location.part-1:null,lens:location?.lens,
        seed:entry.question||(entry.kind.includes("问题")?entry.text:
          "这处线索会怎样改变我对全篇的理解？请从「"+entry.title+"」起步。")});
    }
  });
}
function showResearch(part=null){
  renderResearch?.(reader,data.research,{
    folio:f,inspect:ref=>desk.inspect(ref),read:(token,hash)=>route(f.id,token,hash),
    current:row.id,part,openChanges:data.from?.edition||data.previous?.id?()=>openChanges(data.from?.against||data.from?.edition||data.previous.id):null
  });
}
function header(kicker,title,sub=""){
  return el("header","ed-title",el("div","ed-kicker",kicker),el("h1","",title),sub?prose(sub,"ed-deck"):null);
}
function stepList(){
  return el("div","ed-steps",...data.parts.map((p,i)=>button(num(i)+"　"+p.title,()=>go("p"+(i+1)),"ed-step")));
}
function top(){
  const from=data.from;
  const limit=f.sourceStatus==="notes-only"?"　·　仅据精读笔记":!f.coverage.read?"　·　待精读材料":"";
  reader.append(header((from?.whole?"个人全篇读法":from?"我的续读":"全篇研读")+"　／　"+f.title+limit,data.title,data.question));
  if(f.sections.length<=2){
    const short=Object.entries(f.references).filter(([,v])=>v.kind==="source"&&!v.text.startsWith("#"));
    const text=short.map(([,v])=>v.text).join("\n");
    if(text&&text.length<=180)reader.append(el("aside","ed-original",
      el("span","ed-kicker",f.creator+"　"+f.title),prose(text),proofButton(short[0][0])));
  }
  if(from){
    const conditions=Object.keys(from.off||{});
    reader.append(el("aside","ed-note",prose(from.question),references(from.refs||[]),
      from.figure&&f.figures[from.figure]?button("回看起点图版 ↗",()=>desk.figure(from.figure)):null,
      from.conditions||conditions.length?fold("重读时带入的条件",
        from.conditions?prose(from.conditions):null,
        ...conditions.map(step=>anchor("回到此前第 "+step+" 步的推理 ↗",route(f.id,from.edition,"p"+step),"ed-work"))):null,
      from.method ? anchor("← 看《"+from.method.title+"》的方法与依据",route(from.method.work,from.method.edition,"lab")) :
        anchor("← 回到提问处",route(f.id,from.edition,from.scene!=null?"p"+(from.scene+1):""))));
  }
  if(data.art){
    renderFrontispiece(reader,data.art,{parts:data.parts,index:session.position||0,
      inspect:r=>desk.inspect(r),onSelect:i=>{session.position=i;saveState();},onRead:i=>go("p"+(i+1))});
  } else reader.append(stepList());
  reader.append(el("nav","ed-actions",f.sections.length>6?anchor("沿原书再读","#routes"):null,
    data.links.length?anchor("合读远处两节","#return"):null,anchor("方法演练","#lab"),
    anchor("作品底稿","#notebook"),anchor("我的推论","#mine"),
    current.lenses?.length?button("另一种全篇读法 ↗",()=>document.getElementById("lenses")?.scrollIntoView()):null,
    data.previous?anchor("先前的读法 · "+data.previous.title,route(f.id,data.previous.id)):null,
    f.curatedRelease?anchor("精选图读 ↗",refURL()):null));
  reader.append(el("article","ed-column",prose(data.opening),prose(data.throughline)),tail("",0));
  showResearch();
  const target=/^lens-(\d+)-(\d+)$/.exec(page);
  renderLenses?.(reader,current.lenses||[],{
    initialIndex:target?Number(target[1]):undefined,state:session.lenses??={},change:saveState,
    attached:!data.lenses,
    references:f.references,figures:f.figures,art:data.art,parts:data.parts,inspect:id=>desk.inspect(id),figure:id=>desk.figure(id),
    onSave:(text,refs,context,lens)=>saveRecord(text,"",refs,null,text,context,lens),
    onMethod:()=>go("lab"),
    onExplore:(trail,lens)=>compose({whole:true,ref:trail.refs?.[0],related:trail.refs?.slice(1,4),seed:trail.question,context:trail.context,lens})
  });
  if(target)requestAnimationFrame(()=>document.getElementById(target[0])?.scrollIntoView({block:"start"}));
}
function tail(prev,next){
  const link=(hash,t)=>anchor(t,"#"+hash);
  return el("footer","ed-tail",prev===""?button("带着自己的问题读 ↗",()=>compose()):
    prev==="home"?link("home","← 全篇"):link("p"+(prev+1),"← "+data.parts[prev].title),
    next===data.parts.length?link("return","回到全篇合读 →"):
    next==="lab"?link("lab","试辨几种解释 →"):
    next==="home"?link("home","回到开篇 →"):link("p"+(next+1),data.parts[next].title+" →"));
}
function activeConditions(index) {
  const part=data.parts[index], graph=compileModel(part.graph);
  const off=new Set(getPart(index).reason?.off||[]);
  const labels=[...off].map(key=>graph.nodes.get(key)?.label).filter(Boolean);
  if(!labels.length)return "";
  return "你已暂停或质疑 "+labels.join("、")+"。这一图的「"+
    graph.nodes.get(part.graph.root).label+"」"+STATUS_LABEL[graph.run(off).get(part.graph.root)]+"。";
}
function scene(i){
  const p=data.parts[i],s=getPart(i);
  reader.append(header(num(i)+"　／　"+data.title,p.title,p.pivot));
  const conditions=el("div","ed-reading-status");
  conditions.setAttribute("aria-live","polite");
  reader.append(conditions);
  const paragraph=v=>el("div","ed-column ed-pass",prose(v.text),references(v.refs));
  const lead=paragraph(p.paragraphs[0]);
  if(data.art)renderFrontispiece(reader,data.art,{parts:data.parts,index:i,inline:lead});
  else reader.append(lead);
  renderScene(reader,p.visual,{figures:f.figures,inspect:r=>desk.inspect(r),figure:k=>desk.figure(k),state:s.visual,change:saveState});
  const q=p.quotation;
  reader.append(el("blockquote","ed-quote ed-column",
    el("div","ed-kicker",f.references[q.ref].kind==="source"?"原文节选":"精读摘录"),
    el("p","ed-excerpt",q.excerpt),q.translation?prose("研读译文　"+q.translation):null,proofButton(q.ref,q.excerpt,true)));
  for(const v of p.paragraphs.slice(1))reader.append(paragraph(v));
  const reasoning=fold("检验这一步怎样推出结论");
  const own=anchor("","#mine");
  own.setAttribute("aria-live","polite");
  function updateOwn(){
    const value=argumentStatus(data,session);
    own.textContent=value?"我的推论 · "+value+" ↗":"用本书前提提出自己的推论 ↗";
    const note=activeConditions(i);
    conditions.hidden=!note;
    conditions.replaceChildren(...(note?[prose(note+" 本页正文仍显示这份读法编成时的解释。","ed-caption"),
      button("带着这些条件重读全篇 ↗",()=>compose({whole:true,ref:p.quotation.ref}))]:[]));
  }
  updateOwn();
  reasoning.append(own);
  renderReason(reasoning,p.graph,{inspect:r=>desk.inspect(r),state:s.reason,change:()=>{saveState();updateOwn();},
    download:async ()=>{
      try{
        const res=await fetch(api+"argdown?"+new URLSearchParams({id:f.id,edition:row.id,part:i+1}));
        const text=await res.text(); if(!res.ok)throw Error(text);
        downloadable(f.id+"-"+num(i)+".argdown",text);
      }catch(e){tip(e.message);}
    }});
  reasoning.open=!!s.graphOpen;
  reasoning.ontoggle=()=>{if(reasoning.isConnected){s.graphOpen=reasoning.open;saveState();}};
  reader.append(reasoning);
  if(partTarget()?.claim)requestAnimationFrame(()=>{
    if(!reasoning.isConnected)return;
    const id=partTarget()?.claim;
    const source=reasoning.querySelector('[data-source="'+id+'"]');
    if(source)source.open=true;
    const target=source||reasoning.querySelector('[data-reason-control="rule:'+id+'"]')?.closest("li")||reasoning;
    target.scrollIntoView({block:target===reasoning?"start":"center"});
  });
  const c=p.challenge;
  reader.append(el("aside","ed-column ed-proposal",el("h2","","由此再推一步"),
    el("small","","模型提出的猜想"),prose(c.hypothesis),
    el("small","","另一种解释"),prose(c.rival),el("small","","怎样区分"),prose(c.observation),
    button("在书里继续追问 ↗",()=>compose({ref:q.ref,seed:c.hypothesis+"\n"+c.rival}))));
  const exercise=fold("换个情境试一试",prose(c.transfer),field("先写下自己的解释",s,"trial"),fold("对照一种读法",prose(c.response)));
  const material=fold("本节读了哪些材料",...p.sections.map(k=>button(sectionTitle(k),()=>desk.browse(k),"ed-work")),
    prose("细读包包含 "+p.readRefs.length+" 段材料。"+(p.imagePages?.length?"对读原页图像 PDF "+p.imagePages.join("、")+"。":""),"ed-caption"),
    reviewNote(p.review));
  const passages=fold("核对选段范围");
  passages.ontoggle=()=>{
    if(!passages.open||passages.childElementCount>1)return;
    const groups=new Map();
    for(const id of p.readRefs){
      const r=f.references[id],kind=lang[r.kind];
      if(!groups.has(kind))groups.set(kind,[]);
      groups.get(kind).push(id);
    }
    for(const [name,ids] of groups){
      passages.append(fold(name+" · "+ids.length+" 段",...ids.map(id=>{
        const r=f.references[id];
        return button(r.locator+"　"+r.text.slice(0,56)+(r.text.length>56?"…":""),()=>desk.inspect(id),"ed-work");
      })));
    }
  };
  material.append(passages);
  const links=data.links.map((l,k)=>[l,k]).filter(([l])=>[l.a,l.b].includes(i+1));
  reader.append(exercise,writebox(i,[q.ref,...p.paragraphs.flatMap(v=>v.refs)]),material);
  const ids=[q.ref,...p.paragraphs.flatMap(v=>v.refs),...p.visual.items.map(e=>e.ref),...p.graph.sources.flatMap(s=>s.refs)];
  const pages=new Set(ids.map(k=>f.references[k]?.page).filter(Boolean));
  for (const [l,lens] of (current.lenses||[]).entries()){
    const candidates=lens.movements.map((m,j)=>{
      const shared=[...new Set([...m.paragraphs,...m.visual.panels].flatMap(x=>x.refs))];
      const score=shared.reduce((s,id)=>s+(ids.includes(id)?2:pages.has(f.references[id]?.page)?1:0),0);
      return {score,m,j};
    }).sort((a,b)=>b.score-a.score);
    const match=candidates[0];
    if(match?.score)reader.append(el("aside","ed-column ed-proposal",
      el("small","","同一材料在另一种全篇读法里"),el("h2","",match.m.title),prose(match.m.visual.turn),
      anchor("从这里读《"+lens.title+"》 ↗","#lens-"+l+"-"+match.j)));
  }
  const items=(current.companions||[]).filter(x=>x.pages.some(n=>pages.has(n)));
  if(items.length){
    const related=fold("用到相同原页的精选图读");
    for (const item of items) {
      const a=anchor(item.title+" ↗",item.url,"ed-work");
      a.append(el("small","","同读 PDF "+item.pages.filter(n=>pages.has(n)).join("、")+" 页"));
      a.target="_blank";a.rel="noopener";related.append(a);
    }
    reader.append(related);
  }
  if(links.length)reader.append(el("div","ed-actions ed-related",el("small","","连到别处"),
    ...links.map(([l,k])=>button(l.title+" ↗",()=>{session.pair=k;saveState();go("return");}))));
  showResearch(i+1);
  reader.append(tail(i===0?"home":i-1,i+1));
}
function joint(){
  reader.append(header(data.title,"回到全篇"));
  const changed=Object.keys(suspended()).map(step=>Number(step)-1).filter(i=>data.parts[i]).map(activeConditions);
  if(changed.length)reader.append(el("aside","ed-reading-status",...changed.map(t=>prose(t,"ed-caption")),
    prose("下方是这份读法编成时的合读与解释。可带着这些条件另读全篇。","ed-caption"),
    button("带着这些条件重读全篇 ↗",()=>compose({whole:true}))));
  reader.append(el("div","ed-column",prose(data.returnTo)));
  const pair=data.links[session.pair||0];
  if(pair){
    const choices=el("nav","ed-pairnav");
    data.links.forEach((l,i)=>{
      const b=button(l.title,()=>{session.pair=i;saveState();render();},"ed-pair");
      b.setAttribute("aria-pressed",String(pair===l)); choices.append(b);
    });
    const comparison=el("div","ed-twins");
    for(const [k,r] of [[pair.a-1,pair.left],[pair.b-1,pair.right]]){
      const scene=data.parts[k], fragment=f.references[r];
      const model=compileModel(scene.graph),off=getPart(k).reason.off||[];
      const result=model.run(new Set(off)).get(scene.graph.root);
      const exact=scene.quotation.ref===r?scene.quotation.excerpt:"";
      const text=exact||fragment.quote||fragment.text;
      comparison.append(el("section","",anchor(num(k)+"　"+scene.title+" ↗","#p"+(k+1)),proofButton(r,exact,true),
        el("blockquote","",text),off.length?prose("你已改动此段推理。当前图中结论"+STATUS_LABEL[result]+"，合读时请重新判断这一端的作用。","ed-caption"):null));
    }
    reader.append(choices,el("div","ed-kicker",pair.relation),el("h2","",pair.title),comparison,
      el("article","ed-column",prose(pair.reading),prose(pair.ask,"ed-deck"),button("从这两处接着读 ↗",
        ()=>compose({ref:pair.left,seed:pair.ask,related:[pair.right]}))),
      writebox(null,[pair.left,pair.right]));
  }else reader.append(writebox(null,[data.parts[0].quotation.ref]));
  reader.append(reviewNote(data.review),tail(data.parts.length-1,"lab"));
}
function practice(){
  reader.append(el("div","ed-kicker",data.title+"　／　方法演练"));
  renderExperiment(reader,data.experiment,{state:session.lab,change:saveState,inspect:r=>desk.inspect(r)});
  reader.append(writebox(null,data.experiment.refs));
  if(works.length>1)reader.append(button("到另一部作品里试这个方法 ↗",transfer));
  reader.append(tail("home","home"));
}
function transfer(){
  const {body,close}=modal("试用本作的方法");
  const source={work:f.id,edition:row.id};
  const books=el("select");
  for(const w of works.filter(w=>w.id!==f.id)){
    const option=el("option","",w.title);option.value=w.id;books.append(option);
  }
  const q=el("textarea");q.value=session.labDraft?.draft||"在这部作品中，哪两种读法也可以这样区分？什么情况下这个方法会失效？";
  const err=el("p","ed-error");
  const btn=button("发送给 Codex",async()=>{
    if(!q.value.trim()){err.textContent="请写下想检验的问题。";return;}
    btn.disabled=true;
    try{
      const target=await call("edition?"+new URLSearchParams({id:books.value}));
      await submit({id:books.value,fingerprint:target.book.fingerprint,transfer:source,question:q.value,conditions:stateContext()});
      close();
    }catch(e){err.textContent=e.message;btn.disabled=false;}
  },"ed-button");
  body.append(prose(data.experiment.insight),el("label","ed-label","到哪部作品里试",books),el("label","ed-label","要检验的问题",q),
    prose("将通过已登录的 Codex 发送这项假想演练、当前条件和提问，以及目标作品的精读文字、选出的原文和图像。续读保存在目标作品的“我的思路”中。","ed-caption"),err,btn);
}
function nav(){
  const n=el("nav","ed-chapnav");n.setAttribute("aria-label","阅读次序");
  for(const [hash,t] of [["home","全篇"],...data.parts.map((a,i)=>["p"+(i+1),num(i)]),["return","合读"],["lab","演练"],...(f.sections.length>6?[["routes","原章"]]:[]),["mine","我的推论"],["notebook","作品底稿"]]){
    const b=anchor(t,"#"+hash,"ed-menuitem");
    if(hash===page||(hash.startsWith("p")&&partIndex()===Number(hash.slice(1))-1))b.setAttribute("aria-current","page");
    if(hash.startsWith("p")){b.title=data.parts[Number(hash.slice(1))-1].title;b.setAttribute("aria-label",t+" "+b.title);}
    n.append(b);
  }
  n.append(button("续问 ↗",()=>compose(),"ed-ask-link"));
  return n;
}
function available(){
  reader.append(header(f.creator+"　／　"+status(),f.title));
  if(current.stale)reader.append(prose("这份读法所依据的材料或版本已变。请回到原文或重新编创。","ed-error"),anchor("查看当前版 ↗",route(f.id)));
  const title=works.find(w=>w.id===f.id)?.question;
  if(title)reader.append(prose(title,"ed-deck"));
  reader.append(el("div","ed-actions",button("编创全篇",()=>compose({initial:true}),"ed-button"),
    button("选择问题继续读 ↗",()=>compose()),anchor("作品底稿 ↗","#notebook"),
    f.curatedRelease?anchor("打开精选图读 ↗",refURL()):null));
  const notes=f.sections.filter(s=>s.noteIds?.length);
  reader.append(prose(notes.length+" 个精读单元　·　"+Object.keys(f.figures).length+" 幅图版　·　"+f.edition,"ed-caption"));
  if(!notes.length) reader.append(prose("当前是原文索引，尚未挂接精读。可以按现有材料生成试读，或补全档案后扫描。","ed-caption"));
  if(renderOverview){
    renderOverview(reader,f,{inspect:id=>desk.inspect(id),browse:id=>desk.browse(id),figure:id=>desk.figure(id)});
    return;
  }
  reader.append(el("h2","","沿作品原来的篇章阅读"));
  for(const ch of f.chapters){
    const items=ch.sectionIds.map(id=>button(sectionTitle(id),()=>desk.browse(id),"ed-work"));
    reader.append(fold(ch.title,...items));
  }
}
function render(){
  if(!f)return;
  page=location.hash.slice(1)||"home";
  reader.replaceChildren();
  if(enhanced===false)reader.append(el("aside","ed-note",prose(compatibility,"ed-caption"),
    button("打开我的思路与导出 ↗",notebook)));
  if(!data){
    if(page==="notebook")archiveNotebook();
    else{page="home";available();}
    return;
  }
  let i=partIndex();
  if(i!=null&&!data.parts[i]){i=null;page="home";}
  if(page!=="home")reader.append(nav());
  if(i!=null){
    const claim=partTarget()?.claim;
    if(claim&&compileModel(data.parts[i].graph).nodes.has(claim)){
      const g=data.parts[i].graph;
      getPart(i).reason.focus=g.rules.find(v=>v.id===claim)?.to ||
        (g.claims.some(v=>v.id===claim)?claim:g.root);
      getPart(i).graphOpen=true;
    }
    session.position=i;scene(i);
  }
  else if(page==="return")joint();
  else if(page==="lab")practice();
  else if(page==="notebook")archiveNotebook();
  else if(page==="mine")renderMyArgument(reader,data,session,{
    read:i=>{getPart(i).graphOpen=true;saveState();go("p"+(i+1));},change:saveState,
    ask:(ids,text)=>compose({ref:ids[0],seed:text,related:ids.slice(1,4)}),save:(a,b,refs,prompt)=>saveRecord(a,b,refs,null,prompt)
  });
  else if(page==="routes")renderRoutes(reader,f,data,{
    state:session.routes??={},change:saveState,inspect:r=>desk.inspect(r),browse:id=>desk.browse(id),
    ask:(ids,text)=>compose({ref:ids[0],seed:text,related:ids.slice(1,4)}),read:i=>go("p"+(i+1))
  });
  else top();
  reader.append(el("footer","ed-foot",el("small","",f.creator+"　·　"+status()+"　·　模型读法，未经人工审定"),button("查编创依据",editionInfo)));
  document.title=(i!=null?data.parts[i].title:page==="notebook"?"作品底稿 · "+f.title:data.title)+" · 记忆宫殿";
}
function tools(){
  $("tools").replaceChildren(button("换作品",shelf),button("原文与精读",()=>desk.browse()),
    button("我的思路"+(bookmarks().length?" · "+bookmarks().length:""),notebook),button("编创",editionInfo));
}
async function open(){
  const q=new URLSearchParams(location.search);
  works=(await call("corpus")).works||[];
  const id=q.get("id") || works.find(w=>w.id===read("recent",""))?.id ||
    works.find(w=>w.composed&&w.origin==="curated-atlas")?.id ||
    works.find(w=>w.composed)?.id || works[0]?.id;
  if(!id){reader.replaceChildren(header("作品","加入第一份精读档案"),button("扫描或导入",shelf,"ed-button"));return;}
  q.set("id",id);
  current=await call("edition?"+q);
  enhanced=Array.isArray(current.lenses);
  if(enhanced){
    try{
      for(const sheet of ["notebook","lenses","overview"]){
        const file=document.createElement("link");
        file.rel="stylesheet";file.href="/reader/"+sheet+".css";
        document.head.append(file);
      }
      const [notes, lenses, overview]=await Promise.all([
        import("./notebook.js"),import("./lenses.js"),import("./overview.js")
      ]);
      ({renderNotebook,renderResearch}=notes);
      ({renderLenses}=lenses);
      ({renderOverview}=overview);
    }catch{
      enhanced=false;
    }
  }
  f=current.book;row=current.edition;data=row?.content;
  store("recent",id);
  history.replaceState(null,"",route(id,q.get("edition"),location.hash.slice(1)));
  key="session:"+id+":"+(row?.id||"archive");
  session=read(key,{parts:{},lab:{}});
  desk=evidenceDesk(f,{onAsk:enhanced?ref=>compose({ref}):null,onFigureAsk:enhanced?figure=>compose({whole:true,figure}):null,bookmarks,pin,
    recordsFor:r=>journal().filter(x=>x.fingerprint===f.fingerprint&&x.refs.includes(r)),revisit:notebook});
  tools();render();
  if(enhanced){
    const job=read("job");if(job)pending(job);
  }
}
window.addEventListener("hashchange",()=>{
  desk?.close();render();reader.focus({preventScroll:true});window.scrollTo(0,0);
});
open().catch(e=>reader.replaceChildren(header("作品","这份研读暂时无法打开"),prose(e.message),button("换作品或扫描档案",shelf,"ed-button")));
