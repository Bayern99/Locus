import {escapeHtml as h} from "../web/catalog.js";

function button(label, action, cls = "") {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = label;
  b.className = cls;
  b.onclick = action;
  return b;
}

function modal(title, cls = "") {
  const dialog = document.createElement("dialog");
  dialog.className = "sheet " + cls;
  dialog.setAttribute("aria-label", title);
  dialog.innerHTML = `<header><h2>${h(title)}</h2></header><div class="sheet-body"></div>`;
  const bar = dialog.firstElementChild;
  const body = dialog.lastElementChild;
  const close = button("×", () => dialog.close(), "cross");
  close.setAttribute("aria-label", "关闭");
  bar.append(close);
  dialog.addEventListener("close", () => dialog.remove(), {once:true});
  dialog.addEventListener("click", e => {
    if (e.target === dialog) dialog.close();
  });
  document.body.append(dialog);
  dialog.showModal();
  return {dialog, bar, body, close};
}

// Display a rectangle of the verified page without creating another copy of the plate.
const pictures = new Map();
function draw(canvas, book, fig, spot) {
  const src = "/work/image?" + new URLSearchParams({book, page:fig.p});
  if (!pictures.has(src)) {
    const img = new Image();
    img.src = src;
    pictures.set(src, img.decode().then(() => img));
  }
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", spot?.name || fig.caption);
  pictures.get(src).then(img => {
    const [x,y,w,d] = fig.box;
    const [u,v,a,b] = spot?.box || [0,0,1,1];
    canvas.width = Math.round(img.width * w*a);
    canvas.height = Math.round(img.height * d*b);
    canvas.getContext("2d").drawImage(img, (x+w*u)*img.width, (y+d*v)*img.height,
      canvas.width,canvas.height, 0,0,canvas.width,canvas.height);
    canvas.dataset.loaded = "true";
  }).catch(() => {
    pictures.delete(src);
    canvas.replaceWith("原图暂不可用 · PDF " + fig.p);
  });
}

function examine(book, fig, openPage, next) {
  const {body,dialog} = modal("细看原图", "loupe");
  body.innerHTML = `<div class="inspect">
    <div class="whole"><div><canvas></canvas><span class="frame" hidden></span></div></div>
    <div><div class="spots"></div><div class="zoom" hidden></div>
    <p class="spot-text" aria-live="polite"></p></div></div>
    <footer>${h(fig.caption)} </footer>`;
  const frame = body.querySelector(".frame");
  const zoom = body.querySelector(".zoom");
  const spots = body.querySelector(".spots");
  const detail = body.querySelector(".spot-text");
  body.querySelector("footer").append(button("原页 · PDF " + fig.p + " ↗", () => openPage(fig.p), "link"));
  if(next) body.querySelector("footer").append(button("这件材料怎样进入论证 →",()=>{
    dialog.close();
    next();
  },"link"));
  draw(body.querySelector(".whole canvas"), book, fig);
  function show(i) {
    const spot = fig.spots?.[i];
    for (const [j,b] of [...spots.children].entries()) b.setAttribute("aria-pressed",j === i);
    zoom.hidden = frame.hidden = !spot;
    detail.textContent = spot ? spot.detail : fig.notice || "选择局部，核对它在全图中的位置。";
    if (!spot) return;
    const [x,y,w,d] = spot.box;
    frame.style.cssText = `left:${x*100}%;top:${y*100}%;width:${w*100}%;height:${d*100}%`;
    const crop = document.createElement("canvas");
    zoom.replaceChildren(crop);
    draw(crop, book, fig, spot);
  }
  (fig.spots || []).forEach((spot,i) => {
    const b = button(spot.name, () => show(b.getAttribute("aria-pressed")==="true" ? -1 : i));
    spots.append(b);
  });
  show(0);
}

function sourceView(book, args) {
  const src = "/works?" + new URLSearchParams({book,...args});
  const {bar,body,close,dialog} = modal("作品阅读", "source");
  const frame = document.createElement("iframe");
  frame.title = "原作与精读";
  frame.src = src;
  const a = document.createElement("a");
  a.textContent = "单独打开 ↗";
  a.href = src;
  a.target = "_blank";
  a.rel = "noopener";
  a.onclick = () => { a.href = frame.contentWindow.location.href; };
  close.textContent = "← 返回";
  close.className = "";
  close.setAttribute("aria-label", "返回");
  bar.prepend(close);
  bar.append(a);
  frame.onload = () => frame.contentWindow.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.defaultPrevented && !frame.contentDocument.body.classList.contains("show")) dialog.close();
  },true);
  body.append(frame);
  return {dialog,body,frame};
}

export { modal, button, draw, examine, sourceView };
