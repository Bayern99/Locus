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
    const d=await page.evaluate(measureView);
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
