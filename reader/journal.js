// Each submitted thought is immutable and versioned. Drafts are separate from submissions.
export function journal(id, version, warning) {
  const root = "inquiry/" + id + "/";
  const mem = new Map();
  let warned = false;
  function failed() {
    if (!warned) warning("本机存储不可用，关闭页面前请导出记录。");
    warned = true;
  }
  try {
    for (let i=0; i<localStorage.length; i++) {
      const key = localStorage.key(i);
      if (key?.startsWith(root)) mem.set(key.slice(root.length), JSON.parse(localStorage.getItem(key)));
    }
  } catch { failed(); }
  function set(key, val) {
    mem.set(key,val);
    try { localStorage.setItem(root+key, JSON.stringify(val)); }
    catch { failed(); }
  }
  function entries(type, all=false) {
    return [...mem].filter(([k,v]) => k.startsWith("entry/") && (all || v.version===version) &&
        (!type || type===v.type)).map(([,v])=>v).sort((a,b)=>a.time-b.time);
  }
  let ms=0, since=null;
  function tick() {
    const now=performance.now();
    if (since!=null) ms+=now-since;
    since = document.hidden ? null : now;
    return Math.round(ms);
  }
  tick();
  document.addEventListener("visibilitychange",tick);
  const session=crypto.randomUUID();
  function append(type, data={}) {
    const key=crypto.randomUUID(), row={...data,type,key,id,version,session,time:Date.now(),visibleMs:tick()};
    set("entry/"+key,row);
    return row;
  }
  function download() {
    const url=URL.createObjectURL(new Blob([JSON.stringify(Object.fromEntries(mem), null, 2)],{type:"application/json"}));
    const a=document.createElement("a");
    a.href=url; a.download=id+"-研判.json"; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  }
  window.addEventListener("storage", e=>{
    if(e.key?.startsWith(root+"entry/") && e.newValue) mem.set(e.key.slice(root.length), JSON.parse(e.newValue));
  });
  return {entries,append,download, draft:key=>mem.get(version+"/"+key),
    save:(key,value)=>set(version+"/"+key,value)};
}

