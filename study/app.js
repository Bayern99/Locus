"use strict";
const main = document.querySelector("#main");
const exportButton = document.querySelector("#export");
const activeKey = "taosi.study.active.v1";
const prefix = "taosi.study.record.v1.";
const conditions = {baseline:"原书、深读笔记与平常的 agent",text:"文字版",visual:"空间版"};
const cohorts = {lookup:"跨书查找",criterion:"学习至达标",fixed:"固定时间后的迁移",diagnostic:"出声思考"};
const HOUR = 3600000;
let lock, run, interval, deadline, tickActive, nonce = 0;
let stale = false;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const el = id => document.getElementById(id);
function notice(msg){ el("notice").textContent = msg; }
function printDate(n){ return new Date(n).toLocaleString("zh-CN",{hour12:false}); }
function save(){
  if(!run || stale) return;
  run.updatedAt = Date.now();
  try { localStorage.setItem(prefix + run.id, JSON.stringify(run)); localStorage.setItem(activeKey,run.id); }
  catch { notice("浏览器存储不可用。请立即下载记录，随后在可持久保存的浏览器中导入。"); }
}
function log(action, data={}){
  if(!run || stale) return;
  run.events.push({seq:run.events.length+1,action,at:Date.now(),mono:Math.round(performance.now()),timeOrigin:performance.timeOrigin,
    stage:run.current?.id ?? null, ...data});
  save();
}
function plan(ticket){
  const order=ticket.order, pair=(a,b)=> order==="A" ? [a,b] : [b,a];
  const question = (id,kind="question",seconds=360)=>({id,kind,seconds});
  if(ticket.cohort==="diagnostic") return [question("demo","diagnostic",0)];
  if(ticket.cohort==="lookup") return pair("lookup-a","lookup-b").map(id=>question(id,"lookup",1200));
  const stages=[];
  if(ticket.cohort==="fixed"){
    stages.push({id:"learn-fixed",kind:"fixed",seconds:480});
    stages.push(...pair("fixed-a","fixed-b").map(id=>question(id)));
  } else {
    const ids=order==="A"?["c1","c2","c3"]:["c3","c2","c1"];
    [180,420,1200].forEach((s,i)=>{stages.push({id:"learn-"+(i+1),kind:"learn",seconds:s},question(ids[i]));});
  }
  const f=order.toLowerCase();
  return [...stages,{id:"day7",kind:"wait"},question("recall-"+f),question("delay-"+f),question("field-"+f,"near")];
}
function safeTicket(t){
  return t && t.protocol==="taosi-study-v1" && ["formal","personal","diagnostic"].includes(t.kind) &&
    Object.hasOwn(conditions,t.condition) && Object.hasOwn(cohorts,t.cohort) && ["A","B"].includes(t.order) &&
    /^[a-zA-Z0-9_-]{1,64}$/.test(t.participant) && (t.kind!=="formal" ||
      (["初识","熟悉"].includes(t.priorBand) && Number.isInteger(t.block) && t.block>0 && t.cohort!=="diagnostic"));
}
function startTicket(ticket){
  if(!safeTicket(ticket)) throw Error("分配票格式不完整。");
  if(ticket.freeze && ticket.freeze!==lock.digest) throw Error("这张票属于另一冻结版本。请用主持人保留的同版站点。");
  const f=el("setup"), fd=new FormData(f);
  if(!f.reportValidity()) return;
  const prior=Object.fromEntries(fd);
  if(prior.priorBand!==ticket.priorBand && ticket.kind==="formal") throw Error("先验分层与这张票不符。请由主持人按登记领取本层下一张票。");
  if(prior.priorExam==="是" && ticket.kind==="formal") throw Error("你已见过正式试题。请改选个人体验。");
  run={schema:"taosi-run-v1",freeze:lock.digest,teachingRelease:lock.teachingRelease,id:crypto.randomUUID(),ticket,prior,
    createdAt:Date.now(),updatedAt:Date.now(),index:0,current:null,attempts:[],events:[],day0Done:null,followup:null};
  log("enrol"); render();
}
function exportRun(){
  if(!run) return;
  log("download");
  const url=URL.createObjectURL(new Blob([JSON.stringify(run,null,2)],{type:"application/json"}));
  const a=document.createElement("a"); a.href=url; a.download="taosi-"+run.ticket.participant+"-"+run.id+"-"+run.updatedAt+".json";
  a.click(); setTimeout(()=>URL.revokeObjectURL(url),2000);
}
exportButton.addEventListener("click",exportRun);
function selectOptions(obj){return Object.entries(obj).map(([v,s])=>'<option value="'+esc(v)+'">'+esc(s)+'</option>').join("");}
function home(){
  exportButton.hidden=true; el("home-link").hidden=false;
  main.innerHTML='<h1>开始学习测试</h1><p>第一次参加请填好学习背景，再导入分配票，或选择个人体验。请留存每次下载的记录；七天后可用它接回原来的会话。</p>'+
    '<form id="setup"><label class="field"><span>此前是否读过这两本书的相关章，或研究过陶寺？</span><select name="priorBand" required><option value="">请选择</option><option value="初识">两者均无</option><option value="熟悉">读过或研究过</option></select></label>'+
    '<label class="field"><span>对陶寺墓葬的熟悉度（0 至 4）</span><select name="priorLevel" required><option value="">请选择</option>'+[0,1,2,3,4].map(n=>'<option>'+n+'</option>').join("")+'</select></label>'+
    '<label class="field"><span>是否使用过本专题的学习页面？</span><select name="priorApp" required><option value="">请选择</option><option>否</option><option>是</option></select></label>'+
    '<label class="field"><span>是否已看过本次正式考题或评分键？</span><select name="priorExam" required><option value="">请选择</option><option>否</option><option>是</option></select></label>'+
    '<label class="field"><span>凭现有知识，墓葬材料能如何支持对人的活动或身份的判断？</span><textarea name="priorModel" required placeholder="不了解可直接填写“不了解”。"></textarea></label>'+
    '<label class="field"><span>你平时怎样查资料？请写工具、agent 与可知的模型、原书或笔记。</span><input name="workflow" required placeholder="例如 PDF、全文检索、章节笔记与当前 Codex 模型。"></label></form>'+
    '<section class="panel"><h2>正式测试</h2><p>使用主持人发给你的匿名分配票。所有作答与用时先保存在本地浏览器。</p><input id="ticket" type="file" accept=".json,application/json" aria-label="导入正式分配票"></section>'+
    '<details><summary>个人体验或出声思考</summary><p>个人数据可供自己复查。出声思考使用单独材料。</p><div class="row"><label>任务 <select id="cohort">'+selectOptions(cohorts)+'</select></label><label>学习方式 <select id="condition">'+selectOptions(conditions)+'</select></label><button id="personal">开始个人体验</button></div></details>'+
    '<details><summary>从下载的记录继续</summary><p>选择上次下载的 JSON。在同一浏览器重新打开会自动续接。</p><input id="restore" type="file" accept=".json,application/json" aria-label="导入已有记录"></details>';
  el("personal").onclick=()=>guard(()=>{const diagnostic=el("cohort").value==="diagnostic";startTicket({protocol:"taosi-study-v1",participant:"personal-"+crypto.randomUUID().slice(0,8),kind:diagnostic?"diagnostic":"personal",cohort:el("cohort").value,condition:el("condition").value,order:crypto.getRandomValues(new Uint8Array(1))[0]%2?"B":"A"});});
  el("ticket").onchange=e=>readFile(e,t=>{if(t.kind!=="formal") throw Error("请使用主持人的正式分配票。");startTicket(t);});
  el("restore").onchange=e=>readFile(e,restore);
}
async function guard(fn){ try {await fn();} catch(err){notice(err.message || String(err));} }
function readFile(event,fn){const file=event.target.files[0]; if(file)guard(async()=>{await fn(JSON.parse(await file.text()));});}
function restore(r){
  if(r.schema!=="taosi-run-v1" || r.freeze!==lock.digest || r.teachingRelease!==lock.teachingRelease || !safeTicket(r.ticket) || !Array.isArray(r.events) ||
    !Array.isArray(r.attempts) || !/^[a-f0-9-]{36}$/i.test(r.id) || !Number.isInteger(r.index) || r.index<0 ||
    r.index>plan(r.ticket).length) throw Error("记录不可读取或与本轮冻结版本不符。");
  const stored=JSON.parse(localStorage.getItem(prefix+r.id)||"null");
  if(stored){
    for(const field of ["attempts","events"]){
      const n=Math.min(stored[field].length,r[field].length);
      if(JSON.stringify(stored[field].slice(0,n))!==JSON.stringify(r[field].slice(0,n)))
        throw Error("这份导出与本机记录已分叉。两份原件都应保留，请由主持人核对后续接。");
    }
    if(stored.index>r.index || stored.updatedAt>r.updatedAt) r=stored;
  }
  run=r; stale=false;log("restore");render();
}
function finishStage(outcome){
  if(!run?.current || stale) return;
  const q=plan(run.ticket)[run.index], c=run.current, now=Date.now();
  const raw=Math.max(0,now-c.start);
  const reading = q.kind==="fixed" || q.kind==="learn";
  const active = reading ? (c.readyAt ? Math.max(0,now-c.readyAt) : 0) : raw;
  const duration=q.seconds? Math.min(q.seconds*1000,active):active;
  log("finish",{outcome,elapsedMs:duration,wallMs:raw});
  run.attempts.push({...c,outcome,end:now,elapsedMs:duration,wallMs:raw});
  run.index++;run.current=null;
  if(plan(run.ticket)[run.index]?.kind==="wait") run.day0Done=now;
  save();render();
}
function sortFocus(){const h=main.querySelector("h1");if(h){h.tabIndex=-1;h.focus({preventScroll:true});}window.scrollTo(0,0);}
function handBackDevice(){
  exportRun();localStorage.removeItem(activeKey);run=null;render();
}
function gate(){
  const early=run.day0Done+156*HOUR,late=run.day0Done+180*HOUR;
  main.innerHTML='<h1>七日后再来</h1><p>当天作答已保存。请下载记录，在约一周后返回，回忆期间先关闭资料。</p><p>预约时间 <strong>'+printDate(early)+' 至 '+printDate(late)+'</strong></p>'+
   '<label class="field"><span>离开后是否又学习或回查了此专题？</span><select id="restudied"><option value="">请选择</option><option>否</option><option>是</option><option>不确定</option></select></label>'+
   '<div class="row"><button class="primary" id="return">进入无辅助重建</button><button id="leave">下载并暂离</button></div><p class="hint" id="gate-state"></p>';
  el("leave").onclick=handBackDevice;
  function update(){const now=Date.now();el("return").disabled=now<early;el("gate-state").textContent=now<early?"预约窗口开启后可作答。":now>late?"已过主分析窗口；仍可提交，记录将标为过窗。":"已到回访时间。";}
  update();interval=setInterval(update,1000);
  el("return").onclick=()=>{if(Date.now()<early || !el("restudied").value){notice("请在回访窗口开始后填写复习情况。");return;}run.followup={at:Date.now(),restudied:el("restudied").value,inWindow:Date.now()<=late};log("return",run.followup);run.index++;save();render();};
}
function finish(){
  main.innerHTML='<h1>记录已保存</h1><p>本会话已完成。请下载完整 JSON，交给主持人或用于个人复盘。题目将在独立审阅后评分。</p><div class="row"><button class="primary" id="take">下载完整记录</button><button id="new">返回登记</button></div>';
  el("take").onclick=exportRun;el("new").onclick=handBackDevice;
}
const typeTitle={lookup:"跨书查找",learn:"自主学习",fixed:"八分钟学习",question:"闭卷作答",near:"同遗址附测",diagnostic:"出声思考"};
function ready(step){
  const minute=step.seconds ? "本阶段最长 "+(step.seconds/60)+" 分钟。" : "";
  const instruction={lookup:"看到问题后可以使用分配给你的资料。找到足够依据时先标记，再写下答案。",learn:"学习四站所讨论的组合、位置、定级与角色。准备好后可提早结束这轮阅读。",fixed:"学习组合、位置、定级与角色之间的联系。八分钟到时自动收起材料。",question:"开始前关闭书、笔记、学习页、搜索与 agent。独立作答。",near:"这张卡用于考察能否处理同遗址的另一个墓例。请如实登记是否见过。",diagnostic:"请一边阅读一边说出你的想法，主持人可询问你在哪一步停住。"}[step.kind];
  main.innerHTML='<p class="meta">'+esc(cohorts[run.ticket.cohort])+' · '+esc(conditions[run.ticket.condition])+'</p><h1>'+typeTitle[step.kind]+'</h1><p>'+instruction+' '+minute+'</p><button id="begin" class="primary">开始本阶段</button>';
  el("begin").onclick=()=>guard(async()=>{el("begin").disabled=true;let item;try{item=await getItem(step);}catch(e){el("begin").disabled=false;throw e;}run.current={id:step.id,kind:step.kind,start:Date.now(),readyAt:null,answer:"",seen:"",aid:"",notes:[],marks:[],reloaded:false};log("start");draw(step,item);});
}
const materialKinds=["lookup","learn","fixed"];
async function getItem(step){
  if(["learn","fixed"].includes(step.kind)) return null;
  const res=await fetch("items/"+encodeURIComponent(step.id)+".json",{cache:"no-store"});
  if(!res.ok) throw Error("题目暂时无法读取，重新打开本页可重试；计时将在题目打开后开始。");
  return res.json();
}
function materialURL(){
  const to=run.ticket.condition==="baseline"?"/baseline":"../";
  const u=new URL(to,location.href);
  if(run.ticket.condition!=="baseline") u.searchParams.set("mode",run.ticket.condition);
  u.searchParams.set("release",run.teachingRelease);u.searchParams.set("study","1");u.searchParams.set("run",run.id);
  return u.href;
}
function readyResource(){
  const c=run?.current;
  if(!c || c.readyAt || !materialKinds.includes(c.kind)) return;
  c.readyAt=Date.now();
  log("material-visible",{loadMs:Math.max(0,c.readyAt-c.start)});
}
function draw(step,item){
  if(stale) return;
  const c=run.current, external=materialKinds.includes(step.kind), isStudy=["fixed","learn"].includes(step.kind);
  main.innerHTML='<p class="meta">'+esc(typeTitle[step.kind])+' · <span class="clock" id="clock"></span></p><h1>'+esc(item?.title || typeTitle[step.kind])+'</h1>'+
   (item?'<p class="material">'+esc(item.material)+'</p><p>'+esc(item.question)+'</p>':'<p>从组合、位置与定级回到人的角色。请在材料区完成这轮学习。</p>')+
   (external?'<iframe id="reading" title="本条件的学习或查找资料"></iframe>':'')+
   (step.kind==="lookup"?'<div class="row"><button id="mark">已定位足够依据</button><span class="hint" id="marked"></span></div>':'')+
   (!isStudy?'<label class="field"><span>你的作答</span><textarea id="answer" placeholder="写下能为自己的判断辩护的依据。"></textarea></label>':'')+
   (item?.novel?'<label class="field"><span>此前是否见过这份具体材料？</span><select id="seen"><option value="">请选择</option><option>否</option><option>是</option><option>不确定</option></select></label>':'')+
   (!external && step.kind!=="diagnostic"?'<label class="field"><span>作答时是否回查、获得提示或使用助手？</span><select id="aid"><option value="">请选择</option><option>否</option><option>是</option></select></label>':'')+
   '<div class="row">'+(step.kind!=="fixed"?'<button class="primary" id="submit">'+(isStudy?"结束本轮阅读":"提交作答")+'</button>':'<span>八分钟到时自动收卷。</span>')+'<button id="fail">无法完成本阶段</button></div>'+
   '<details><summary>记录提示、外部回查或中断</summary><div class="row"><select id="noteType" aria-label="记录类型"><option value="revisit">回查</option><option value="hint">提示</option><option value="agent">平常的 agent</option><option value="interruption">计时中断</option><option value="other">其他</option></select><input id="manual" aria-label="补充说明" placeholder="填写页码、提问内容、模型、等待或中断原因，可多次记录。"><button id="record">记下</button></div></details>';
  if(external){const frame=el("reading");frame.addEventListener("load",()=>log("resource-ready",{phase:step.id}));frame.src=materialURL();}
  if(el("answer")){el("answer").value=c.answer;el("answer").oninput=e=>{c.answer=e.target.value;save();};}
  for(const id of ["seen","aid"]){if(el(id)){el(id).value=c[id];el(id).onchange=e=>{c[id]=e.target.value;save();};}}
  if(el("mark")){const mark=()=>{el("marked").textContent=c.marks.length?"最后标记在开始后 "+Math.round((c.marks.at(-1)-c.start)/1000)+" 秒":"尚未标记";};mark();el("mark").onclick=()=>{c.marks.push(Date.now());log("evidence-located");mark();};}
  el("record").onclick=()=>{const detail=el("manual").value.trim(),action=el("noteType").value;if(!detail){notice("请写下这次情况。");return;}c.notes.push({action,detail,at:Date.now()});log("manual",{category:action,detail});el("manual").value="";notice("已记下。");};
  if(el("submit")) el("submit").onclick=()=>{
    if(isStudy && !c.readyAt){notice("请等资料成功显示，再结束本轮阅读。");return;}
    if(step.seconds && Date.now()>=(isStudy?c.readyAt:c.start)+step.seconds*1000){tick();return;}
    if(!isStudy && (!c.answer.trim() || (item?.novel && !c.seen) || (el("aid") && !c.aid))){notice("请写下作答并完成本题的情况登记；无法作答可选“无法完成本阶段”。");return;}
    finishStage("submitted");};
  el("fail").onclick=()=>{const reason=window.prompt("请简述无法完成的原因，取消可继续。"); if(reason!==null && reason.trim()){c.reason=reason.trim();finishStage("failed");}};
  let alarmSet=false;
  function tick(){
    if(stale || !run?.current || run.current!==c) return;
    if(external && !c.readyAt){
      const doc=el("reading")?.contentDocument;
      const ready=run.ticket.condition==="baseline" ? doc?.querySelector("#catalog article a") : doc?.querySelector("#topic-title");
      if(ready && (run.ticket.condition==="baseline" || (ready.textContent.trim() && !ready.textContent.includes("载入") && !ready.textContent.includes("打开中")))) readyResource();
      if(isStudy && !c.readyAt){
        el("clock").textContent="正在打开本版资料…";
        if(Date.now()-c.start>30000){c.reason="30 秒内未成功加载本版资料";finishStage("failed");}
        return;
      }
    }
    const origin=isStudy?c.readyAt:c.start;
    if(step.seconds && !alarmSet){
      alarmSet=true;deadline=setTimeout(tick,Math.max(0,origin+step.seconds*1000-Date.now())+1);
    }
    const spent=Math.max(0,Date.now()-origin),remain=step.seconds?Math.max(0,step.seconds*1000-spent):spent;
    el("clock").textContent=(step.seconds?"剩余 ":"经过 ")+Math.floor(remain/60000)+" 分 "+(Math.floor(remain/1000)%60)+" 秒";
    if(step.seconds && remain===0) finishStage(isStudy?"budget-ended":"timeout");}
  clearInterval(interval);clearTimeout(deadline);tickActive=tick;interval=setInterval(tick,250);tick(); sortFocus();
}
async function render(){
  const serial=++nonce;clearInterval(interval);clearTimeout(deadline);tickActive=null;notice("");
  if(!run){home();return;}exportButton.hidden=false;el("home-link").hidden=true;
  const step=plan(run.ticket)[run.index];
  if(!step){finish();return;}
  if(step.kind==="wait"){gate();return;}
  if(!run.current){ready(step);return;}
  try{const item=await getItem(step);if(serial===nonce)draw(step,item);}
  catch(e){main.textContent=e.message;notice("保留当前进度，重新载入可继续。");}
}
const bc=typeof BroadcastChannel!=="undefined"?new BroadcastChannel("palace-study"):null;
if(bc)bc.onmessage=({data})=>{if(!run?.current || !materialKinds.includes(run.current.kind) || data?.type!=="study-event" || data.run!==run.id) return;if(data.action==="open")readyResource();log("resource",{activity:String(data.action??""),place:String(data.place??""),evidence:String(data.evidence??"")});};
document.addEventListener("visibilitychange",()=>{if(run?.current)log("visibility",{state:document.visibilityState});if(!document.hidden)tickActive?.();});
window.addEventListener("focus",()=>tickActive?.());
window.addEventListener("storage",e=>{if(!run || stale || e.key!==prefix+run.id || !e.newValue) return;stale=true;clearInterval(interval);main.innerHTML="<h1>这份会话已在另一个窗口打开</h1><p>请只保留最新的窗口。如需在这里继续，先关闭另一个窗口，再刷新。</p>";exportButton.hidden=true;});
window.addEventListener("pagehide",()=>{if(run?.current)log("pagehide");});
(async()=>{
 try{
  const res=await fetch("lock.json",{cache:"no-store"});if(!res.ok) throw Error("尚未读取冻结版本，请从本地服务启动。");lock=await res.json();
  const id=localStorage.getItem(activeKey);
  if(id){const s=localStorage.getItem(prefix+id);if(s){run=JSON.parse(s);if(run.freeze!==lock.digest){main.innerHTML="<h1>已有记录属于另一版</h1><p>下载旧记录后，请在同版站点复测。开始新版请先留存原件。</p><button id='archive'>下载旧记录并开始新登记</button>";el("archive").onclick=()=>{exportRun();localStorage.removeItem(activeKey);run=null;render();};return;}if(run.current){run.current.reloaded=true;log("resume-active");}}}
  render();
 }catch(e){main.textContent=e.message;}
})();
