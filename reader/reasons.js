import {model} from "./logic.js";
import {button, modal, draw, examine} from "./plates.js";
import {journal} from "./journal.js";
import {personalRule} from "./personal-rule.js";
import {el, chip, status, flow, field, plateView, setsView, contrastView, phrasesView, ratio} from "./reason-views.js";

let shelf;
function privateControl(node) {node.dataset.trialHide=""; return node;}
const chapter=r=>r.section.startsWith("ch")?"第 "+Number(r.section.slice(2,4))+" 章":"尾注";
const pages=(refs,ids)=>[...new Set(ids.map(k=>refs[k].p))];

export async function reasonView(root, env, state) {
  const {work, release, go, notify}=env;
  shelf ??= journal("reason-"+work.id,work.sourceId,notify);
  const view=el("section","reason","正在核对本机原件…");
  root.replaceChildren(view);
  async function api(url,fields={}) {
    const r=await fetch("/api/"+url,{method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({id:work.id,release,...fields})});
    if(!r.ok) throw Error(await r.text());
    return r.json();
  }
  const open=(key,more={})=>go({view:"reason",key,...more});
  try {
    const catalog=await api("reason/list");
    if(!view.isConnected)return;
    const recent=shelf.entries("run").reverse();
    function request(initial={}) {
      const {body}=modal("在这部作品里检验新解释","reason-form");
      const section=el("select");
      section.add(new Option("从整部作品选页",""));
      catalog.sections.forEach(s=>section.add(new Option(chapter({section:s.id})+" · "+s.title+" · PDF "+s.pages[0],s.id)));
      section.value=initial.section||"";
      const text=el("textarea");text.rows=3;text.maxLength=1200;
      text.placeholder="也可以只选一节，让系统找出值得追问的问题。";
      text.value=initial.question||"";
      const extra=el("input");extra.value=(initial.extra||[]).join(" ");
      extra.placeholder="最多 6 页，空格分隔";
      const feedback=el("p");feedback.setAttribute("role","status");
      const start=button("发送给 Codex，生成并复核",async()=>{
        const fields={section:section.value,question:text.value.trim(),
          extra:extra.value.trim().split(/[\s,，、]+/).filter(Boolean).map(Number),parent:initial.parent};
        start.disabled=true;
        try{
          const {key}=await api("reason/start",fields);
          shelf.append("run",{result:key,fields,title:fields.question||section.selectedOptions[0].text});
          if(body.isConnected)open(key);
        } catch(err) {feedback.textContent=err.message;start.disabled=false;}
      },"r-action");
      body.append(el("label","","精读起点",section),el("label","","问题或你想检验的判断",text),
        el("label","","补入 PDF 物理页",extra),
        el("p","r-muted","会把这里的文字、本作的精读目录与选中原页交给本机已登录的 Codex。生成、复核、原句对读与思想实验可能需要十几分钟。选好页后可以先读原文。关掉页面可从「换问题」回来。"),
        start,feedback);
    }
    function choose(){
      const {body}=modal("检验哪一个解释？","reason-form");
      const row=(title,action)=>body.append(button(title+"　→",action,"reason-entry"));
      for(const e of catalog.examples) row(e.title,()=>open(e.id));
      row("从一节或自己的判断开始",()=>request());
      if((work.features||[]).includes("reasonTrial"))row("同书试读 · 随机分配读法",()=>go({view:"reason-trial"}));
      if(recent.length)body.append(el("h3","","本机生成记录"));
      recent.forEach(e=>row(shelf.draft("title/"+e.result)||e.title,()=>open(e.result)));
    }
    const key=state.key||catalog.examples.find(e=>!e.parent)?.id||catalog.examples[0]?.id;
    if(state.section||!key)request({section:state.section});
    const header=el("div","r-actions",button("换问题 ⌄",choose),button("＋ 新问题",()=>request(),"r-new"));
    privateControl(header);
    view.replaceChildren(header);
    if(!key) return;
    const phase=el("div","r-phase");view.append(phase);
    while(view.isConnected){
      let data;
      try {data=await api("reason/status",{key});}
      catch(e) {
        phase.textContent=e.message;
        view.append(button("检查选页并重新生成",()=>request(recent.find(r=>r.result===key)?.fields),"link"));
        return;
      }
      if(!view.isConnected)return;
      if(data.restart){
        phase.textContent=data.error;
        const fields=recent.find(r=>r.result===key)?.fields||data.selection;
        const retry=button("把原页和初稿交给 Codex 重新复核",async()=>{
          retry.disabled=true;
          try {
            const next=await api("reason/start",{restart:key});
            shelf.append("run",{result:next.key,title:data.selection.question||data.selection.section,fields});
            if(view.isConnected)open(next.key);
          }catch(e){retry.disabled=false;notify(e.message);}
        },"r-action");
        view.append(el("div","r-panel-tools",retry,button("重新选材",()=>request(fields),"link")),
          el("small","","保留原稿和本次记录，换用本机 Codex 的 gpt-6.2-sol 复核。"));
        return;
      }
      if(!data.phase){
        if(state.version&&state.version!==data.version)throw Error("这份解释已变动，请从换问题重新打开。");
        if(!data.review)shelf.save("title/"+key,data.answer.title);
        const children=[...catalog.examples,...recent.map(r=>({id:r.result,parent:r.fields.parent,
          title:shelf.draft("title/"+r.result)||r.title}))].filter(r=>r.parent?.key===key&&r.parent.version===data.version);
        display(view,{...env,key,header,api,open,request,children},data,state);
        return;
      }
      if(phase.dataset.phase!==data.phase) {
        phase.dataset.phase=data.phase;
        phase.replaceChildren(el("h2","",data.phase+"…"));
        if(data.pages) {
          const jump=el("div","r-pages");
          for(const p of data.pages)jump.append(button("PDF "+p+" ↗",()=>env.openPage(p),"link"));
          phase.append(el("p","",data.reason||"选页已完成"),jump);
        }
      }
      await new Promise(resolve=>setTimeout(resolve,2500));
    }
  } catch (e) {view.append(el("p","",e.message));}
}

function display(view,app,result,state) {
  const {answer:ans, refs, version, selection}=result;
  const {work,openPage,key,open,header}=app;
  const m=model(ans);
  const label=id=>m.nodes.get(id).label;
  const steps={
    flow:["推论图",flow],
    ...(result.illustration&&!app.plain && {plate:[key==="routes"?"读贡道图":"原图细读",plateView]}),
    field:[ans.field.form==="时序"?"沿时间读":"材料对照",field],
    ...(result.phrases && {phrases:["原句对读",phrasesView]}),
    sets:["最少依据",setsView],
    contrast:["分辨两种解释",contrastView],
  };
  const numeric=(work.features||[]).includes("ratio:"+key);
  const saved={};
  if(numeric) steps.ratio=["听奏比",(_,box)=>ratio(box,saved)];
  const first=ans.challenges.find(c=>m.nodes.get(c.target).from).target;
  const initial=Object.hasOwn(steps,state.mode)?state.mode:state.at?"flow":
    steps.plate?"plate":numeric?"ratio":result.parent&&steps.phrases?"phrases":"flow";
  const v={m,work,openPage,result,ans,plain:app.plain,label,off:new Set(),values:m.run(),
    focus:first,mode:initial,pick,change,switchMode,setFocus:ans.root,connect,
    setTarget(id){v.setFocus=id;},
    reveal(){v.revealed=true;},
    choice(key){v.response=key;shelf.append("contrast",{versionId:version,question:result.contrast.question,choice:key});}};
  const audit=button((result.review?"项目已核读":"模型复核稿 · 待核读")+"　"+selection.pages.length+" 页 ↗",inspect,"r-trace");
  const log=privateControl(button("我的判断",history,"r-log"));
  header.prepend(log);
  const top=el("div","reason-top",el("h1","",ans.title),header);
  const blurb=el("p","reason-lead");
  const tabs=el("div","reason-tabs");
  for(const [mode,[title]] of Object.entries(steps)){
    const btn=button(title,()=>switchMode(mode));
    btn.dataset.mode=mode;
    tabs.append(btn);
  }
  const changes=el("section","reason-changes");
  changes.setAttribute("aria-live","polite");
  const stage=el("section","reason-stage");
  const panel=el("aside","reason-panel");
  const workbench=el("div","reason-workbench",stage,panel);
  const next=privateControl(el("div","reason-next",el("small","","继续追问"),
    button(ans.next+" →",()=>follow(ans.root,ans.next),"link")));
  const slot=privateControl(el("div"));
  const personal=personalRule(v,slot,{key,version,shelf,follow});
  view.replaceChildren(top,blurb,el("div","reason-bar",tabs,audit),slot,changes,workbench,next);
  for(const child of app.children) {
    next.before(privateControl(el("div","reason-next",el("small","","由「"+label(child.parent.target)+"」追问"),
      button(child.title+" →",()=>open(child.id),"link"))));
  }
  const prior=result.parent;
  if(prior) top.before(el("p","r-muted",button("← "+prior.title,()=>open(prior.key,{at:prior.target,version:prior.version}),"link"),
    "　上次的读法　"+prior.detail));
  if(result.stage) blurb.after(el("div","r-stage-link",el("small","",result.stage.note),
    button(result.stage.label+" →",()=>open(result.stage.key,result.stage.at?{at:result.stage.at}:{mode:"phrases"}),"link")));
  const further=result.further?.[0];
  if(further) {
    const add=el("details","r-extension",el("summary","","从未用段落补读 · "+further.title),
      el("small","","模型提出的"+further.kind+" · 暂未计入图中的理由"),
      el("p","",further.observation),el("p","",further.link),el("p","r-muted",further.limit));
    citations(further.refs,add);
    add.append(button("对看「"+label(further.target)+"」",()=>switchMode("flow",further.target),"link"),
      button("用这几段继续检验 →",()=>app.request({
        question:"请核查这一读法，并区分实际互证与类比。「"+further.link+"」"+further.limit,
        extra:pages(refs,[...further.refs,...anchors(further.target)]).slice(0,6),
        parent:{key,version,target:further.target}
      }),"link"));
    blurb.after(add);
  }
  let observer;
  let width=0;
  function render(){
    for(const b of tabs.children)b.setAttribute("aria-pressed",b.dataset.mode===v.mode);
    if(!v.off.size) blurb.textContent=ans.lead;
    else {
      const before=el("details","r-before",el("summary","","查看原先的完整解释"),el("p","",ans.lead));
      blurb.replaceChildren(before);
    }
    stage.replaceChildren();
    stage.dataset.mode=v.mode;
    steps[v.mode][1](v,stage);
    results();
    personal.render();
    detail();
  }
  function pick(id) {
    v.focus=id;render();
    if(window.innerWidth<=850 || panel.getBoundingClientRect().top < -110)
      panel.scrollIntoView({block:"start"});
  }
  function switchMode(mode,id){
    v.mode=mode;
    v.focus=id || (mode==="sets"?ans.root:mode==="ratio"?"ca":mode==="phrases"?result.phrases.target:
      mode==="plate"?result.illustration.spots[v.spotIndex||0].id:
      mode==="contrast"?result.contrast?.target||ans.root:mode==="field"?result.illustration?.spots[0].id||ans.sources[0].id:v.focus);
    render();
  }
  function change(ids,disable){
    ids.forEach(id=>disable?v.off.add(id):v.off.delete(id));
    v.values=m.run(v.off);
    render();
    if(window.innerWidth<=850 || tabs.getBoundingClientRect().top<0)
      (v.off.size?changes:tabs).scrollIntoView();
  }
  function results() {
    changes.hidden=!v.off.size;
    if(changes.hidden)return;
    const toggles=el("div","r-controls",el("b","","当前假设"));
    for(const id of v.off) toggles.append(button(action(id)+" · "+label(id)+"　×",()=>change([id],false),"off-tag"));
    toggles.append(button("全部还原",()=>change([...v.off],false),"link"));
    const outcome=el("div","r-outcome");
    for(const value of [0,1,2]) {
      const list=ans.claims.filter(n=>v.values.get(n.id)===value);
      if(list.length) {
        const group=el("div","",el("strong","",["缺完整理由","有争议","仍有理由"][value]));
        group.dataset.value=value;
        for(const n of list) {
          const b=chip(v,n.id);
          const routes=m.incoming.get(n.id);
          if(value===2&&routes.some(r=>v.values.get(r.id)!==2)){
            b.append(el("em",""," ← "+routes.filter(r=>v.values.get(r.id)===2).map(r=>r.label).join("、")));
          }
          group.append(b);
        }
        outcome.append(group);
      }
    }
    changes.replaceChildren(toggles,outcome,el("small","","按图中条件推演。缺少理由时暂缓判断，不能据此断言相反的结论。"));
  }
  function action(id){
    return m.incoming.has(id)?"质疑判断":m.nodes.get(id).from?"暂停推法":"撤下材料";
  }
  function anchors(id){
    const ids=m.ancestors(id);
    return [...new Set([...ids].flatMap(k=>m.nodes.get(k).refs||[]))];
  }
  function citations(ids,container) {
    if(!ids.length)return;
    const nav=el("div","r-pages");
    for(const p of pages(refs,ids)) {
      const first=refs[ids.find(k=>refs[k].p===p)];
      nav.append(button("PDF "+p+" ↗",()=>openPage(p,first.q),"link"));
    }
    const quotes=el("details","r-quotes",el("summary","","逐句核对 · "+ids.length+" 处"));
    for(const k of ids) {
      const r=refs[k];
      quotes.append(el("blockquote","",r.q),button(chapter(r)+" · PDF "+r.p+" ↗",()=>openPage(r.p,r.q),"link"));
    }
    container.append(nav,quotes);
  }
  function detail(){
    const {focus:id,off,values}=v;
    const node=m.nodes.get(id), rule=node.from, claim=m.incoming.has(id);
    const value=values.get(id);
    const state=el("span","r-state",off.has(id)&&!claim?"已暂停":status[value]);state.dataset.value=value;
    const back=button("↑ 回图上",()=>tabs.scrollIntoView(),"to-stage link");
    panel.replaceChildren(el("div","r-panel-head",el("small","",node.kind||"推法"),state,back),el("h2","",node.label),
      el("p","r-detail",node.detail||node.warrant));
    const toggle=button(off.has(id)?"还原这一项":action(id),()=>change([id],!off.has(id)),"r-action");
    panel.append(el("div","r-panel-tools",toggle,privateControl(button("写我的判断",()=>write(id),"link"))));
    panel.append(privateControl(button("用这些前提推一步 ＋",()=>personal.edit(id,true),"link")));
    if(numeric&&id==="ca"&&v.mode!=="ratio")
      panel.append(button("用两场演出试算 →",()=>switchMode("ratio"),"link"));
    if(id===result.phrases?.target&&v.mode!=="phrases")
      panel.append(button("对照原文的两个说法 →",()=>switchMode("phrases"),"link"));
    if(claim&&v.mode!=="sets")
      panel.append(button(value<2?"最少还原哪几项？":"最少保留哪些依据？",()=>{switchMode("sets",id);tabs.scrollIntoView();},"link"));
    function children(name, ids) {
      if(!ids.length)return;
      const nodes=el("div","reason-options");
      for(const k of ids) nodes.append(chip(v,k));
      panel.append(el("h4","",name),nodes);
    }
    if(rule)children(rule.length>1?"以下前提要合用":"前提",rule);
    if(claim)children(m.parents(id).length>1?"这些推法可择一":"依据这一步",m.parents(id));
    children(rule?"支持的判断":"用在这些推法",rule?[node.to]:ans.rules.filter(r=>r.from.includes(id)).map(r=>r.id));
    const objections=ans.challenges.filter(c=>c.target===id);
    for(const c of objections){
      const test=el("details","r-test",el("summary","","怎样分辨？"),el("p","",c.test));
      citations(c.refs,test);
      panel.append(el("section","objection",el("h3","",c.label),el("p","",c.why),test));
    }
    if(id===ans.root)panel.append(el("h4","","还不能推到哪一步"),el("p","",ans.boundary));
    const cited=node.refs||[];
    citations(cited,panel);
    const plates=result.figures.filter(f=>pages(refs,cited).includes(f.p));
    if(plates.length&&!v.plain){
      const strip=el("details","r-figs",el("summary","","同页图版 · "+plates.length+" 幅"));
      for(const f of plates){
        const b=button("",()=>examine(work.book,result.illustration?.p===f.p?result.illustration:f,openPage),"r-mini");
        const canvas=el("canvas");
        b.append(canvas,el("small","",f.caption));draw(canvas,work.book,f);strip.append(b);
      }
      panel.append(strip);
    }
    const saved=shelf.entries("thought").filter(e=>e.versionId===version&&e.target===id).at(-1);
    if(saved)panel.append(privateControl(el("section","objection",el("h4","","我上次的判断"),el("p","",saved.note),
      button("复原当时条件",()=>restore(saved),"link"))));
    for(const child of app.children.filter(r=>r.parent.target===id))
      panel.append(privateControl(button("已追问 · "+child.title+" →",()=>open(child.id),"link")));
    panel.append(privateControl(button("带这一步回原书再问 →",()=>follow(id,saved?.note),"link")));
  }
  function inspect(){
    const {body}=modal("取材与核读","reason-form");
    if(selection.question)body.append(el("h3","","起初的问题"),el("p","",selection.question));
    body.append(el("h3","","选页理由"),el("p","",selection.reason));
    const p=el("div","r-pages");
    selection.pages.forEach(i=>p.append(button("PDF "+i+" ↗",()=>openPage(i),"link")));
    body.append(p,el("h3","","核读范围"),el("p","",result.review||"模型已换会话检查所选原文。解释、质疑和假想情境仍需读者核读。"),
      el("small","","本次版本 "+version));
    if(result.phraseError)body.append(el("p","","原句对读未采用。"+result.phraseError));
    if(result.furtherError)body.append(el("p","","补读未采用。"+result.furtherError));
    const audit=result.audit;
    if(!audit)return;
    body.append(el("h4","","模型检查初稿 · "+audit.findings.length+" 项修订意见"),
      el("p","r-muted","下面是第二个会话回读所选原文时提出的意见。当前解释可能已有进一步修改。"));
    for(const f of audit.findings) {
      const old=["sources","claims","rules","challenges"].flatMap(k=>audit.draft[k]).find(n=>n.id===f.target);
      const txt=old?.detail||old?.warrant||old?.why||audit.draft[f.target]?.note||audit.draft[f.target];
      const d=el("details","r-revision",el("summary","",old?.label||"整体解释"),el("small","","初稿"),
        el("p","",String(txt||"")),el("small","","复核时发现"),el("p","",f.why));
      citations(f.refs,d);
      body.append(d);
    }
  }
  function follow(id,text="",premises=[id]){
    const n=m.nodes.get(id);
    const changed=[...v.off].map(k=>action(k)+"「"+label(k)+"」").join("，");
    const original="原先的解释是「"+(n.detail||n.warrant)+"」。";
    const body=text||"请回到原书检查有没有更有力的解释或反例。";
    const intro=original+(changed?"我试过"+changed+"。":"");
    const question=(intro.length+body.length<=1200?intro:original.length+body.length<=1200?original:"")+body;
    const lists=premises.map(anchors);
    const keys=[...lists.map(list=>list[0]),...lists.flat()];
    app.request({question,extra:pages(refs,keys).slice(0,6),parent:{key,version,target:id}});
  }
  function restore(e){
    if(e.type==="personal-rule")personal.restore(e);
    v.off=new Set(e.off);v.values=m.run(v.off);
    switchMode("flow",e.target);
  }
  function history(){
    const {body,dialog}=modal("我在本作中改过哪些判断","reason-form");
    const entries=shelf.entries().filter(e=>["thought","personal-rule"].includes(e.type)).reverse();
    if(!entries.length) body.append(el("p","","先在图上选一项，点「写我的判断」。"));
    for(const e of entries) {
      const d=el("div","r-entry",el("small","",e.title+" · "+(e.label||"我的推论")+" · "+new Date(e.time).toLocaleDateString()),
        el("p","",e.note||e.conclusion),el("p","r-muted",e.change||e.test||""));
      d.append(button("复原当时条件",()=>{
        dialog.close();
        if(e.versionId===version)restore(e);
        else open(e.reading,{version:e.versionId,thought:e.key});
      },"link"));
      body.append(d);
    }
    body.append(button("导出本作推演记录",shelf.download,"r-action"));
  }
  async function connect(a,b,question){
    try{
      const pair=await Promise.all([a,b].map(k=>app.api("atlas/passage",refs[k])));
      app.notes.edit(...pair,question);
    }catch(e){app.notify(e.message);}
  }
  function write(id) {
    const {body,dialog}=modal("我的判断 · "+label(id),"reason-form");
    const note=el("textarea"),test=el("textarea");
    note.rows=3;test.rows=2;
    const slot=version+"/"+id;
    const draft=shelf.draft(slot);
    note.value=draft?.note||"";test.value=draft?.change||"";
    const input=()=>({note:note.value.trim(),change:test.value.trim()});
    note.oninput=test.oninput=()=>shelf.save(slot,input());
    const info=el("p","r-muted","保存时一并记录你正在用的材料和质疑。");
    const keep=()=>{
      if(!note.value.trim()) {note.focus();info.textContent="先写下你的判断。";return false;}
      shelf.append("thought",{...input(),title:ans.title,label:label(id),reading:key,versionId:version,target:id,
        off:[...v.off],values:Object.fromEntries(v.values),refs:anchors(id)});
      shelf.save(slot,{});dialog.close();render();return true;
    };
    body.append(el("label","","你的解释和理由",note),el("label","","看到什么会改判？",test),info,
      el("div","r-panel-tools",button("保存这次判断",keep,"r-action"),
        button("保存并准备追问",()=>{if(keep())follow(id,note.value+" "+test.value);},"link")));
    const all=anchors(ans.root).filter(k=>refs[k].section.startsWith("ch"));
    const a=anchors(id).find(k=>all.includes(k))||all[0];
    const b=all.find(k=>chapter(refs[k])!==chapter(refs[a]));
    if(b)body.append(button("另选两句写入全篇图 →",()=>connect(a,b,test.value||ans.next),"link"));
  }

  const entry=shelf.entries().find(e=>e.key===state.thought&&e.versionId===version);
  if(entry)restore(entry);
  else switchMode(initial,m.nodes.has(state.at)?state.at:undefined);
  observer=new ResizeObserver(()=>{
    if(!stage.isConnected){observer.disconnect();return;}
    if(width!==stage.clientWidth&&v.mode==="flow"){
      stage.replaceChildren();flow(v,stage);
    }
    width=stage.clientWidth;
  });
  observer.observe(stage);
}
