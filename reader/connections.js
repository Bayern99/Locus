import {escapeHtml as h} from "../web/catalog.js";
import {journal} from "./journal.js";
import {button, modal, sourceView} from "./plates.js";

function connections({work,release,openPage,notify,go}) {
  const store = journal("atlas-" + work.id, release, notify);
  const refs = new Map();
  for (const t of work.threads) for (const n of t.nodes) {
    for (const r of n.refs) refs.set(r.key,r);
  }
  for (const e of work.edges) for (const r of [e.from,e.to]) refs.set(r.key,r);
  for (const r of work.lab?.refs || []) refs.set(r.key,r);
  let pending;

  function pick(p, apply) {
    const {dialog,body,frame}=sourceView(work.book,{page:p,quote:""});
    const bar=document.createElement("div");
    const info=document.createElement("span");
    info.textContent="翻到正文任一页，在“本页文字”中选取 8–320 个字符。";
    info.setAttribute("role","status");
    bar.className="tools passage";
    const select=button("取用选中的原句", async ()=>{
      const doc=frame.contentDocument;
      const selection=doc.getSelection();
      const params=new URL(frame.contentWindow.location.href).searchParams;
      const quote=selection?.toString().trim();
      if(!quote || !doc.querySelector(".extraction")?.contains(selection.anchorNode) ||
        params.get("book")!==work.book || !params.has("page")) {
        info.textContent="请在这部作品正文原页的提取文字中选定一句。";
        return;
      }
      select.disabled=true;
      try {
        const r=await fetch("/api/atlas/passage",{method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({id:work.id,release,p:Number(params.get("page")),q:quote})});
        if(!r.ok) throw Error(await r.text());
        const ref=await r.json();
        if(!dialog.open) return;
        if(!refs.has(ref.key)) {
          store.append("passage",{ref});
          refs.set(ref.key,ref);
        }
        dialog.close();
        apply(refs.get(ref.key));
      } catch(error) {
        info.textContent=error.message;
      } finally {select.disabled=false;}
    },"solid");
    bar.append(select,info);
    body.prepend(bar);
  }

  function edges() {
    return store.entries("link").map(e => ({
      id:e.key, kind:"我的推想", label:e.note.slice(0,6), title:e.note.slice(0,36) + (e.note.length>36 ? "…" : ""),
      result:e.note, ask:e.test, from:e.from, to:e.to
    }));
  }

  function candidate(entry) {
    const {body} = modal("Codex 的推想 · 待核查","compare");
    const a = entry.answer;
    const part=(title,k)=>`<h4>${title}</h4><p>${h(a[k])}</p>`;
    body.innerHTML = `<h3>${h(entry.note)}</h3><details><summary>从原句到推论 · PDF ${entry.from.p}、${entry.to.p}</summary>
      ${part("已有认识","prior")}${part("怎样推得","reason")}${part("必要条件","premise")}
      <div class="twin basis"></div></details>
      <div class="twin hypotheses">
        <section class="lane-0">${part("新解释","gain")}${part("若成立，预期看到什么","prediction")}</section>
        <section class="lane-1">${part("另一种解释","alternative")}${part("什么会使新解释失效","disconfirm")}</section>
      </div>
      ${part("怎样区分 · 待检验","test")}
      <details><summary>带回原书再问</summary>${part("重读原文","reread")}${part("继续追问","next")}</details>`;
    const groups = new Map();
    for (const r of a.basis) {
      const p=Number(r.ref.slice(1));
      if(!groups.has(p)) {
        const col=document.createElement("div");
        groups.set(p,col);
        body.querySelector(".basis").append(col);
      }
      groups.get(p).append(button(r.role+" · PDF "+p+" ↗",()=>openPage(p,r.quote),"citation"));
    }
    if (entry.version===release) {
      body.append(button("核对后写下我的判断 →",()=>edit(entry.from,entry.to,a.disconfirm),"link"));
    }
  }

  function edit(from, to, ask = "") {
    for(const {ref} of store.entries("passage")) refs.set(ref.key,ref);
    for(const ref of [from,to]) {
      if(ref && !refs.has(ref.key)) {
        store.append("passage",{ref});
        refs.set(ref.key,ref);
      }
    }
    const list = [...refs.values()].sort((a,b) => a.p-b.p);
    const {body, dialog} = modal("把两处原文连起来", "editor");
    const draft = store.draft("pair") || [];
    const pair = [from || refs.get(draft[0]) || work.edges[0].from,
                  to || refs.get(draft[1]) || work.edges[0].to];
    body.innerHTML = `<div class="twin"></div>
      <label>把它们放在一起，你多看到了什么？<textarea rows="3" maxlength="1800"></textarea></label>
      <label>还有什么解释？看到什么会改判？<textarea rows="2" maxlength="1400"></textarea></label>
      <div class="tools"></div><p class="muted feedback" role="status"></p>
      <details class="assistant"><summary>请 Codex 推敲这条联系</summary>
      <p>将上面两栏、所选原句及所在页的文字、核对注与作品概述发送给本机已登录的 Codex。候选单独保存在“我的连线”。</p></details>`;
    const fields = body.querySelectorAll("textarea");
    const info = body.querySelector(".feedback");
    function key() {return pair.map(r=>r.key).join("/");}
    function recover() {
      const data = store.draft(key()) || {};
      fields[0].value = data.note || "";
      fields[1].value = data.test || "";
      fields[1].placeholder = pair[0]===from && pair[1]===to ? ask : "";
      store.save("pair",pair.map(r=>r.key));
    }
    function contents() {
      return {from:pair[0],to:pair[1],note:fields[0].value.trim(),test:fields[1].value.trim()};
    }
    for (const field of fields) field.oninput = ()=>store.save(key(), contents());
    pair.forEach((ref,i) => {
      const div = document.createElement("div");
      const sel = document.createElement("select");
      sel.setAttribute("aria-label",i ? "另一处" : "第一处");
      const option=r=>new Option("PDF "+r.p+" · "+(r.personal?r.q.slice(0,32):r.why),r.key);
      for (const r of list) sel.add(option(r));
      sel.value = ref.key;
      const block = document.createElement("blockquote");
      block.textContent = ref.q;
      sel.onchange = () => {
        pair[i]=refs.get(sel.value);
        block.textContent=pair[i].q;
        recover();
        info.textContent="";
      };
      div.append(sel,block,button("核对原句 ↗",()=>openPage(pair[i].p,pair[i].q),"link"));
      div.append(button("从正文另选",()=>pick(pair[i].p,r=>{
        for(const chooser of body.querySelectorAll("select")) {
          if(![...chooser.options].some(o=>o.value===r.key)) chooser.add(option(r));
        }
        sel.value=r.key;
        sel.onchange();
      }),"link"));
      body.querySelector(".twin").append(div);
    });
    recover();
    function valid() {
      if(pair[0].key === pair[1].key) info.textContent="请选两句不同的原文。";
      else if(!fields[0].value.trim()) info.textContent="先写下你看到的联系或想追问的问题。";
      else return true;
      return false;
    }
    body.querySelector(".tools").append(button("保存到全篇图", () => {
      if(!valid()) return;
      const e = store.append("link",contents());
      go({view:"whole",edge:e.key});
    },"solid"));
    const run = button("发送给 Codex", async () => {
      if (!valid()) return;
      if (pending) {info.textContent="已有一条推想正在处理中。";return;}
      run.disabled = true;
      pending = true;
      const data = contents();
      const query = {scope:"atlas", id:work.id,release, refs:pair.map(r=>r.personal ? {p:r.p,q:r.q} : r.key),
        note:[data.note,data.test].filter(Boolean).join("\n")};
      info.textContent="Codex 正在读这两页，请保留当前网页。";
      try {
        const r = await fetch("/api/continue/run", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(query)});
        if(!r.ok) throw Error(await r.text());
        const entry=store.append("candidate",{...data,...await r.json()});
        info.textContent="已保存候选。";
        if(dialog.open) candidate(entry);
        else notify("新推想已存入“我的连线”。");
      } catch (e) {
        const msg="未生成候选。"+e.message;
        info.textContent=msg;
        if(!dialog.open) notify(msg);
      } finally {
        pending=false;
        run.disabled=false;
      }
    });
    body.querySelector(".assistant").append(run);
  }

  function show() {
    const {body} = modal("我的连线");
    body.innerHTML=`<p>${h(work.name)} · 保存在当前浏览器</p><div class="tools"></div>`;
    body.querySelector(".tools").append(button("连接两处原文",()=>edit(),"solid"),button("导出记录",store.download));
    for (const entry of store.entries(null,true).reverse()) {
      if(entry.type==="passage") continue;
      const previous = entry.version !== release;
      const el = document.createElement("section");
      el.className = "entry";
      el.innerHTML=`<small>${previous ? "旧版 · 需重核 · " : ""}PDF ${entry.from.p} ＋ ${entry.to.p}</small>
        <p>${h(entry.note)}</p>`;
      if(previous) {
        el.insertAdjacentHTML("beforeend",`<p>${h(entry.test)}</p><blockquote>${h(entry.from.q)}</blockquote>
          <blockquote>${h(entry.to.q)}</blockquote>`);
      }
      if (entry.type==="candidate") el.append(button("查看模型候选",()=>candidate(entry),"link"));
      else if (!previous) el.append(button("在全篇图中查看 →",()=>go({view:"whole",edge:entry.key}),"link"));
      body.append(el);
    }
  }
  return {show,edit,edges};
}

export { connections };
