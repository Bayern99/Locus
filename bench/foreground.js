/* Executes only on the isolated benchmark port. Uses the same controls as the automation run. */
document.addEventListener("palace:painted",e=>{
  if(e.detail.action === "open" && !window.openPaintAt) window.openPaintAt = performance.now();
});

async function foregroundRun(){
  const record = {date:new Date().toISOString(),base:location.origin,modeLoads:[],feedback:[],
    warmup:[],evidence:[],pageImages:[],comparison:{},failed:[]};
  async function checkpoint(){
    const reply=await fetch("/result",{method:"POST",body:JSON.stringify(record)});
    if(!reply.ok)throw Error("无法保存本机计时");
  }
  try {
    while(!document.querySelector('[data-app-ready="true"]'))await new Promise(r=>setTimeout(r,30));
    const d=await measureView();
    Object.assign(record,{lock:d.lock,verifiedWebFiles:d.verifiedWebFiles,release:d.release,browser:d.ua,viewport:d.viewport});
    record.modeLoads.push({mode:"visual",firstPaintMs:d.ms});
    document.title="记忆宫殿 · 正在计时";
    await checkpoint();
    for (const mode of ["visual","text"]){
      document.querySelector('[data-action="mode"][data-mode="'+mode+'"]').click();
      for(const id of d.ids){
        await window.calibrateView(id,"select");
        for(let i=0;i<30;i++){
          const row=await window.calibrateView(id,"feedback");
          (i<5?record.warmup:record.feedback).push({mode,place:id,...row});
        }
        const list=await window.calibrateView(id,"list");
        const bytes=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(list.text));
        (record.comparison[id]||={})[mode]=Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,"0")).join("");
        for(const key of list.evidence)record.evidence.push({mode,place:id,id:key,...await window.calibrateView(id,"card",key)});
        for(const key of list.images)record.pageImages.push({mode,place:id,path:new URL(key).pathname,...await window.calibrateView(id,"image",key)});
        await checkpoint();
      }
    }
    if(Object.values(record.comparison).some(h=>h.visual!==h.text))throw Error("空间和文字的内容不同");
    record.completed=true;
  }catch(e){record.failed.push(String(e));}
  await checkpoint();
  if(record.completed && new URLSearchParams(location.search).has("continue")) {
    location.replace("http://127.0.0.1:8427/");
    return;
  }
  document.body.replaceChildren();
  const text=document.createElement("p");text.textContent=record.completed?
    "已完成 200 次界面调取计时。设备记录已保存在本地。":"设备计时中断。"+record.failed.join(" ");
  text.style.cssText="margin:4rem auto;text-align:center";document.body.append(text);
}
foregroundRun();
