// browser_probe.py provides cfg. Samples are taken inside the page, across two paint frames.
const fs = await import("node:fs/promises");
const cryptoNode = await import("node:crypto");
const task = await taskSpace(cfg.space || "学习页独立计时");
const page = (await task.pages())[0];
const report = {date:new Date().toISOString(),base:cfg.base,modeLoads:[],feedback:[],warmup:[],
  evidence:[],pageImages:[],comparison:{},failed:[]};
const persist = () => fs.writeFile(cfg.output, JSON.stringify(report,null,2));
try {
  await page.cdp("Page.bringToFront",{});
  const injected = await page.cdp("Page.addScriptToEvaluateOnNewDocument",{source:`
    document.addEventListener("palace:painted", e => {
      if (e.detail.action==="open" && !window.openPaintAt) window.openPaintAt=performance.now();
    });`});
  for (const mode of ["visual","text"]) {
    await page.goto(cfg.base+"?topic=taosi&mode="+mode+"#inventory");
    await page.waitForSelector('[data-app-ready="true"]');
    const d=await page.evaluate(async()=>{
      await window.palace.whenPainted;
      const bag=await (await fetch("/api/topic?id=taosi")).json();
      const lock=await (await fetch("/study/lock.json")).json();
      if(bag.release!==lock.teachingRelease)throw Error("教学发布与冻结记录不符");
      const verifiedWebFiles=[];
      for(const [file,expected] of Object.entries(lock.files).filter(([file])=>file.startsWith("web/"))){
        const source=await (await fetch("/"+file,{cache:"no-store"})).arrayBuffer();
        const checksum=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",source)),x=>x.toString(16).padStart(2,"0")).join("");
        if(checksum!==expected)throw Error(file+" 与冻结版不一致");
        verifiedWebFiles.push(file);
      }
      // Install transient research instrumentation in this isolated page; each call tests a real control.
      const pick=s=>document.querySelector(s);
      const frames=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      const indexed=Object.fromEntries(bag.evidence.map(e=>[e.id,e]));
      window.calibrateView = async function(id,action,key) {
        const place=bag.places.find(p=>p.id===id);
        if(action==="select"){
          pick('#route [data-place-id="'+id+'"]').click();await window.palace.whenPainted;return;
        }
        if(action==="feedback"){
          pick('[data-action="conceal"]')?.click();
          const b=pick('[data-action="reveal"]');
          if(!b)throw Error(id+" 缺少展开控件");
          const start=performance.now();b.click();await frames();const ms=performance.now()-start;
          const fb=pick('[data-feedback-ready="'+id+'"]');
          const cards=[...fb.querySelectorAll("[data-evidence-id]")];
          if(!fb.getBoundingClientRect().height||cards.map(c=>c.dataset.evidenceId).sort().join("|")!==place.evidence.slice().sort().join("|"))
            throw Error(id+" 证据数不符");
          for(const field of [...place.explanation,...place.conditions,place.alternative,place.update])
            if(!fb.textContent.includes(field))throw Error(id+" 解释不全");
          for(const card of cards)if(!card.textContent.includes(indexed[card.dataset.evidenceId].observation)||
                                    !card.querySelector('a,button[data-action="inspect"]'))throw Error(id+" 缺出处");
          return {ms:+ms.toFixed(2),focused:document.hasFocus(),visible:document.visibilityState};
        }
        const fb=pick('[data-feedback-ready="'+id+'"]');
        const cards=[...fb.querySelectorAll('button[data-action="inspect"]')];
        const links=[...fb.querySelectorAll('a[data-action="page"]')];
        if(action==="list")return {evidence:[...new Set(cards.map(c=>c.dataset.id))],
          images:[...new Set(links.map(a=>a.href))],
          text:[...fb.querySelectorAll(".argument,.argument-parts,.comparison-table,.evidence-card")]
                 .map(e=>e.textContent.replace(/\s+/g," ").trim()).join("\n")};
        let ms,width;
        if(action==="card"){
          const b=cards.find(c=>c.dataset.id===key);const start=performance.now();b.click();await frames();
          ms=performance.now()-start;
          if(!pick('[data-evidence-ready="'+key+'"]')?.textContent.includes(indexed[key].observation))throw Error(key+" 证据未就绪");
        }else{
          const a=links.find(a=>a.href===key);const start=performance.now();a.click();
          const img=pick("#source-frame");await img.decode();await frames();ms=performance.now()-start;width=img.naturalWidth;
          if(!width||img.dataset.pageReady!=="true")throw Error(key+" 原页未就绪");
        }
        pick('#sheet [data-action="close"]').click();return {ms:+ms.toFixed(2),width};
      };
      return {ids:bag.places.map(p=>p.id),release:bag.release,ms:window.openPaintAt,ua:navigator.userAgent,
              viewport:[innerWidth,innerHeight,devicePixelRatio],lock:lock.digest,verifiedWebFiles};
    });
    report.lock=d.lock;report.verifiedWebFiles=d.verifiedWebFiles;report.release=d.release;report.browser=d.ua;report.viewport=d.viewport;report.modeLoads.push({mode,firstPaintMs:d.ms});
    for(const id of d.ids){
      const visit=(action,key)=>page.evaluate(async ([id,a,k])=>window.calibrateView(id,a,k),[id,action,key]);
      await visit("select");
      for(let i=0;i<30;i++){
        const result=await visit("feedback");
        (i<5?report.warmup:report.feedback).push({mode,place:id,...result});
        if(i%5===4)await persist();
      }
      const list=await visit("list");
      (report.comparison[id]||={})[mode]=cryptoNode.createHash("sha256").update(list.text).digest("hex");
      for(const key of list.evidence)report.evidence.push({mode,place:id,id:key,...await visit("card",key)});
      for(const key of list.images)report.pageImages.push({mode,place:id,path:new URL(key).pathname,...await visit("image",key)});
      await persist();
    }
  }
  for(const [id,h] of Object.entries(report.comparison))if(h.visual!==h.text)throw Error(id+" 视图正文不一致");
  await page.cdp("Page.removeScriptToEvaluateOnNewDocument",{identifier:injected.identifier});
  report.completed=true;
}catch(e){report.failed.push(String(e));throw e;}finally{await persist();}
console.log({space:task.spaceId,samples:report.feedback.length,decoded:report.pageImages.length,failed:report.failed});
