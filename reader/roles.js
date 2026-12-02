import {escapeHtml as h} from "../web/catalog.js";
import {button} from "./plates.js";

function drawRoles(body,{work,openPage,focus,plain}) {
  const {places,rows,roles,refs}=work.lab;
  function show(i,exercise=false) {
    const place=places[i];
    focus(place.spot);
    body.innerHTML=`<div class="spots"></div><div class="flow"></div><p class="reading-note" aria-live="polite"></p>`;
    const controls=body.querySelector(".spots");
    const stack=body.querySelector(".flow");
    const note=body.querySelector("p");
    places.forEach((p,j)=>{
      const el=button("追踪"+p.name,()=>show(j,exercise));
      el.setAttribute("aria-pressed",i===j);
      controls.append(el);
    });
    controls.append(button(exercise ? "返回对照" : "遮住重建",()=>show(i,!exercise)));
    const inputs=[];
    rows.forEach(row=>{
      const ref=refs.find(r=>r.p===row.p);
      const band=document.createElement("div");
      band.className="band";
      band.append(button(row.name,()=>openPage(ref.p,ref.q),"link"));
      const [left,right]=row.links[i];
      const role=roles[row.roles[i]];
      const data=document.createElement("div");
      if (exercise) {
        const s=document.createElement("select");
        s.setAttribute("aria-label",row.name+"里的"+place.name);
        ["选择角色",...roles].forEach(r=>s.add(new Option(r,r)));
        const outcome=document.createElement("b");
        data.append(s,outcome);
        s.onchange=()=>{outcome.textContent="";note.textContent="";};
        inputs.push({s,outcome,role});
      } else if (plain) {
        data.textContent=[left,place.name+" · "+role,right].filter(Boolean).join("，");
      } else {
        data.className="links lane-"+i;
        data.innerHTML=`<span>${h(left)}</span>
          <b class="${left||right?"":"absent"}">${h(place.name)}<br>${h(role)}</b><span>${h(right)}</span>`;
      }
      band.append(data);
      stack.append(band);
    });
    if(exercise) {
      stack.append(button("核对三篇",()=>{
        if(inputs.some(({s})=>!s.selectedIndex)) {note.textContent="先选完三处，也可以选“此处未明”。";return;}
        let correct=0;
        for(const {s,outcome,role} of inputs) {
          const match=s.value===role;
          if(match) correct++;
          outcome.textContent=match ? "✓" : "应为"+role;
        }
        note.textContent=correct+" / "+rows.length+" 处吻合。"+place.note;
      },"link"));
    } else note.textContent=place.note;
  }
  show(0);
}

export { drawRoles };
