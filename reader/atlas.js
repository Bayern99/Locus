import {escapeHtml as h} from "../web/catalog.js";
import {openRecall} from "./recall.js";
import {button, modal, draw, examine, sourceView} from "./plates.js";
import {connections} from "./connections.js";
import {drawRoles} from "./roles.js";
import {drawCast} from "./cast.js";
import {diagramView} from "./diagrams.js";
import {reasonView} from "./reasons.js";
import {trialView} from "./reason-trial.js";
const has=(w,f)=>(w.features||[]).includes(f);

const root = document.querySelector("#reading");
const toolbar = document.querySelector("#toolbar");
const notebook = document.querySelector("#notebook");
const params = new URLSearchParams(location.search);
const study = params.has("study");
const plain = params.has("text");
let work, release, catalog, notes, observer, thread, score;
const ch = k => k === "intro" ? "引言" : k ? "第 " + Number(k.slice(2)) + " 章" : "附录";
const openPage = (page,quote) => sourceView(work.book,quote ? {page,quote} : {page});
const findCase = node => score ? work.cases.find(c=>c.id===node.id) : node;
const findNode = (t,id) => t.nodes.find(n=>n.id===id);

function notify(text) {
  document.querySelector("#status").replaceChildren(text,button("×",()=>notifyClear(),"cross"));
}
function notifyClear() { document.querySelector("#status").replaceChildren(); }
async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw Error(await r.text());
  return r.json();
}
function go(state) {
  const qs = new URLSearchParams({id:work.id,...state});
  if(params.has("trial-frame")) {
    if(state.view !== params.get("view") || state.key !== params.get("key")) return;
    qs.set("trial-frame","1");
  }
  if (study) qs.set("study","1");
  if (plain) qs.set("text","1");
  history.pushState(null,"", "/atlas?"+qs);
  render();
  if (matchMedia("(max-width: 870px)").matches && (state.chapter || state.edge)) {
    root.querySelector(".relationships")?.scrollIntoView();
  }
}

function toolbarView(view) {
  toolbar.innerHTML = `<div class="identity">
    <strong title="${h(work.source.title)}">${h(work.name)}</strong>
    <span>${h(work.source.creator)} · ${h(work.year)}</span></div><nav class="views" aria-label="读法"></nav>`;
  const identity = toolbar.firstElementChild;
  if (!study) {
    const change = button("换作品 ⌄", () => {
      const {body}=modal("选择作品","chooser");
      for (const entry of catalog) {
        const link=document.createElement("a");
        link.href="/atlas?" + new URLSearchParams({id:entry.id,...(plain && {text:1})});
        link.textContent=entry.name+" · "+entry.year;
        if (entry.id === work.id) link.setAttribute("aria-current","true");
        body.append(link);
      }
      const alternate = document.createElement("a");
      const p=new URLSearchParams(location.search);
      plain ? p.delete("text") : p.set("text",1);
      alternate.href="/atlas?"+p;
      alternate.textContent=plain ? "图读当前作品 →" : "用文字读当前作品 →";
      body.append(alternate);
    },"change");
    identity.append(change);
  }
  const views=toolbar.querySelector("nav");
  const choices = {scene:plain?"案例对读":"图版对读", whole:"全篇论证"};
  if(work.lab) choices.lab="关系推演";
  if(has(work,"diagram") && !study) choices.diagram="生成图读";
  if(!study) choices.reason="检验解释";
  for (const [key,label] of Object.entries(choices)) {
    const b=button(label,()=>go({view:key,thread:thread.id}));
    b.dataset.short={scene:plain?"案例":"图版",whole:"全篇",lab:"推演",diagram:"图读",reason:"检验解释"}[key];
    b.setAttribute("aria-label",label);
    if(key===view) b.setAttribute("aria-current","page");
    views.append(b);
  }
  if(!study && work.recall) views.append(button("合卷自测",()=>openRecall({work,release,openPage})));
}

function sourceRef(ref) {
  const box = document.createElement("div");
  box.className="ref";
  box.innerHTML=`<p>${h(ref.why)}</p><blockquote lang="en">${h(ref.q).replace(/\*([^*]+)\*/g,"<i>$1</i>")}</blockquote>`;
  const b = button(ch(ref.ch)+" · PDF "+ref.p+" ↗",()=>openPage(ref.p,ref.q),"link");
  b.title="定位原句，查看原页与精读";
  box.append(b);
  return box;
}

function displayNode(t,n,includeFigure=true) {
  const box = document.createElement("section");
  const item = findCase(n);
  box.className="evidence";
  box.innerHTML=`<header><small>${h(item.context||item.when)}</small><h3>${h(item.name)}</h3>
    <span class="lane-${n.lane}">${h(t.lanes[n.lane])} · ${h(n.cue)}</span></header>
    <h4>材料所见</h4><p>${h(n.seen)}</p>
    <h4>作者的解释</h4><p>${h(n.read)}</p>
    <h4>推断到哪里为止</h4><p>${h(n.limit)}</p>`;
  if (includeFigure && item.fig) {
    const fig = button("",()=>examine(work.book,item.fig,openPage),"small-plate");
    fig.innerHTML="<canvas></canvas><span>细看原图 ↗</span>";
    box.firstElementChild.prepend(fig);
    draw(fig.firstElementChild,work.book,item.fig);
  }
  const details=document.createElement("details");
  details.open=true;
  details.innerHTML=`<summary>逐句核对 · PDF ${[...new Set(n.refs.map(r=>r.p))].join("、")}</summary>`;
  details.append(...n.refs.map(sourceRef));
  box.append(details);
  return box;
}

function nodeDialog(t,id) {
  const {body}=modal("细读材料","node-dialog");
  function show(current) {
    const n = findNode(current,id);
    body.innerHTML=`<div class="tools"></div>`;
    if (score) {
      for(const opt of work.threads) {
        const b=button("",()=>show(opt));
        b.innerHTML=`${h(opt.label)}<b>${h(findNode(opt,id).cue)}</b>`;
        b.setAttribute("aria-pressed",opt===current);
        body.querySelector(".tools").append(b);
      }
    } else {
      body.querySelector(".tools").append(button("细看主题图 ↗",()=>examine(work.book,current.fig,openPage)));
    }
    const box = displayNode(current,n);
    const controls = document.createElement("div");
    controls.className="tools";
    const other = id===current.pair.a ? current.pair.b : current.pair.a;
    controls.append(button("选另一例对读",()=>compare(current,id,other),"solid"));
    const chapter = n.refs[0].ch;
    if (chapter) controls.append(button("看"+ch(chapter)+"的作用",()=>go({view:"whole",chapter,thread:current.id})));
    if (work.lab && (score ? work.lab.case===id : work.lab.thread===current.id))
      controls.append(button("关系推演 →",()=>go({view:"lab",thread:current.id})));
    box.querySelector("details").before(controls);
    body.append(box);
  }
  show(t);
}

function compare(t,a,b) {
  const {body}=modal("并排对读 · "+t.label,"compare");
  body.innerHTML=`<div class="twin pick"></div><div class="twin paired"></div><div class="tools"></div>`;
  const ids=[a,b];
  const choices=ids.map((id,i)=>{
    const select=document.createElement("select");
    select.setAttribute("aria-label",i ? "右边案例" : "左边案例");
    for (const n of t.nodes) select.add(new Option(findCase(n).name+" · "+n.cue,n.id));
    select.value=id;
    select.onchange=()=>{
      if(select.value===ids[1-i]) choices[1-i].value=ids[1-i]=ids[i];
      ids[i]=select.value;
      update();
    };
    body.querySelector(".pick").append(select);
    return select;
  });
  function update() {
    body.querySelector(".paired").replaceChildren(...ids.map(id=>displayNode(t,findNode(t,id))));
  }
  if (!study) body.querySelector(".tools").append(button("用这两处写下我的推想",()=>{
    notes.edit(...ids.map(id=>findNode(t,id).refs[0]));
  },"solid"));
  update();
}

function pairPanel(t) {
  const p=t.pair, a=findNode(t,p.a), b=findNode(t,p.b);
  const el=document.createElement("section");
  el.className="pair";
  el.innerHTML=`<div class="pull"><h2>两处合读</h2><div class="pair-switch"></div></div>
    <div class="insight"><p aria-live="polite"></p><div class="tools"></div>
    <div class="counter" hidden><h4>还可能怎样解释</h4><p>${h(p.rival)}</p>
    <h4>怎样检验 · 待做</h4><p>${h(p.test)}</p></div></div>`;
  const explanation=el.querySelector(".insight>p");
  const alone=button("只看"+findCase(a).name,()=>toggle(false));
  const both=button("加入"+findCase(b).name,()=>toggle(true));
  el.querySelector(".pair-switch").append(alone,both);
  const counter=el.querySelector(".counter");
  const verify=button("怎样检验 ↓",()=>{
    counter.hidden=!counter.hidden;
    verify.textContent=counter.hidden ? "怎样检验 ↓" : "收起检验 ↑";
    verify.setAttribute("aria-expanded",!counter.hidden);
  },"link");
  verify.setAttribute("aria-expanded","false");
  const tools=el.querySelector(".tools");
  tools.append(button("并排对读 ↗",()=>compare(t,p.a,p.b),"link"),verify);
  if (!study) tools.append(button("我的推想 ＋",()=>notes.edit(a.refs[0],b.refs[0]),"link"));
  function toggle(joined) {
    both.setAttribute("aria-pressed",joined);
    alone.setAttribute("aria-pressed",!joined);
    explanation.textContent=joined ? p.join : p.without;
    if (!joined && !counter.hidden) verify.click();
    verify.hidden=!joined;
    root.querySelectorAll("[data-item]").forEach(row=>{
      row.classList.toggle("dim",!joined && row.dataset.item!==p.a);
      row.classList.toggle("selected",row.dataset.item===p.a || (joined && row.dataset.item===p.b));
    });
  }
  toggle(true);
  root.append(el);
}

function caseScene(t) {
  const chart=document.createElement("div");
  chart.className="score";
  chart.style.setProperty("--n",work.cases.length);
  chart.innerHTML=`<div class="axis"><small>论文原图<br> 各图比例不同</small>
    ${t.lanes.map((text,i)=>`<b class="lane-${i}">${h(text)}</b>`).join("")}</div>`;
  for(const item of work.cases) {
    const n=findNode(t,item.id);
    const col=document.createElement("div");
    col.dataset.item=n.id;
    col.className="column lane-"+n.lane;
    col.style.setProperty("--lane",n.lane);
    col.innerHTML=`<button class="object" aria-label="细看${h(item.name)}原图"><canvas></canvas><span class="expand" aria-hidden="true">⤢</span></button>
      <button class="case" aria-label="${h(item.name+" · "+t.lanes[n.lane]+" · "+n.cue)}">
      <b>${h(item.name)}</b><small>${h(item.context)}</small>
      <span class="staff"><span class="note"><span class="cue">${h(n.cue)}</span></span></span></button>`;
    col.querySelector(".object").onclick=()=>examine(work.book,item.fig,openPage,()=>nodeDialog(t,item.id));
    col.querySelector(".case").onclick=()=>nodeDialog(t,item.id);
    draw(col.querySelector("canvas"),work.book,item.fig,item.thumbnail && {box:item.thumbnail});
    chart.append(col);
  }
  return chart;
}

function layerScene(t) {
  const chart=document.createElement("div");
  chart.className="layers";
  chart.innerHTML=`<figure><button class="object" aria-label="细看原图"><canvas></canvas><span class="expand" aria-hidden="true">⤢</span></button>
    <figcaption>${h(t.fig.notice)}</figcaption></figure>
    <div class="tracks">
    <div class="track"><small>材料语境</small>${t.lanes.map((label,i)=>`<b class="lane-${i}">${h(label)}</b>`).join("")}</div>
    </div>`;
  draw(chart.querySelector("canvas"),work.book,t.fig);
  chart.querySelector(".object").onclick=()=>examine(work.book,t.fig,openPage);
  for (const n of t.nodes) {
    const row=button("",()=>nodeDialog(t,n.id),"track");
    row.dataset.item=n.id;
    row.innerHTML=`<span class="when">${h(n.when)}</span>` + t.lanes.map((l,i)=>
      `<span class="rail lane-${i}">${i===n.lane ?
        `<b>${h(n.name)}</b><span>${h(n.cue)}</span>`:""}</span>`).join("");
    chart.querySelector(".tracks").append(row);
  }
  return chart;
}

function scene(t) {
  const previous = new Map([...root.querySelectorAll(".column")].map(el=>
    [el.dataset.item, el.querySelector(".note").getBoundingClientRect()]));
  root.innerHTML=`<div class="question"><h1>${h(t.title)}</h1><nav aria-label="换个问题"></nav></div>`;
  const nav=root.querySelector(".question nav");
  for(const opt of work.threads) {
    const b=button(opt.label,()=>go({thread:opt.id}));
    b.setAttribute("aria-pressed",opt===t);
    nav.append(b);
  }
  if(t.guide) {
    const guide=document.createElement("p");
    guide.className="guide";
    guide.textContent=t.guide+" ";
    if(t.edge) guide.append(button("放回全篇 →",()=>go({view:"whole",edge:t.edge,thread:t.id}),"link"));
    root.append(guide);
  }
  if (plain) {
    if(t.fig) {
      root.insertAdjacentHTML("beforeend",`<p>${h(t.fig.notice)}</p>`);
      root.append(button("细看原图",()=>examine(work.book,t.fig,openPage),"link"));
    }
    for (const n of t.nodes) {
      const el=displayNode(t,n,false);
      if(score) el.firstElementChild.append(button("细看原图",()=>examine(work.book,findCase(n).fig,openPage),"link"));
      root.append(el);
    }
  } else {
    root.append(score?caseScene(t):layerScene(t));
    if (score && previous.size && !matchMedia("(prefers-reduced-motion:reduce)").matches) {
      for (const col of root.querySelectorAll(".column")) {
        const note=col.querySelector(".note");
        const start=previous.get(col.dataset.item), end=note.getBoundingClientRect();
        note.animate([{transform:`translate(${start.x-end.x}px,${start.y-end.y}px)`},{transform:"none"}],
          {duration:450,easing:"cubic-bezier(.2,.7,.3,1)"});
      }
    }
    const key=document.createElement("div");
    key.className="key";
    key.innerHTML=`<span>点图细看局部 · 点文字追原句</span><span><i></i>本次合读</span>`;
    root.append(key);
  }
  pairPanel(t);
}

function labView() {
  const lab=work.lab;
  const t=work.threads.find(t=>t.id===lab.thread);
  const fig=score ? findCase(findNode(t,lab.case)).fig : t.fig;
  root.innerHTML=`<div class="question"><h1>${h(lab.title)}</h1></div>
    <p class="thesis">${h(lab.intro)}</p>
    <div class="lab">
      <figure><button class="lab-plate" aria-label="细看原图">
      <canvas></canvas><span class="frame" hidden></span></button>
      <figcaption>${h(fig.caption)} </figcaption></figure>
      <section class="experiment"></section>
    </div>
    <section class="consequence"><h3>由此再问</h3><p>${h(lab.insight)}</p>
    <div class="tools"></div><details><summary>逐句核对推演依据</summary></details></section>`;
  const plate=root.querySelector(".lab-plate");
  const inspect=()=>examine(work.book,fig,openPage);
  if(plain) plate.hidden=true;
  else {
    draw(plate.querySelector("canvas"),work.book,fig);
    plate.onclick=inspect;
  }
  root.querySelector("figcaption").append(button("细看原图 ↗",inspect,"link"));
  const focus=i=>{
    const [x,y,w,d]=fig.spots[i].box;
    const frame=plate.querySelector(".frame");
    frame.hidden=false;
    frame.style.cssText=`left:${100*x}%;top:${100*y}%;width:${100*w}%;height:${100*d}%`;
  };
  const renderLab=lab.type==="cast" ? drawCast : drawRoles;
  renderLab(root.querySelector(".experiment"),{work,openPage,plain,focus});
  root.querySelector(".consequence details").append(...lab.refs.map(sourceRef));
  const tools=root.querySelector(".consequence .tools");
  if(lab.edge) tools.append(button("放回全篇 →",()=>go({view:"whole",edge:lab.edge,thread:t.id}),"link"));
  tools.append(button("回到"+t.label+" →",()=>go({thread:t.id}),"link"));
  if(!study) tools.append(button("连接原句，继续推想",()=>notes.edit(...lab.refs.slice(0,2)),"link"));
}

// Position each arc at its two chapter rows. The adjacent buttons carry the same relations.
function plotArcs(canvas,rows,edges,active,select) {
  const paths=[];
  const colors=["#365d87","#ba553d","#158277","#8d668e","#a57825"];
  const ctx=canvas.getContext("2d");
  const keys=work.chapters.map(c=>c.key);
  const relations=[...new Set([...work.edges.map(e=>e.kind),"我的推想"])];
  const color=e=>colors[relations.indexOf(e.kind)%colors.length];
  const visible=edges.filter(e=>e!==active);
  visible.push(active);
  let hover;
  function paint() {
    const width=canvas.clientWidth, height=canvas.clientHeight;
    const ratio=window.devicePixelRatio||1;
    canvas.width=width*ratio;
    canvas.height=height*ratio;
    ctx.scale(ratio,ratio);
    const y=key=>{
      const rect=rows[keys.indexOf(key)].getBoundingClientRect();
      return rect.top + rect.height/2 - canvas.getBoundingClientRect().top;
    };
    paths.length=0;
    const used = new Map();
    for (const e of visible) {
      if (!keys.includes(e.from.ch)||!keys.includes(e.to.ch)) continue;
      const path=new Path2D();
      const x=width-6;
      let start=y(e.from.ch), end=y(e.to.ch);
      const id=[start,end].sort().join("/");
      const count=used.get(id)||0;
      used.set(id,count+1);
      if (start===end) {start-=6;end+=6;}
      const reach=Math.min(x-4,width*(.22+.68*Math.abs(end-start)/height+count*.15));
      path.moveTo(x,start);
      path.bezierCurveTo(x-reach*1.33,start,x-reach*1.33,end,x,end);
      ctx.strokeStyle=ctx.fillStyle=color(e);
      ctx.lineWidth=e===active||e===hover ? 3.5 : 1.65;
      ctx.globalAlpha=ctx.lineWidth>2 ? 1 : .57;
      ctx.stroke(path);
      for (const pos of [start,end]) {
        ctx.beginPath();ctx.arc(x,pos,e===active?5:3,0,2*Math.PI);ctx.fill();
      }
      paths.push({path,e});
    }
  }
  function hit(event) {
    ctx.lineWidth=9;
    const s=window.devicePixelRatio||1;
    return [...paths].reverse().find(p=>ctx.isPointInStroke(p.path,event.offsetX*s,event.offsetY*s))?.e;
  }
  canvas.onmousemove=e=>{
    const next=hit(e);
    if(next===hover) return;
    hover=next;
    canvas.title=hover?.title||"";
    canvas.style.cursor=hover?"pointer":"";
    paint();
  };
  canvas.onmouseleave=()=>{hover=null;paint();};
  canvas.onclick=ev=>{const e=hit(ev);if(e) select(e);};
  observer=new ResizeObserver(paint);
  observer.observe(canvas);
  return color;
}

function edgePanel(edge) {
  const section=document.createElement("section");
  section.className="edge";
  section.innerHTML=`<h2>${h(edge.title)}</h2><div class="twin"></div>
    <h4>${edge.kind==="我的推想" ? "我的推想" : "合读推论"}</h4><p>${h(edge.result)}</p>`;
  section.querySelector(".twin").append(sourceRef(edge.from),sourceRef(edge.to));
  if(edge.ask) section.insertAdjacentHTML("beforeend",`<h4>继续追问</h4><p>${h(edge.ask)}</p>`);
  if(edge.test) section.insertAdjacentHTML("beforeend",`<details><summary>怎样检验这条推想</summary><p>${h(edge.test)}</p></details>`);
  const tools=document.createElement("div");
  tools.className="tools";
  if(!study) tools.append(button("写下我的推想",()=>notes.edit(edge.from,edge.to,edge.ask),"link"));
  if(work.lab?.edge===edge.id) tools.append(button("关系推演 →",()=>go({view:"lab",thread:work.lab.thread}),"link"));
  const inPair=(p)=> p===edge.from.p || p===edge.to.p;
  for (const t of work.threads) {
    if (inPair(t.fig?.p) || t.nodes.some(n=>n.refs.some(r=>inPair(r.p)))) {
      tools.append(button(t.label+" →",()=>go({thread:t.id}),"link"));
    }
  }
  section.append(tools);
  return section;
}

function overview(s) {
  const edges=work.edges.concat(study ? [] : notes.edges());
  const chapter=work.chapters.find(c=>c.key===s.chapter);
  const filter=chapter?edges.filter(e=>[e.from.ch,e.to.ch].includes(chapter.key)):edges;
  const active=filter.find(e=>e.id===s.edge)||filter[0];
  const select=e=>go({view:"whole",thread:thread.id,edge:e.id,...(chapter && filter.includes(e) && {chapter:chapter.key})});
  root.innerHTML=`<div class="question"><h1>${h(work.question)}</h1></div><p class="thesis">${h(work.thesis)}</p>
    <div class="whole-map"><section class="sequence"><div class="chapter-bar"><h2>章节与联系</h2></div>
    <div class="spine"><canvas aria-hidden="true"></canvas><div class="chapters"></div></div></section>
    <div class="relationships"><div class="chapter-info"></div><div class="edge-choices"></div></div></div>`;
  const spine=root.querySelector(".chapters");
  const info=root.querySelector(".chapter-info");
  if(chapter) {
    root.querySelector(".chapter-bar").append(button("显示全部",()=>go({view:"whole",edge:active.id}),"link"));
    info.innerHTML=`<h3>${ch(chapter.key)} · ${h(chapter.title)}</h3><p>${h(chapter.role)}</p>`;
    info.append(button("读本章精读 ↗",()=>sourceView(work.book,{doc:chapter.doc}),"link"));
  }
  for(const c of work.chapters) {
    const b=button("",()=>go(c===chapter ? {view:"whole",edge:active.id} :
      {view:"whole",chapter:c.key,edge:active.id,thread:thread.id}));
    b.innerHTML=`<small>${ch(c.key)}</small><b>${h(c.title)}</b>`;
    b.title=c.role;
    b.setAttribute("aria-pressed",c===chapter);
    if([active.from.ch,active.to.ch].includes(c.key)) b.classList.add("endpoint");
    spine.append(b);
  }
  const color=plain ? ()=>"" : plotArcs(root.querySelector(".spine canvas"),spine.children,filter,active,select);
  const choices=root.querySelector(".edge-choices");
  const short=key=>key==="intro"?"引":Number(key.slice(2));
  for(const e of filter) {
    const label=short(e.from.ch)+"↔"+short(e.to.ch)+" "+e.kind;
    const b=button(plain?label+" · "+e.title:(e.label||e.title)+" · "+e.kind,()=>select(e));
    b.title=e.title;
    b.setAttribute("aria-label",label+" · "+e.title);
    b.setAttribute("aria-pressed",e===active);
    b.style.setProperty("--tone",color(e));
    choices.append(b);
  }
  choices.after(edgePanel(active));
}

function fromPage(p) {
  const {body}=modal("PDF "+p+" 在全篇中的作用");
  if(work.lab?.refs.some(r=>r.p===p))
    body.append(button("关系推演 · "+work.lab.title,()=>go({view:"lab"}),"citation"));
  for (const e of [...work.edges,...notes.edges()]) {
    if ([e.from.p,e.to.p].includes(p)) body.append(button(e.title,()=>go({view:"whole",edge:e.id}),"citation"));
  }
  for (const t of work.threads) {
    if(t.fig?.p===p) body.append(button(t.label+" · 原图",()=>go({thread:t.id}),"citation"));
    for (const n of t.nodes) {
      const item=findCase(n);
      if (item.fig?.p===p || n.refs.some(r=>r.p===p)) {
        body.append(button(t.label+" · "+item.name,()=>{go({thread:t.id});nodeDialog(t,n.id);},"citation"));
      }
    }
  }
  if(!body.childElementCount) {
    body.textContent="当前图读没有直接引用这页。";
    body.append(button("查看全篇论证",()=>go({view:"whole"}),"link"));
  }
}

function render() {
  document.querySelectorAll("dialog[open]").forEach(d=>d.close());
  observer?.disconnect();
  const s=Object.fromEntries(new URLSearchParams(location.search));
  const view=s.view==="reason-trial" && has(work,"reasonTrial") && !study ? "reason-trial" :
    s.view==="reason" && !study ? "reason" :
    s.view==="diagram" && has(work,"diagram") && !study ? "diagram" :
    s.view==="whole"||s.chapter||s.edge ? "whole" :
    s.view==="lab" && work.lab ? "lab" : "scene";
  thread=work.threads.find(t=>t.id===s.thread)||work.threads[0];
  toolbarView(view);
  if(view==="whole") overview(s);
  else if(view==="reason") reasonView(root,{work,release,go,openPage,notes,notify,plain},s);
  else if(view==="reason-trial") trialView(root,{work,release});
  else if(view==="diagram") diagramView(root,{work,release,go,openPage,notes,notify,plain},s);
  else if(view==="lab") labView();
  else scene(thread);
  root.setAttribute("aria-busy","false");
  if(s.page && !study) fromPage(Number(s.page));
  if(s.node && findNode(thread,s.node)) nodeDialog(thread,s.node);
  window.scrollTo(0,0);
}

async function start() {
  document.body.classList.toggle("plain",plain);
  document.querySelector(".mast").hidden=study;
  catalog=await get("/api/atlases");
  const id=params.get("id")||catalog[0]?.id;
  if(!id) throw Error("没有可用的图读，请检查本机精读档案。");
  ({work,release}=await get("/api/atlas?"+new URLSearchParams({id})));
  score=work.layout==="score";
  document.title=work.name+" · 视觉研读";
  document.querySelector("#bookLink").href="/works?" + new URLSearchParams({book:work.book});
  if(!study) {
    notes=connections({work,release,openPage,go,notify});
    notebook.hidden=false;
    notebook.onclick=notes.show;
  }
  render();
  window.addEventListener("popstate", render);
}

start().catch(error=>{
  root.innerHTML=`<p>${h(error.message)}</p><a href="/works">打开作品目录</a>`;
  for(const item of catalog||[]) {
    root.insertAdjacentHTML("beforeend",`<p><a href="/atlas?id=${encodeURIComponent(item.id)}">${h(item.name)}</a></p>`);
  }
  root.setAttribute("aria-busy","false");
});

