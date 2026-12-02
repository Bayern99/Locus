import {button, draw, examine} from "./plates.js";

export function el(tag, cls = "", ...children) {
  const node = document.createElement(tag);
  node.className = cls;
  node.append(...children);
  return node;
}
export const status = ["缺理由", "有争议", "有理由"];
export function chip(v, id, cls = "") {
  const b = button(v.label(id), () => v.pick(id), "reason-chip " + cls);
  b.dataset.node = id;
  b.dataset.value = v.values.get(id);
  b.setAttribute("aria-pressed", String(v.focus===id));
  return b;
}

// Keep each proposition in one place even if several inferences use it.
// Reserve a clear lane through intermediate columns for each long connection.
function arrange(m, root) {
  const nodes=new Map();
  function rank(id,level){
    if(nodes.has(id)&&nodes.get(id).level>=level)return;
    nodes.set(id,{id,level,left:[],right:[]});
    for(const p of m.parents(id))rank(p,level+1);
  }
  rank(root,0);
  const depth=Math.max(...[...nodes.values()].map(n=>n.level));
  const layers=Array.from({length:depth+1},()=>[]);
  for(const n of nodes.values())if(!m.parents(n.id).length)n.level=depth;
  const paths=[];
  function fill(node){
    if(layers[node.level].includes(node))return;
    layers[node.level].push(node);
    for(const id of m.parents(node.id)){
      const from=nodes.get(id);
      const path=[node];
      for(let level=node.level+1;level<from.level;level++){
        const lane={level,left:[],right:[]};
        layers[level].push(lane);path.push(lane);
      }
      path.push(from);path.reverse();
      for(let i=1;i<path.length;i++){
        path[i].left.push(path[i-1]);
        path[i-1].right.push(path[i]);
      }
      paths.push(path);fill(from);
    }
  }
  fill(nodes.get(root));
  const rows=Math.max(...layers.map(g=>g.length));
  const mean=arr=>arr.reduce((v,n)=>v+n.y,0)/arr.length;
  function settle(layer,side,reorder){
    for(const n of layer)if(n[side].length)n.y=mean(n[side]);
    if(reorder)layer.sort((a,b)=>a.y-b.y);
    let low=0;
    for(const n of layer){ n.y=Math.max(low,n.y);low=n.y+1; }
    let high=rows-1;
    for(const n of [...layer].reverse()){n.y=Math.min(high,n.y);high=n.y-1;}
  }
  for(const layer of layers) layer.forEach((n,i)=>n.y=(i+.5)*rows/layer.length-.5);
  // Alternate passes so that a shared item moves toward both of its uses.
  for(let j=0;j<5;j++){
    for(const layer of layers.slice(1))settle(layer,"right",true);
    for(const layer of layers.slice(0,-1).reverse())settle(layer,"left",j<4);
  }
  return {layout:layers.flat(),paths,rows,depth};
}

function tree(v, width) {
  const {m, ans, values} = v;
  const {layout,paths,rows,depth}=arrange(m,ans.root);
  const cols=1+depth/2;
  const unit=width/cols;
  if(unit<155 || rows>20)return null;
  const board=el("div","reason-tree");
  const ns="http://www.w3.org/2000/svg";
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("aria-hidden","true");
  board.append(svg);
  const ancestors=m.ancestors(v.focus);
  const related=id=>ancestors.has(id)||m.ancestors(id).has(v.focus);
  let maxLines=1;
  for(const n of layout){
    const {id,level}=n;
    const rule=level%2===1;
    n.x=unit*(cols-.5-level/2);
    n.w=rule?0:Math.min(unit-54,200);
    if(!id)continue;
    const b=chip(v,id, rule?"join":level===depth?"seed":level?"thought":"verdict");
    const text=v.label(id), value=values.get(id);
    const joint=rule&&m.parents(id).length>1;
    b.textContent=rule?(value===0?"×":value===1?"?":joint?"＋":"›"):text;
    if(m.nodes.get(id).kind==="作者解释")b.classList.add("attributed");
    b.title=text+(rule?" · "+(joint?"全部合用":"单项推导"):"");
    b.setAttribute("aria-label",b.title+" · "+status[value]);
    if(related(id))b.classList.add("related");
    if(!rule) {
      b.style.width=n.w+"px";
      if(level)maxLines=Math.max(maxLines, Math.ceil((text.length+(value===1?1:0))/Math.floor((n.w-10)/14)));
    }
    n.btn=b;
    board.append(b);
  }
  const pitch=Math.max(39,21+maxLines*18);
  if(pitch>82)return null;
  const height=rows*pitch;
  board.style.height=height+"px";
  svg.setAttribute("viewBox","0 0 "+width+" "+height);
  for(const n of layout){
    n.y=(n.y+.5)*pitch;
    if(n.btn){
      n.btn.style.top=n.y+"px";
      n.btn.style.left=n.x+"px";
    }
  }
  for(const path of paths){
    const p=path[0], q=path.at(-1);
    let d="M"+(p.x+p.w/2)+" "+p.y;
    for(let i=1;i<path.length;i++){
      const a=path[i-1], b=path[i];
      const start=a.x+a.w/2, end=b.x-b.w/2;
      const mid=(end+start)*.5;
      d+=" C"+mid+" "+a.y+" "+mid+" "+b.y+" "+end+" "+b.y;
      if(!b.id)d+=" H"+(b.x+b.w/2);
    }
    const edge=document.createElementNS(ns,"path");
    edge.setAttribute("d",d);
    edge.dataset.value=values.get(p.id);
    if(related(p.id)&&related(q.id))edge.classList.add("related");
    svg.append(edge);
  }
  return board;
}

function local(v, box) {
  const {m}=v;
  const selected=m.nodes.get(v.focus);
  const destination=m.incoming.has(v.focus) ? v.focus : selected.to ||
    v.ans.rules.find(r=>r.from.includes(v.focus)).to;
  const items=el("div","local-reasons");
  for (const r of m.incoming.get(destination)) {
    const premises=el("div","local-premises");
    for(const p of r.from) premises.append(chip(v,p));
    const link=chip(v,r.id,"local-link");
    link.prepend(el("b","",r.from.length>1?"＋ ":"› "));
    items.append(el("div","local-route",premises,link));
  }
  box.append(el("div","local-view",el("small","",items.childElementCount>1?"每排是一条可单用的理由":"先看前提，再看推法"),items,chip(v,destination,"local-conclusion")));
  const rest=el("div","reason-options");
  for(const c of v.ans.claims) if(c.id!==destination) rest.append(chip(v,c.id));
  box.append(el("small","","转到其他判断"),rest);
}

export function flow(v, box) {
  const map=v.plain ? null : tree(v, box.clientWidth);
  if(map) {
    box.append(el("div","tree-caption",el("span","","材料与作者解释"),el("span","","点圆点看推法"),el("span","","全篇判断 →")));
    box.append(map);
    const tip=v.ans.claims.some(n=>v.m.incoming.get(n.id).length>1)?" · 多个圆点通向一项，理由可择一":"";
    box.append(el("small","tree-tip","◢ 作者解释　＋ 前提要合用　› 单项推导"+tip));
  } else local(v,box);
  const issues=el("div","reason-options");
  for (const c of v.ans.challenges) {
    const b=chip(v,c.target,"question-chip");
    b.textContent=c.label;
    issues.append(b);
  }
  box.append(el("div","reason-issues",el("small","","试着质疑"),issues));
}

export function field(v,box) {
  const f=v.ans.field;
  box.append(el("h2","",f.title),el("p","r-muted",f.note));
  const filter=el("select");
  const all=v.ans.sources;
  const groups=[
    ["全部材料",all],
    ["材料节点（先放下作者解释）",all.filter(s=>s.kind==="材料")],
    ...f.rows.map((label,y)=>[label,all.filter(s=>s.y===y)]),
    ...f.columns.map((label,x)=>[label,all.filter(s=>s.x===x)]),
  ].filter(([,set])=>set.length);
  const current=groups.findIndex(([,set])=>all.every(s=>set.includes(s)===!v.off.has(s.id)));
  if(current<0)filter.add(new Option("当前自选组合","-1"));
  groups.forEach(([label],i)=>filter.add(new Option(label,i)));
  filter.value=String(current);
  filter.onchange=()=>{
    const keep=groups[Number(filter.value)][1];
    all.forEach(s=>v.off.delete(s.id));
    v.change(all.filter(s=>!keep.includes(s)).map(s=>s.id),true);
  };
  box.append(el("label","reason-headline subset","只用哪些材料？",filter));
  const grid=el("div","reason-field "+(f.form==="时序"?"times":""));
  grid.style.setProperty("--columns",f.columns.length);
  grid.append(el("span"));
  f.columns.forEach((name,x)=>grid.append(el("strong","col-head",el("i","",String(x+1).padStart(2,"0")),name)));
  f.rows.forEach((name,y)=>{
    grid.append(el("strong","row-head",name));
    f.columns.forEach((_,x)=>{
      const items=el("div","field-cell");
      for(const s of v.ans.sources.filter(n=>n.x===x&&n.y===y)) items.append(chip(v,s.id));
      grid.append(items);
    });
  });
  box.append(grid);
  if(v.result.illustration&&!v.plain)
    box.append(button("去原图上看 →",()=>v.switchMode("plate"),"link"));
  if(v.result.figures.length&&!v.plain){
    const figs=el("details","r-figs",el("summary","","所选页上的图版 · "+v.result.figures.length+" 幅"));
    for(const f of v.result.figures){
      const caption=f.caption.split(/[.](?= )|｜/)[0];
      figs.append(button(caption+" · PDF "+f.p,()=>examine(v.work.book,f,v.openPage),"cut-way"));
    }
    box.append(figs);
  }
}

export function plateView(v, box) {
  const fig=v.result.illustration;
  const stage=el("div","reason-plate",el("canvas"));
  draw(stage.firstChild,v.work.book,fig);
  const bar=el("div","reason-options");
  const selected=fig.spots[v.spotIndex||0];
  const framing=el("span","r-frame");
  const [l,t,w,h]=selected.box;
  framing.style.cssText=`left:${l*100}%;top:${t*100}%;width:${w*100}%;height:${h*100}%`;
  stage.append(framing);
  fig.spots.forEach((spot,i)=>{
    const {box:[x,y,w,h],name,id}=spot;
    const act=()=>{v.spotIndex=i;v.switchMode("plate",id);};
    const b=button(String(i+1),act,"spot-number");
    b.style.cssText=`left:${100*(x+w)}%;top:${100*y}%`;
    b.title=name;
    b.setAttribute("aria-pressed",spot===selected);
    stage.append(b);
    const label=button((i+1)+" "+name,act,"cut-way");
    label.setAttribute("aria-pressed",spot===selected);
    bar.append(label);
  });
  const read=el("p","r-map-read",selected.detail);
  const controls=el("div","r-pages",button("放大图中局部 ↗",()=>examine(v.work.book,
    {...fig,spots:[selected,...fig.spots.filter(s=>s!==selected)]},v.openPage),"link"));
  for(const f of v.result.figures.filter(f=>f.p!==fig.p))
    controls.append(button("对看 "+f.caption.split(/[.](?= )/)[0]+" ↗",()=>examine(v.work.book,f,v.openPage),"link"));
  controls.append(button("看这处怎样进入推论 →",()=>v.switchMode("flow",selected.id),"link"));
  box.append(el("p","r-muted",fig.notice),stage,bar,read,controls);
}

export function setsView(v,box) {
  const {m,ans,off,focus}=v;
  const id=m.incoming.has(focus)?focus:m.nodes.get(focus).to||v.setFocus||ans.root;
  v.setTarget(id);
  const select=el("select");
  select.setAttribute("aria-label","选择要检验的判断");
  for(const n of ans.claims) select.add(new Option(n.label,n.id));
  select.value=id;
  select.onchange=()=>v.pick(select.value);
  box.append(el("div","reason-headline",el("h2","","最少要用哪些材料？"),select));
  const {supports,cuts}=m.sets(id,off);
  if(!supports.length) {
    box.append(el("p","","当前没有一套完整、无争议的理由。"));
    box.append(el("p","r-muted","把以下任一组条件还原即可。质疑是否真的解除，仍要回到原书核查。"));
    const fixes=el("div","reason-options");
    for(const ids of m.repairs(id,off)){
      const describe=k=>(m.incoming.has(k)?"解除质疑":m.nodes.get(k).from?"恢复推法":"放回材料")+"「"+v.label(k)+"」";
      fixes.append(button(ids.map(describe).join(" ＋ "),()=>v.change(ids,false),"cut-way"));
    }
    box.append(fixes);
    return;
  }
  const count=supports.length;
  const ancestor=m.ancestors(id);
  box.append(el("p","r-muted","每列是一套够用的材料。少掉其中任何一项，这一套就不够用了。横看一行，可以找出各套共用的材料。"));
  const matrix=el("table","basis-matrix");
  const top=matrix.createTHead().insertRow();
  top.append(el("th","","材料"));
  supports.forEach((set,i)=>{
    const b=button("只留 "+(i+1),()=>v.change(ans.sources.filter(s=>ancestor.has(s.id)&&!set.includes(s.id)).map(s=>s.id),true),"link");
    top.append(el("th","",b));
  });
  const body=matrix.createTBody();
  for(const n of ans.sources.filter(s=>ancestor.has(s.id))){
    const tr=body.insertRow();
    const matches=supports.map(set=>set.includes(n.id));
    const shared=count>1 && matches.every(Boolean);
    if(shared) tr.className="shared-basis";
    const cell=el("th","",chip(v,n.id));
    if(shared) cell.append(el("small","","共用"));
    tr.append(cell);
    for(const on of matches) {
      const dot=el("td",on?"has-basis":"",on?"●":"·");
      dot.setAttribute("aria-label",on?"需要":"未用");
      tr.append(dot);
    }
  }
  box.append(el("div","scroll-basis",matrix),el("h3","","撤掉哪一组，就没有完整、无争议的理由？"));
  const ways=el("div","reason-options");
  for(const ids of cuts) ways.append(button("− "+ids.map(v.label).join(" ＋ "),()=>v.change(ids,true),"cut-way"));
  box.append(ways,el("p","r-muted","每组都已缩到不能再少。只计图中的依据，各套可能来自同一批记录。"));
}

export function contrastView(v, box) {
  const c=v.result.contrast;
  if(!c) {box.textContent=v.result.contrastError || "没有可用的思想实验";return;}
  box.append(el("small","r-kicker","思想实验 · 以下材料均为假想"),
    el("h2","",c.question));
  const path=el("div","reason-paths");
  for(const [i,name] of c.names.entries()){
    const route=el("div","reason-path path-"+i,el("h3","",el("i","",i?"B":"A"),name));
    c.stages.forEach(s=>route.append(el("div","path-stop",el("small","",s.name),el("b","",s[i?"b":"a"]))));
    path.append(route);
  }
  const label={a:c.names[0],b:c.names[1],both:"仍难区分",neither:"两种都不合"};
  const common=el("div","reason-common",el("b","","最后看见的相同"),el("p","",c.common));
  box.append(path,common);
  function reveal(){
    const choice=el("div","reason-options");
    const explanation=el("div","contrast-answer");
    const decide=key=>{
      for(const b of choice.children) b.setAttribute("aria-pressed",b.dataset.key===key);
      explanation.replaceChildren(el("small","r-kicker","参考判断 · "+label[c.favors]),el("p","",c.reason),
        button("回到「"+v.label(c.target)+"」",()=>v.switchMode("flow",c.target),"link"));
    };
    for(const key of Object.keys(label)) {
      const b=button(label[key],()=>{
        v.choice(key);
        decide(key);
      },"cut-way");
      b.dataset.key=key;
      choice.append(b);
    }
    box.append(el("h3","","再添一件材料"),el("p","",c.reveal),choice,explanation);
    if(v.response) decide(v.response);
  }
  if(v.response || v.revealed) reveal();
  else {
    const b=button("加一条线索，试着分辨 →",()=>{b.remove();v.reveal();reveal();},"r-action");
    box.append(b);
  }
}

export function ratio(box, state) {
  box.append(el("small","r-kicker","假想演出 · 每人只担任一种角色"),
     el("h2","","听奏比翻倍，听众一定增加吗？"),
     el("p","r-muted","每一组放 1 个奏者，方便比较听众人数。分组不代表站位。"));
  const rows=el("div","crowds");
  const range=el("input");
  range.type="range";range.min=1;range.max=4;range.value=state.players||2;
  const found=el("input");found.type="checkbox";found.checked=Boolean(state.clue);
  const result=el("p","ratio-result");
  result.setAttribute("aria-live","polite");
  function update(){
    const n=Number(range.value);
    rows.replaceChildren();
    for(const [name,players,per] of [["第一场",4,3],["第二场",n,6]]){
      const row=el("div","audience",el("div","counts",el("b","",name+"　"+per+" ∶ 1"),
        el("span","","● 听众 "+players*per+" 人"),el("span","","■ 奏者 "+players+" 人")));
      for(let j=0;j<4;j++){
        const group=el("span","people");
        if(j<players){
          for(let k=0;k<per;k++)group.append(el("i"));
          group.append(el("i","performer"));
        }
        row.append(group);
      }
      rows.append(row);
    }
    result.textContent="听奏比翻倍，第二场的听众"+(n===2?"和第一场一样多":n>2?"增加了 "+(6*n-12)+" 人":"减少了 6 人")+"。";
    if(found.checked){
      result.append(el("b","",n<3?"排除这组人数":"这组人数仍可能"),
        "按 6 ∶ 1 算，能容下 13 名听众的最小整数组合是 18 听、3 奏。这时听众增加和奏者减少同时发生。");
    }
    state.players=n; state.clue=found.checked;
  }
  range.oninput=found.onchange=update;
  update();
  box.append(rows,el("label","ratio-input","拖动第二场的奏者人数",range),
    el("label","ratio-clue",found,"加入线索　第二场同一刻，广场一侧数到 13 位听众"),result);
}

export function phrasesView(v,box) {
  const data=v.result.phrases;
  box.append(el("h2","",data.title));
  const keys=el("nav","phrase-keys");
  const pair=el("div","phrase-pair");
  const verdict=el("div","phrase-finding");
  function show(index){
    v.phraseIndex=index;
    const row=data.rows[index];
    [...keys.children].forEach((b,i)=>b.setAttribute("aria-pressed",i===index));
    pair.replaceChildren();
    ["a","b"].forEach((name,i)=>{
      const {ref,quote,gloss}=row[name];
      const side=el("section","phrase-side",el("strong","",data.sides[i]));
      if(!ref){
        side.append(el("em","r-muted","此处未见记录"),el("p","",gloss));
      }else{
        const r=v.result.refs[ref];
        const [before,after]=r.q.split(quote);
        const block=el("blockquote","phrase-original",el("mark","",quote));
        const expand=button("展上下文",()=>{
          if(block.classList.toggle("expanded")) {
            block.prepend(before);block.append(after);expand.textContent="只看关键词";
          } else {
            block.replaceChildren(el("mark","",quote));expand.textContent="展上下文";
          }
        },"link");
        block.lang="en";
        side.append(block,el("p","",gloss),el("div","r-pages",
          button("PDF "+r.p+" ↗",()=>v.openPage(r.p,r.q),"link"),expand));
      }
      pair.append(side);
    });
    verdict.replaceChildren(el("p","",row.finding));
    if(row.a.ref&&row.b.ref){
      const btn=button("把这两处连到全篇图 →",()=>v.connect(row.a.ref,row.b.ref,data.limit),"link");
      btn.dataset.trialHide="";
      verdict.append(btn);
    }
  }
  data.rows.forEach((r,i)=>keys.append(button(r.name,()=>show(i))));
  box.append(keys,pair,verdict,el("h3","","合读之后"),el("p","",data.take),el("p","r-muted",data.limit));
  show(v.phraseIndex||0);
}
