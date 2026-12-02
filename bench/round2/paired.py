"""Rebuild the self-contained comparison from the five recorded stages and model attempts."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOPICS = HERE.parents[1] / "topics"

STAGES = [
    ("dev", "initial", "陶寺 · 首次统合", "9147e6e18c0c5e1d4723",
     "首次只给李旻的图文。两侧均保留各自产生的地标、解释和表格。"),
    ("dev", "addition", "陶寺 · 加入第二书", "471f4c30c2fdbbdb9e10",
     "发布稿从同一原答中补出两项数值对应的引句和表格。这里只重新编排依据，没有再调用模型。"),
    ("dev", "withdrawal", "陶寺 · 移除关键页", "1b99ba0460ba5f4497cf",
     "这是试验分支。操作者从可用材料中移除 Stromberg PDF 110。两位作者的原作仍照原版发表。历史判断可能提到该页，当前推断只能使用剩余材料。"),
    ("held", "initial", "二里头 · 首次统合", "e5269bd087eecdcd48d5",
     "图 5.7 的 attached 所指有歧义。旧稿与新版原答都把铃、杖的连接写得过强。首发版收窄了依据摘要，但一条作用说明仍写成“图题把铃与杖相连”。原答还因跨页引用图号被程序误挡。"),
    ("held", "addition", "二里头 · 加入第二书", "82b5b08ffd3d1f806647",
     "旧稿和新版首次追加原答都把图题中的系挂关系写得过强。新版首次追加原答未发布。把已审订的解释带入后补跑一轮，发布稿收窄了这项判断。此轮已接触留出题。"),
]


def read(path):
    return json.loads(path.read_text())


def stage(case, step, title, version, note):
    topic = "taosi-setting" if case == "dev" else "held-bells"
    root = TOPICS / topic
    release = read(root / "releases" / version / "topic.json")
    proposal = release["synthesis"]["proposal"]
    versions = [{"label": "发布稿" if step != "withdrawal" else "移除材料后的试验分支", "version": version}]
    files = [proposal]
    if (case, step) == ("held", "addition"):
        files.insert(0, "b40807540d7645")
    for prop in files:
        record = read(root / "proposals" / prop / "attempts" / "1.json")
        label = "模型原答"
        if record.get("error"):
            label = "首次模型原答 · 被程序退回"
        elif len(files) > 1:
            label = "首次追加原答 · 未发布" if prop != proposal else "带入审订内容后重跑的原答"
        versions.append({"label":label,"raw":record["answer"],"error":record.get("error")})
    old = read(HERE / "assisted" / case / (step + "-topic.json"))
    assert release["question"] == old["question"]
    for e in release["evidence"]:
        for key in ("offsets","links"):
            e.pop(key,None)
    return {"label": title, "note": note, "old": old, "versions": versions,
            "new": {k:release[k] for k in ("id","title","subtitle","question","sources","places","evidence","changes")}}


HTML = r"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>知识统合 · 前后对读</title>
<style>
:root{color-scheme:light;--ink:#222e29;--forest:#294536;--red:#8d4235;--muted:#58645c;--rule:#cecfc2;--paper:#f7f5ed;--serif:"Songti SC","Noto Serif CJK SC",serif}
*{box-sizing:border-box}
body{color:var(--ink);background:var(--paper);font:15px/1.75 "PingFang SC",system-ui,sans-serif;margin:auto;max-width:1540px;padding:18px clamp(16px,3vw,44px);height:100dvh;display:flex;flex-direction:column;overflow-wrap:anywhere}
header,.chooser,.column-head{display:flex;align-items:baseline;gap:9px 26px;flex-wrap:wrap}
header{justify-content:space-between}
h1,h2,h3,h4,p,ul,blockquote{margin:0}
h1{font:700 27px/1.3 var(--serif)}
h2{font:700 21px/1.4 var(--serif);color:var(--forest)}
h3{font:700 22px/1.5 var(--serif);margin:8px 0 4px}
h4,b{font-size:14px;color:var(--forest)}
p,blockquote{white-space:pre-line}
p,p+p{margin-top:9px}
small,.muted{color:var(--muted);font-size:13px}
label{font-size:14px;font-weight:600}select{font:inherit;color:var(--ink);padding:5px 8px;border:1px solid #aeb7a8;border-radius:3px;max-width:100%;background:white}
#question{font:650 18px/1.6 var(--serif)}
#note{color:var(--red);font-size:14px;line-height:1.6}
main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;min-height:0;flex:1;margin-top:16px}
.column{background:#fcfbf6;min-height:0;display:flex;flex-direction:column;border-top:2px solid var(--forest)}
.column-head{padding:12px 18px;border-bottom:1px solid var(--rule)}
.column-head select{font-size:14px;flex:1;max-width:100%;min-width:0}
.book{flex:1;overflow:auto;padding:0 clamp(14px,1.75vw,26px) 4rem}
article{margin:18px 0;padding:4px 0 18px;border-bottom:1px solid var(--rule)}
summary{color:var(--forest);cursor:pointer;font-size:14px;line-height:1.6}
details{margin:10px 0}
.source{border-left:2px solid var(--rule);padding-left:12px;font-size:14px}
blockquote{margin:9px 0;padding:4px 12px;background:var(--paper);font:16px/1.6 Georgia,serif}
.why{border-left:2px solid var(--red);padding-left:11px;font-size:14px}
.claim{font:650 18px/1.6 var(--serif)}
.warning,.locus{color:var(--red);font-size:13px;font-weight:600}
.locus{display:flex;align-items:baseline;gap:16px;justify-content:space-between}
a{color:var(--forest);text-underline-offset:3px}
ul{padding-left:1.4em}
.basis{padding:8px 0;border-top:1px solid var(--rule)}
.table{overflow:auto;margin:15px 0}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{border:1px solid var(--rule);padding:6px 8px;min-width:72px;text-align:start}
thead{background:#e8ecdf}
caption{text-align:start;font-weight:650}
@media(max-width:760px){body{height:auto}main{display:flex;flex-direction:column}.book{max-height:60dvh}.chooser{align-items:start}.column-head select{flex-basis:100%}.column{min-width:0}}
</style>
<header><h1>知识统合 · 前后对读</h1><div class="chooser">
<label>阶段 <select id="stage"></select></label><label>新版结果 <select id="variant"></select></label></div></header>
<p id="question"></p>
<p class="muted">同题同页，两侧可分别选择地标和滚动。点击出处展开记录。学习页链接需要本机服务。这里展示工具生成结果。</p>
<p id="note"></p>
<main><section class="column" id="old"></section><section class="column" id="new"></section></main>
<script type="application/json" id="data">PAYLOAD</script>
<script>
const stages=JSON.parse(document.getElementById("data").textContent);
const status={supported:"有依据",conditional:"有条件成立",disputed:"有争议",insufficient:"依据不足"};
const role={support:"支持",challenge:"异议",limit:"限制",context:"背景"};
const views={single:"一条依据",joint:"各项材料的贡献",gap:"证据缺口",chain:"前提与推断",conflict:"支持与异议"};
const id=s=>document.getElementById(s);
function node(parent,tag,text="",cls=""){
  const el=document.createElement(tag);
  el.textContent=text; el.className=cls; parent.append(el); return el;
}
function detail(parent,label,cls=""){
  const el=node(parent,"details","",cls); node(el,"summary",label);return el;
}
function line(parent,label,text,cls=""){
  if(!text)return;
  const p=node(parent,"p","",cls);node(p,"b",label+"　");p.append(text);return p;
}
function table(parent,t){
  if(!t?.rows?.length)return;
  const scroller=node(parent,"div","","table");scroller.tabIndex=0;
  const tb=node(scroller,"table");
  if(t.caption)node(tb,"caption",t.caption);
  const tr=node(node(tb,"thead"),"tr");for(const h of t.headers)node(tr,"th",h);
  const body=node(tb,"tbody");
  for(const row of t.rows){const tr=node(body,"tr");row.forEach((value,i)=>node(tr,i?"td":"th",value))}
}
function render(side,data,variant){
  const pane=id(side); pane.replaceChildren();
  const raw=variant?.raw, version=variant?.version;
  const places=raw?.claims || data.places;
  const sources=new Map(data.sources.map(s=>[s.id,s]));
  const anchors=new Map(data.evidence.map(e=>[e.id,e]));
  const labels=new Map();
  for (const stage of stages.filter(s=>s.new.id===data.id)) {
    for(const e of stage.new.evidence)labels.set(e.id,stage.new.sources.find(s=>s.id===e.source).creator+" · PDF "+e.pages.join("、"));
  }
  const records=raw ? raw.records.map(e=>({...e,id:e.ref,source:anchors.get(e.ref)?.source,pages:anchors.get(e.ref)?.pages})) : data.evidence;
  const byId=new Map(records.map(e=>[e.id,e]));
  const names=new Map(places.map(p=>[p.id,p.landmark]));
  function where(ref){
    const e=byId.get(ref);
    if(!e)return labels.get(ref)||ref;
    return (sources.get(e.source)?.creator||ref)+(e.pages?.length?" · PDF "+e.pages.join("、"):"");
  }
  function evidence(parent,ref){
    const e=byId.get(ref);
    if(!e){node(parent,"p",where(ref));return}
    const t=detail(parent,where(ref)+(e.locator && !/^PDF \d+$/.test(e.locator)?" · "+e.locator:""),"source");
    node(t,"small",[e.kind,e.printed && "印刷页 "+e.printed].filter(Boolean).join(" · "));
    node(t,"p",e.observation);
    for(const text of e.excerpts||[])node(t,"blockquote",text);
    line(t,"核证",e.check);
    line(t,"提及对象或出处",e.shared?.join("、"));
    line(t,"依赖记录",e.dependsOn?.map(r=>where(r)+" · "+byId.get(r)?.locator).join("、"));
  }
  const head=node(pane,"div","","column-head");
  node(head,"h2",side==="old"?"旧技能 · 模型原答":"新工具 · "+variant.label);
  const choice=node(head,"select");choice.setAttribute("aria-label",head.textContent+"地标");
  choice.add(new Option("全部地标",""));
  const body=node(pane,"div","","book");body.tabIndex=0;
  if(variant?.error)line(body,"程序当时返回",variant.error,"warning");
  if(raw)node(body,"p","下列内容取自模型原答。来源名称和页号按输入编号补入。","muted");
  const bibliography=detail(body,"专题与来源");
  node(bibliography,"h4",data.title);node(bibliography,"p",data.subtitle);
  for(const s of data.sources){
    line(bibliography,s.creator,s.title);node(bibliography,"small",s.edition);
    if(!raw)node(bibliography,"p",typeof s.reading === "string" ? s.reading : "精读档案标注已读 "+s.reading.read+" 节");
  }
  if(!raw){
    const log=detail(body,"历次修订记录");
    for(const change of data.changes)line(log,change.date,change.summary);
  }
  for(const p of places){
    choice.add(new Option(p.landmark+" · "+p.title,p.id));
    const section=node(body,"article");section.dataset.place=p.id;
    const head=node(section,"div",p.landmark,"locus");
    if(version){
      const a=node(head,"a","进入这一版学习页 ↗");a.target="_blank";a.rel="noopener";
      a.href="http://127.0.0.1:8427/?topic="+encodeURIComponent(data.id)+"&release="+version+"#"+encodeURIComponent(p.id);
    }
    node(section,"h3",p.title);node(section,"p",p.question,"muted");
    const r=raw?p:p.reasoning;
    if(r){
      node(section,"p",status[r.status]+(views[r.view]?" · "+views[r.view]:""),"warning");
      node(section,"p",r.conclusion,"claim");
      if(r.delta){
        const d=r.delta;
        line(section,"修订依据",d.why,"why");
        const delta=detail(section,"对照上次判断");
        line(delta,status[d.previousStatus],d.previous);
        for(const [key,label] of [["added","纳入"],["changed","变更"],["removed","撤下"]])
          line(delta,label,d[key].map(where).join("、"));
      }else line(section,"组织理由",r.why);
    }
    for(const txt of p.explanation)node(section,"p",txt);
    table(section,p.comparison);
    line(section,"成立条件",p.conditions.join("\n"));
    line(section,"竞争解释",p.alternative);line(section,"怎样改判",p.update);
    const exercise=detail(section,"预测与闭卷重建");
    line(exercise,"预测",p.prediction);line(exercise,"重建",p.recall);
    if(!r)for(const ref of p.evidence)evidence(section,ref);
    else {
      for(const q of r.requires)line(section,"前提 · "+names.get(q.id),q.reason);
      for(const rel of r.basis){
        const item=node(section,"div","","basis");
        line(item,role[rel.role],rel.reason);
        evidence(item,rel.ref);
      }
    }
  }
  const ledger=detail(body,"本稿全部依据");
  for(const e of records)evidence(ledger,e.id);
  choice.onchange=()=>{
    for(const el of body.querySelectorAll("article"))el.hidden=!!choice.value && el.dataset.place!==choice.value;
    body.scrollTop=0;
  };
}
const stage=id("stage"), variant=id("variant");
for(const [index,s] of stages.entries())stage.add(new Option(s.label,index));
function selectVariant(){
  const s=stages[stage.value];render("new",s.new,s.versions[variant.value]);
}
stage.onchange=()=>{
  const s=stages[stage.value];
  id("question").textContent=s.new.question;id("note").textContent=s.note;
  variant.replaceChildren();s.versions.forEach((v,i)=>variant.add(new Option(v.label,i)));
  render("old",s.old);selectVariant();
};
variant.onchange=selectVariant;stage.onchange();
</script></html>
"""


if __name__ == "__main__":
    data = [stage(*args) for args in STAGES]
    body = json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    (HERE/"前后对读.html").write_text(HTML.replace("PAYLOAD",body))
