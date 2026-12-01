// Diagnostic follow-up. Compare trusted mouse actions with a control that only changes one label.
const fs=await import("node:fs/promises"),t=await taskSpace(cfg.space||"学习页画面诊断"),p=(await t.pages())[0];
await p.cdp("Page.bringToFront",{});
await p.goto(cfg.base+"?mode=visual#foot");await p.waitForSelector('[data-app-ready="true"]');
const result={date:new Date().toISOString(),rows:[],focusFeedback:cfg.focusFeedback,error:null};
await p.evaluate(focusFeedback=>{
  if(focusFeedback)document.addEventListener("click",e=>{if(e.target.closest('[data-action="reveal"]')){const h=document.querySelector('[data-feedback-ready] h3');h.tabIndex=-1;h.focus({preventScroll:true});h.scrollIntoView({block:"nearest",behavior:"instant"});}});
  const b=document.createElement('button');b.id="frame-control";b.type="button";b.textContent="画面计时";
  b.style.cssText="position:fixed;right:8px;top:6px;z-index:99";document.body.append(b);
  b.addEventListener("click",()=>{b.textContent="画面 "+performance.now().toFixed(0)});
  window.frameResults=[];
  document.addEventListener("click",e=>{
    const action=e.target.closest('[data-action="reveal"]')?"feedback":e.target===b?"control":"";
    if(!action)return;
    const start=performance.now(), trusted=e.isTrusted;
    queueMicrotask(()=>{
      // The native event path may yield microtasks between listeners; use the next animation callback to confirm content.
      const early=performance.now()-start;
      requestAnimationFrame(()=>{
        const first=performance.now()-start;
        const ready=action==="control"||!!document.querySelector('[data-feedback-ready="foot"]');
        const height=action==="control"?b.offsetHeight:document.querySelector('[data-feedback-ready="foot"]')?.offsetHeight;
        requestAnimationFrame(()=>window.frameResults.push({action,trusted,early,first,ms:performance.now()-start,ready,height,focus:document.hasFocus()}));
      });
    });
  },true);
  // Native alteration of the actual teaching DOM as seen by the browser, independent of the animation callbacks.
  document.addEventListener("click",e=>{
    if(!e.target.closest('[data-action="reveal"]') && e.target!==b)return;
    if(e.target===b || document.querySelector('[data-feedback-ready="foot"]')){
      window.syncMs=performance.now()-e.timeStamp;
    }
  },false);
},cfg.focusFeedback);
try {
  for(let i=0;i<24;i++){
    const action=i%2?"feedback":"control";
    const xy=await p.evaluate(async action=>{
      document.querySelector('[data-action="conceal"]')?.click();
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      const button=document.querySelector(action==="control"?"#frame-control":'[data-action="reveal"]');
      button.scrollIntoView({block:"center",behavior:"instant"});
      window.frameResults.length=0;window.syncMs=null;
      const rect=button.getBoundingClientRect();return {x:rect.x+rect.width/2,y:rect.y+rect.height/2};
    },action);
    await p.cdp("Input.dispatchMouseEvent",{type:"mouseMoved",...xy});
    await p.cdp("Input.dispatchMouseEvent",{type:"mousePressed",button:"left",buttons:1,clickCount:1,...xy});
    await p.cdp("Input.dispatchMouseEvent",{type:"mouseReleased",button:"left",buttons:0,clickCount:1,...xy});
    await p.waitForFunction(()=>window.frameResults.length>0,undefined,{timeout:6000});
    result.rows.push(await p.evaluate(()=>({...window.frameResults.at(-1),eventToDomMs:window.syncMs})));
    await fs.writeFile(cfg.output,JSON.stringify(result,null,2));
  }
}catch(e){result.error=String(e);throw e;}finally{await fs.writeFile(cfg.output,JSON.stringify(result,null,2));}
console.log({trustedSamples:result.rows.length});
