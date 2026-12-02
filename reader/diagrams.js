import {escapeHtml as h} from "../web/catalog.js";
import {button, modal, draw, sourceView} from "./plates.js";
import {journal} from "./journal.js";

let archive;
const chapter = r => r.section.startsWith("ch") ? "第 "+Number(r.section.slice(2,4))+" 章" : "尾注";
const caption = f => f.caption.match(/^图\s*\d+\.\d+/)?.[0] || "PDF "+f.p;

async function diagramView(root,app,state) {
  const {work,release,go,notify}=app;
  archive ??= journal("diagrams-"+work.id, work.sourceId,notify);
  function show(key,trial=false,at) {go({view:"diagram",key,...(trial&&{trial:1}),...(at&&{at})});}
  async function api(route,fields={}) {
    const r=await fetch("/api/diagram/"+route,{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({id:work.id,release,...fields})});
    if(!r.ok) throw Error(await r.text());
    return r.json();
  }
  const view=document.createElement("section");
  view.className="generated";
  root.replaceChildren(view);
  view.textContent="正在核对本机原件…";
  try {
    const listing=await api("list");
    if(!view.isConnected) return;
    function start(container,initial) {
      composer(container,initial,listing,async (fields,trial)=>{
        const {key}=await api("start",fields);
        const section=listing.sections.find(s=>s.id===fields.section);
        archive.append("run",{result:key,title:fields.question||section.title,fields});
        archive.save("input",{});
        if(view.isConnected && container.isConnected) show(key,trial);
      },show,app);
    }
    function request(initial={}) {
      const {body}=modal("从原文生成图读","compose");
      start(body,initial);
    }
    if(!state.key) {
      view.innerHTML=`<div class="question"><h1>从哪一节或哪个问题开始？</h1></div>`;
      start(view,{section:state.section||""});
      return;
    }
    view.innerHTML=`<div class="reading-status" role="status"></div>`;
    const status=view.firstElementChild;
    const fields=archive.entries("run").find(r=>r.result===state.key)?.fields;
    const back=button("全部图读",()=>go({view:"diagram"}),"link");
    view.append(back);
    while(view.isConnected) {
      let result;
      try {
        result=await api("status",{key:state.key});
      } catch(e) {
        status.textContent=e.message;
        view.append(button("修改选材或重试",()=>request(fields),"link"));
        return;
      }
      if(!view.isConnected) return;
      if(!result.phase) {
        const options={listing,back,request,show,key:state.key,at:Number(state.at)};
        app.overlays=listing.overlays;
        if(state.trial) baseline(view,app,result,options);
        else display(view,app,result,options);
        break;
      }
      status.innerHTML=`<h2>${h(result.phase)}…</h2><p>${h(fields?.question||"")}</p>
        <p>${result.pages?"PDF "+result.pages.join("、"):"任务运行时可离开这个页面。稍后从生成记录返回。"}</p>`;
      await new Promise(r=>setTimeout(r,2400));
    }
  } catch(e) {
    view.textContent=e.message;
  }
}

function composer(el,initial,{sections,examples},submit,show,app) {
  const form=document.createElement("form");
  form.className="composer";
  form.innerHTML=`<label>阅读范围<select><option value="">按问题从全书选材</option></select></label>
    <label>想弄明白的问题<textarea rows="2" maxlength="1200" placeholder="例如，外来的技术和物产怎样成为高地知识？选定一节后可留空。"></textarea></label>
    <details><summary>指定要读的原页</summary><input type="text" aria-label="额外物理页" placeholder="例如 87, 119, 333"></details>
    <label class="trial-option"><input type="checkbox">先按原版试读，比较图读前后的判断</label>
    <div class="send"><button class="solid" type="submit">发送给 Codex 生成图读</button>
    <small>发送本书的逐页提要、问题及选定页的原文和题注。通常需要几分钟，结果保存在本机。</small></div>
    <p role="status"></p>`;
  el.append(form);
  const select=form.querySelector("select");
  const question=form.querySelector("textarea");
  const extra=form.querySelector("input");
  const before=form.querySelector("input[type=checkbox]");
  const status=form.querySelector("[role=status]");
  for (const c of app.work.chapters) {
    const group=document.createElement("optgroup");
    group.label="第 "+Number(c.key.slice(2))+" 章 · "+c.title;
    for(const s of sections.filter(s=>s.id.startsWith(c.key+"-"))) {
      group.append(new Option("PDF "+s.pages[0]+"–"+s.pages.at(-1)+" · "+s.title,s.id));
    }
    select.append(group);
  }
  const values=initial.section||initial.question||initial.extra ? initial : archive.draft("input")||{};
  select.value=values.section||"";
  question.value=values.question||"";
  extra.value=String(values.extra||"");
  if(extra.value) form.querySelector("details").open=true;
  form.oninput=()=>archive.save("input",{section:select.value,question:question.value,extra:extra.value});
  form.onsubmit=async e=>{
    e.preventDefault();
    const b=form.querySelector("button");
    const pages=extra.value.trim().split(/[\s,，、]+/).filter(Boolean).map(Number);
    if(pages.some(n=>!Number.isInteger(n))||pages.length>6) {
      status.textContent="用逗号分隔最多六个 PDF 页码。";
      return;
    }
    b.disabled=true;
    try { await submit({section:select.value,question:question.value,extra:pages},before.checked); }
    catch(error) { status.textContent=error.message; }
    finally { b.disabled=false; }
  };
  if (examples.length) {
    const list=document.createElement("div");
    list.className="examples";
    el.insertAdjacentHTML("beforeend","<h3>已核读的例子</h3>");
    el.append(list);
    for(const r of examples) {
      const item=button("",()=>show(r.id,before.checked));
      if(r.figure) {
        const picture=document.createElement("canvas");
        item.append(picture);
        draw(picture,app.work.book,r.figure);
      }
      item.insertAdjacentHTML("beforeend", `<small>${r.section?chapter(r)+" · 从一节出发":"从问题出发"}</small>
        <strong>${h(r.title)}</strong>`);
      list.append(item);
    }
  }
  const history=archive.entries("run").reverse();
  if(history.length) el.insertAdjacentHTML("beforeend","<h3>我的生成记录</h3>");
  for(const r of history) el.append(button(r.title,()=>show(r.result,before.checked),"citation"));
}

export {diagramView};

function group(parent,cls,html="") {
  const el=document.createElement("div");
  el.className=cls;
  el.innerHTML=html;
  parent.append(el);
  return el;
}

function baseline(view,app,result,{listing,key,show}) {
  const entry=key+"/"+result.version;
  const item=result.answer.inquiry;
  const unit=listing.sections.find(s=>s.id===result.selection.section);
  const prior=archive.draft("before/"+entry)||{};
  view.innerHTML=`<div class="question"><h1>先用原作和精读判断一次</h1></div>`;
  const trial=group(view,"apply-case",`<p>${h(item.case)}</p><h2>${h(item.question)}</h2>
    <div class="tools"></div><p>写下判断、书中依据和一种改判条件。图读之后，点“回到试读题”再答一次。</p>
    <textarea rows="4" aria-label="试读原答"></textarea><div class="tools"></div>`);
  const bar=trial.querySelector(".tools");
  if(unit) bar.append(button("读原节精读 ↗",()=>sourceView(app.work.book,{doc:unit.doc}),"link"));
  bar.append(button("读全篇论证脉络 ↗",()=>sourceView(app.work.book,{doc:"argument-map.md"}),"link"));
  const pick=document.createElement("select");
  pick.add(new Option("查看取材页",""));
  for(const p of result.selection.pages) pick.add(new Option("PDF "+p,p));
  pick.onchange=()=>{app.openPage(pick.value);pick.selectedIndex=0;};
  bar.append(pick);
  const field=trial.querySelector("textarea");
  field.value=prior.response||"";
  field.required=true;
  field.oninput=()=> archive.save("before/"+entry,{response:field.value});
  trial.lastElementChild.append(button("保留原答，开始图读",()=>{
    if(!field.value.trim()) {field.value="";field.reportValidity();return;}
    const initial=archive.append("baseline",{entry,response:field.value,question:item.question,
      previouslyOpened:!!archive.draft("seen/"+entry)});
    archive.save("trial/"+entry,initial);
    archive.save(entry,"");
    show(key);
  },"solid"),button("直接看图",()=>show(key),"link"));
}

function display(view,app,data,{listing,back,request,show,key,at}) {
  const {work,plain,notes,openPage}=app;
  const {answer:d,selection:s,refs,figures,review}=data;
  const unit=listing.sections.find(u=>u.id===s.section);
  const nodes=new Map(d.columns.flatMap(c=>c.nodes.map(n=>[n.id,n])));
  const changes=d.bridge;
  const fieldKey=key+"/"+data.version;
  archive.save("seen/"+fieldKey,true);
  const trialStart=archive.draft("trial/"+fieldKey);
  function reference(id) {
    const r=refs[id];
    return button(chapter(r)+" · PDF "+r.p+" ↗",()=>openPage(r.p,r.q),"link");
  }
  function related(container,ids) {
    const pages=ids.map(k=>refs[k].p);
    for (const other of listing.examples) {
      if(other.id===key) continue;
      const shared=other.cited.find(p=>pages.includes(p));
      if (shared) container.append(button("同用 PDF "+shared+" · "+other.title+" →",
        ()=>show(other.id,false,shared),"link related-diagram"));
    }
  }
  function citations(container,ids) {
    const byPage=new Map();
    for (const id of ids) {
      const p=refs[id].p;
      if(!byPage.has(p)) byPage.set(p,[]);
      byPage.get(p).push(id);
    }
    for(const [p,keys] of byPage) {
      container.append(button("PDF "+p+" ↗",()=>{
        if(keys.length===1) openPage(p,refs[keys[0]].q);
        else {
          const {body}=modal("PDF "+p+" · 引文");
          for (const k of keys) {
            group(body,"ref",`<blockquote>${h(refs[k].q)}</blockquote>`).append(reference(k));
          }
        }
      },"link"));
    }
  }

  view.replaceChildren();
  const controls=group(view,"subject");
  controls.append(back,button("取材与核读",()=>{
    const {body}=modal("这张图读了哪些材料？");
    body.innerHTML=`<h3>${h(s.question||unit?.title)}</h3><p>${h(s.reason)}</p>
      <h4>本次读取的原页</h4><div class="sources"></div>
      <h4>核读范围</h4><p>自动构图使用原页文字和图注，图像来自同版原件。图中的连法、解释和练习需要对照原作。</p>
      <p>${h(review||"这份图读尚未经逐项核读。")}</p><h4>仍缺哪些证据</h4><p>${h(d.missing)}</p>`;
    for(const p of s.pages) body.querySelector(".sources").append(button(p,()=>openPage(p),"link"));
  },"link"));
  if(unit) controls.append(button("阅读原节 ↗",()=>sourceView(work.book,{doc:unit.doc}),"link"));
  controls.append(button("换问题或选节 ＋",()=>request(s),"link"));
  const headline=group(view,"diagram-head",`<h1>${h(d.title)}</h1><p>${h(d.lead)}</p>`);
  if(!review) headline.insertAdjacentHTML("afterbegin","<small>模型生成 · 推论待核查</small>");
  const nav=group(view,"diagram-tabs");
  const stage=group(view,"stage");
  const choices={};
  if(d.maps) choices.map="对读地图";
  choices.chain="追踪论证";
  choices.return="重读全书";
  choices.try=trialStart?"回到试读题":"用到新例";
  const referencesPage=node=>node.refs.some(k=>refs[k].p===at);
  let focus=[...nodes.values()].find(referencesPage)?.id||d.focus;
  let lens=Math.max(0,d.maps?.findIndex(referencesPage)??0);
  let dispose;
  function set(mode) {
    dispose?.();
    dispose=null;
    for(const b of nav.children) b.setAttribute("aria-pressed",b.dataset.mode===mode);
    stage.replaceChildren();
    if(mode==="chain") argument();
    if(mode==="return") reread();
    if(mode==="try") practice();
    if(mode==="map") maps();
  }
  for (const [mode,title] of Object.entries(choices)) {
    const b=button(title,()=>set(mode));
    b.dataset.mode=mode;
    nav.append(b);
  }

  function argument() {
    const activeFig=figures.find(f=>f.p===d.figure);
    const block=group(stage,"argument-board");
    if (activeFig && !plain) {
      const showcase=group(block,"showcase");
      gallery(showcase,app,figures,activeFig,d);
    }
    const diagrams=group(block,"trace");
    const graphic=group(diagrams,plain?"listing-network":"network");
    const detail=group(stage,"detail-node");
    const buttons=new Map();
    let graph, selected;
    function select(id) {
      focus=id;
      const n=nodes.get(id);
      const links=d.links.filter(e=>(e.a===id||e.b===id) &&
        (!selected || (selected.has(e.a)&&selected.has(e.b))));
      const adjacent=links.map(e=>e.a===id?e.b:e.a);
      for(const [key,b] of buttons) {
        b.classList.toggle("adjacent",adjacent.includes(key));
        b.setAttribute("aria-pressed",key===id);
      }
      graph?.paint(id,selected);
      detail.innerHTML=`<section><small>${h(n.kind)}</small><h2>${h(n.label)}</h2><p>${h(n.detail)}</p>
        <div class="sources"></div></section><div class="link-guide"></div>`;
      citations(detail.querySelector(".sources"),n.refs);
      detail.querySelector(".sources").append(button("从这里再问",()=>request({
        extra:[...new Set(n.refs.map(id=>refs[id].p))].slice(0,6),
        question:n.label+"，"
      }),"link"));
      related(detail.firstElementChild,n.refs);
      links.forEach((e,i)=>{
        const line=group(detail.lastElementChild,"reading-edge");
        const label=nodes.get(e.a).label+" → "+nodes.get(e.b).label;
        line.append(button(label,()=>select(adjacent[i]),"link"));
        line.insertAdjacentHTML("beforeend",`<p><b data-rel="${h(e.kind)}">${h(e.verb)}</b> ${h(e.reason)}</p>`);
      });
    }
    for(const col of d.columns) {
      const box=group(graphic,"tier",`<h3>${h(col.label)}</h3>`);
      for(const n of col.nodes) {
        const b=button(n.label,()=>select(n.id),"vertex");
        b.dataset.kind=n.kind;
        b.title=n.kind+" · "+n.detail;
        buttons.set(n.id,b);
        box.append(b);
      }
    }
    if(!plain) {
      graph=drawLinks(graphic,d.links,buttons);
      dispose=graph.dispose;
      const key=document.createElement("div");
      key.className="graph-key";
      key.innerHTML="<span>点一项看关联与原句</span>";
      for(const kind of new Set(d.links.map(e=>e.kind))) key.insertAdjacentHTML("beforeend",`<b data-rel="${h(kind)}">${h(kind)}</b>`);
      block.after(key);
    } else if (figures.length) {
      stage.append(button("查看原书图版",()=>gallery(modal("原书图版").body,app,figures,activeFig||figures[0],d),"link"));
    }
    if(d.probe) {
      const {label,keep,narrow,full}=d.probe;
      const tools=group(diagrams,"scope");
      const partial=button(label,()=>limit(true));
      const all=button("看全部材料",()=>limit(false));
      const text=document.createElement("p");
      tools.append(partial,all,text);
      all.setAttribute("aria-pressed","true");
      partial.setAttribute("aria-pressed","false");
      function limit(restrict) {
        selected=restrict?new Set(keep):null;
        partial.setAttribute("aria-pressed",restrict);
        all.setAttribute("aria-pressed",!restrict);
        text.textContent=restrict?narrow:full;
        for (const [key,b] of buttons) b.disabled=restrict&&!selected.has(key);
        select(restrict?keep[0]:d.focus);
      }
    }
    select(focus);
    stage.append(button("重读全书 →",()=>set("return"),"link"));
  }

  function reread() {
    const {near,far,before,after,boundary}=changes;
    const twin=group(stage,"bridge-refs twin");
    for (const id of [near,far]) {
      const r=refs[id];
      const c=work.chapters.find(c=>c.key===r.section.split("-")[0]);
      group(twin,"ref",`<h3>${h(c.title)}</h3><blockquote>${h(r.q)}</blockquote>`).append(reference(id));
    }
    group(stage,"reframe",`<h3>回看${chapter(refs[far])}</h3><p>${h(before)}</p>
      <h3>加入${chapter(refs[near])}，多看见了什么？</h3><p>${h(after)}</p>
      <h4>推断的限度</h4><p>${h(boundary)}</p>`);
    const tools=group(stage,"tools");
    tools.append(button("把我的解释画进全篇",async ()=>{
      try {
        const selected=await Promise.all([near,far].map(async id=>{
          const r=await fetch("/api/atlas/passage",{method:"POST",headers:{"Content-Type":"application/json"},
            body:JSON.stringify({id:work.id,release:app.release,...refs[id]})});
          if(!r.ok) throw Error(await r.text());
          return r.json();
        }));
        notes.edit(...selected);
      } catch (e) {app.notify(e.message);}
    },"solid"),button("试一个新例 →",()=>set("try"),"link"));
  }

  function practice() {
    const item=d.inquiry;
    const trial=group(stage,"apply-case",`<p>${h(item.case)}</p><h2>${h(item.question)}</h2>
      <textarea rows="3" aria-label="我的判断和依据" placeholder="先写你的判断、依据，以及什么发现会改变判断。"></textarea>
      <div class="tools"></div><section hidden><h4>一种读法</h4><p>${h(item.suggestion)}</p>
      <h4>何时改判</h4><p>${h(item.overturn)}</p></section>`);
    const field=trial.querySelector("textarea");
    field.value=archive.draft(fieldKey)||"";
    field.oninput=()=>archive.save(fieldKey,field.value);
    const compare=button("对照读法",()=>{
      if (trialStart && !field.value.trim()) {
        field.value="";field.required=true;field.reportValidity();return;
      }
      if(field.value.trim()) archive.append("application",{versionKey:fieldKey,question:item.question,
        response:field.value,baseline:trialStart?.key});
      if(trialStart) trial.querySelector("section").insertAdjacentHTML("afterbegin",
        `<h4>看图前的原答</h4><p>${h(trialStart.response)}</p>
         <h4>对照自己的两次判断</h4><p>哪处书内依据使你的判断更具体？能否给出另一种解释，以及一条会改变选择的观察？同一道题的重做也可能带来进步。</p>`);
      trial.querySelector("section").hidden=false;
      compare.hidden=true;
    },"solid");
    trial.querySelector(".tools").append(compare,button("导出个人记录",archive.download,"link"));
  }

  function maps() {
    const explorer=group(stage,"map-read");
    const plate=group(explorer,"map-plate");
    const essay=group(explorer,"map-essay");
    const nav=group(essay,"spots");
    const body=group(essay,"map-case");
    function inspect(i) {
      lens=i;
      const scene=d.maps[i];
      const fig=figures.find(f=>f.p===scene.p);
      for(const [j,b] of [...nav.children].entries()) b.setAttribute("aria-pressed",i===j);
      plate.replaceChildren();
      annotated(plate,app,fig,scene);
      body.innerHTML=`<small>${h(scene.period)}</small><h2>${h(scene.title)}</h2>
        <p>${h(scene.reading)}</p><h4>${h(scene.check)}</h4>
        <p>${h(scene.limit)}</p><div class="sources"></div>`;
      citations(body.lastElementChild,scene.refs);
      if(scene.node) body.append(button("沿这条线追论证 →",()=>{
        focus=scene.node;
        set("chain");
      },"link"));
      related(body,scene.refs);
    }
    d.maps.forEach((scene,i)=>nav.append(button(scene.name,()=>inspect(i))));
    inspect(lens);
  }
  set(d.maps?"map":"chain");
}

function gallery(box,app,figures,current,d) {
  box.innerHTML=`<button class="object"><canvas></canvas></button><div><div class="photo-tools"></div><small></small></div>`;
  const btn=box.firstElementChild;
  btn.setAttribute("aria-label","放大"+caption(current));
  btn.onclick=()=>enlarge(current,app);
  draw(btn.firstElementChild,app.work.book,current);
  const controls=box.querySelector(".photo-tools");
  box.querySelector("small").textContent=(current.p===d.figure && d.figureNote) ||
    current.caption.replace(/^图\s*\d+\.\d+\.\s*/,"").split(/\((?:after|illustrated by)/)[0];
  controls.append(button(caption(current)+" · 放大 ↗",btn.onclick,"link"));
  const overlays=app.overlays?.[current.p];
  if(overlays?.length) controls.append(button("中文标注",()=>{
    const {body}=modal(caption(current)+" · 对照地名");
    const tabs=group(body,"spots"),plate=group(body,"map-plate");
    function activate(i) {
      [...tabs.children].forEach((b,j)=>b.setAttribute("aria-pressed",i===j));
      plate.replaceChildren();
      annotated(plate,{...app,plain:false},current,overlays[i]);
    }
    if(overlays.length>1) overlays.forEach((s,i)=>tabs.append(button(s.name,()=>activate(i))));
    activate(0);
  },"link"));
  if(figures.length>1) {
    const i=figures.indexOf(current);
    const next=(j)=>gallery(box,app,figures,figures[(i+j+figures.length)%figures.length],d);
    controls.append(button("←",()=>next(-1)),(i+1)+" / "+figures.length,button("→",()=>next(1)));
  }
}

function enlarge(fig,app) {
  const {body}=modal(caption(fig),"loupe graphic-zoom");
  body.innerHTML=`<canvas></canvas><p>${h(fig.caption)}</p>`;
  body.append(button("PDF "+fig.p+" · 原页 ↗",()=>app.openPage(fig.p),"link"));
  draw(body.querySelector("canvas"),app.work.book,fig);
}

function annotated(plate,app,fig,scene) {
  const el=button("",()=>enlarge(fig,app),"mapped");
  const captionText=document.createElement("p");
  captionText.className="muted";
  captionText.setAttribute("aria-live","polite");
  captionText.textContent=scene.caption;
  if(!app.plain) {
    el.innerHTML="<canvas></canvas>";
    el.setAttribute("aria-label","放大"+caption(fig));
    draw(el.firstElementChild,app.work.book,fig);
    if(scene.axes) {
      const controls=group(plate,"axes");
      for(const axis of scene.axes) {
        const layer=document.createElement("canvas");
        layer.className="axis-paint";
        layer.width=1500;
        layer.height=960;
        layer.setAttribute("aria-hidden","true");
        const [x,y,X,Y]=axis.line;
        const ctx=layer.getContext("2d");
        ctx.strokeStyle=axis.color;
        ctx.lineCap="round";
        ctx.lineWidth=18;
        ctx.beginPath();ctx.moveTo(x*1500,y*960);ctx.lineTo(X*1500,Y*960);ctx.stroke();
        el.append(layer);
        const b=button(axis.label,()=>{
          layer.hidden=!layer.hidden;
          b.setAttribute("aria-pressed",!layer.hidden);
          const selected=scene.axes.filter((_,j)=>controls.children[j].getAttribute("aria-pressed")==="true");
          captionText.textContent=selected.length===1 ? selected[0].reading : scene.caption;
        });
        b.style.setProperty("--tone",axis.color);
        b.setAttribute("aria-pressed","true");
        controls.append(b);
      }
    }
    for(const [label,x,y] of scene.tags) {
      const mark=document.createElement("strong");
      mark.style.left=x*100+"%";
      mark.style.top=y*100+"%";
      mark.textContent=label;
      if(label===scene.tags[0][0]) mark.className="hot";
      el.append(mark);
    }
    plate.prepend(el);
  }
  group(plate,"photo-tools").append(button(caption(fig)+" · 查看无标注原图 ↗",el.onclick,"link"),
    button("PDF "+fig.p,()=>app.openPage(fig.p),"link"));
  plate.append(captionText);
  if(app.plain) for(const axis of scene.axes||[]) group(plate,"",h(axis.reading));
}


function drawLinks(network,links,buttons) {
  const canvas=document.createElement("canvas");
  canvas.setAttribute("aria-hidden","true");
  network.prepend(canvas);
  const ctx=canvas.getContext("2d");
  const ink={"支持":"#116b6e","对照":"#61589a","限定":"#bd4b2f","推测":"#986716"};
  let active, limited;
  function paint(id,allowed) {
    active=id;
    limited=allowed;
    const bounds=network.getBoundingClientRect();
    const ratio=devicePixelRatio||1;
    canvas.width=bounds.width*ratio;
    canvas.height=bounds.height*ratio;
    ctx.scale(ratio,ratio);
    for(const highlighted of [false,true]) {
      for(const {a,b,kind} of links) {
        if (limited && !(limited.has(a)&&limited.has(b))) continue;
        if ((a===active || b===active)!==highlighted) continue;
        const start=buttons.get(a).getBoundingClientRect();
        const end=buttons.get(b).getBoundingClientRect();
        const x=start.right-bounds.left, y=start.top-bounds.top+start.height/2;
        const tx=end.left-bounds.left, ty=end.top-bounds.top+end.height/2;
        ctx.globalAlpha=highlighted?1:.48;
        ctx.strokeStyle=ctx.fillStyle=ink[kind];
        ctx.lineWidth=highlighted?2.5:1.3;
        ctx.setLineDash(kind==="推测"?[4,4]:kind==="对照"?[2,3]:[]);
        ctx.beginPath();ctx.moveTo(x,y);
        ctx.bezierCurveTo(x+(tx-x)*.55,y,tx-(tx-x)*.55,ty,tx,ty);
        ctx.stroke();
        ctx.setLineDash([]);
        if(kind==="限定"){
          ctx.beginPath();ctx.moveTo(tx-3,ty-6);ctx.lineTo(tx-3,ty+6);ctx.stroke();
        } else if (kind!=="对照") {
          ctx.beginPath();ctx.moveTo(tx-6,ty-4);ctx.lineTo(tx,ty);ctx.lineTo(tx-6,ty+4);ctx.fill();
        }
      }
    }
  }
  const observer=new ResizeObserver(()=>{
    if(!network.isConnected) observer.disconnect();
    else paint(active,limited);
  });
  observer.observe(network);
  return {paint,dispose:()=>observer.disconnect()};
}

