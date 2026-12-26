import base64
import hashlib
import html
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

FORMAT = ("markdown_strict-raw_html+footnotes+pipe_tables+fenced_code_blocks"
          "+backtick_code_blocks+implicit_figures+auto_identifiers+intraword_underscores")
IMAGES = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".webp": "webp", ".gif": "gif"}


def _sentence(row):
    text = re.sub(r"\[([^\]\n]+)\]\(#[^)]+\)", r"\1", row["sentence"])
    return f"<li>{html.escape(text)}</li>"


def render(reading, root, notes=()):
    root = Path(root).resolve()

    def embed(match):
        src = html.unescape(match[1])
        url = urlsplit(src)
        path = Path(unquote(url.path))
        file = (root / path).resolve()
        kind = IMAGES.get(file.suffix.lower())
        if (url.scheme or url.netloc or path.is_absolute() or not file.is_relative_to(root)
                or not kind or not file.is_file()):
            raise ValueError(f"请用核证稿目录内的 PNG、JPEG、WebP 或 GIF 图片：{src}")
        data = base64.b64encode(file.read_bytes()).decode()
        return f'<img src="data:image/{kind};base64,{data}"'

    try:
        proc = subprocess.run(["pandoc", "--sandbox", "-f", FORMAT, "-t", "html5", "--wrap=none",
                               "--id-prefix=doc-"], input=reading, capture_output=True, encoding="utf-8")
    except FileNotFoundError:
        raise ValueError("导出 HTML 需要本机 Pandoc，去掉 --html 可只导出 Markdown") from None
    if proc.returncode:
        raise ValueError(proc.stderr.strip())
    body = re.sub(r'<img src="([^"]*)"', embed, proc.stdout)
    body = re.sub(r' href="(?!#|https?://|mailto:)[^"]*"', "", body, flags=re.I)
    groups = []
    if len(notes) == body.count('role="doc-noteref"'):
        for note in notes:
            rows = note["occurrences"]
            if len(rows) > 1:
                items = "".join(map(_sentence, rows))
                groups.append(f'<template id="group-{note["n"]}"><details>'
                              f'<summary>正文中引用此处的 {len(rows)} 句</summary><ol>{items}</ol></details></template>')
    title = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
    title = re.sub("<[^>]*>", "", title[1]) if title else "Locus"
    lead, boundary, full = body.partition('<h2 id="doc-详读">详读</h2>')
    if boundary and lead.strip() and full.strip():
        for anchor in re.findall(r'<a href="#([^"]+)"', lead):
            if f'id="{unquote(anchor)}"' not in full:
                raise ValueError(f"找不到详读位置 {anchor}，请核对标题锚点")
        body = f'<main><section>{lead}</section></main><article>{full}</article>'
    else:
        body = f'<article>{body}</article>'
    digest = base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode()
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
<title>{title}</title><style>{STYLE}</style>
<body>
<header><b>Locus</b><button id="read">读完整论证 ↗</button>
<button id="back">← 回到原处</button><select aria-label="目录"><option>篇首</option></select></header>
{body}
{"".join(groups)}
<dialog aria-label="阅读附注"><form method="dialog"><span></span><button>关闭 ×</button></form><div></div></dialog>
<script>{SCRIPT}</script></body></html>
"""


STYLE = """
:root{--ink:#242825;--accent:#8e4028;--paper:#faf9f5;--rule:#dcd9cf}
*{box-sizing:border-box}
body{margin:auto;width:min(92%,1100px);color:var(--ink);background:var(--paper);
 font:clamp(17px,1.38vw,19px)/1.88 Georgia,"Songti SC","Noto Serif CJK SC",serif;overflow-wrap:anywhere}
main,article{max-width:36em;margin:1.8em auto 4em}
h1,h2,h3{line-height:1.4;text-wrap:balance;break-after:avoid;margin:1.6em 0 .6em;scroll-margin-top:4em}
h1{font-size:clamp(1.52em,6.6vw,2em);letter-spacing:.04em}h2{font-size:1.38em}h3{font-size:1.1em}
article>:first-child,h1{margin-top:0}p{margin:0 0 1em;orphans:2;widows:2}
a,button,b{color:var(--accent)}a{text-underline-offset:.24em;text-decoration-thickness:1px}
sup{line-height:0}a.footnote-ref{padding:0 .15em;text-decoration:none;font-size:.91em}
blockquote{margin:1em 0;padding-left:1em;border-left:2px solid var(--rule)}
figure{margin:1.35em 0;break-inside:avoid}img{display:block;max-width:100%;max-height:30em;margin:auto;cursor:zoom-in}
figcaption,header,button,select,form{font:14px/1.6 system-ui,sans-serif}
figcaption{margin:.65em auto;color:#62635e;text-align:center}
table{border-collapse:collapse;font-size:.88em;max-width:100%}th,td{padding:.25em .55em;border-bottom:1px solid var(--rule)}
pre{white-space:pre-wrap;font-size:.85em}
header,#read,#back,aside{display:none}
header{position:sticky;top:0;z-index:1;align-items:center;justify-content:space-between;gap:1em;
 padding:.35em 0;border-bottom:1px solid var(--rule);background:var(--paper)}
b{font:italic bold 23px Georgia,serif}
button,select{background:none;border:0;cursor:pointer;min-height:44px;padding:0}
select{color:inherit;max-width:58%;text-overflow:ellipsis}
dialog{border:none;width:min(32em,91%);background:var(--paper);color:inherit;padding:0 1.4em 1em;font-size:.94em}
dialog::backdrop{background:#16181266}form{display:flex;align-items:center;justify-content:space-between;color:var(--accent)}
dialog div{max-height:calc(87dvh - 44px);overflow:auto}summary{cursor:pointer;font-size:.9em;color:var(--accent)}
dialog:has(img){width:96%;padding:0 1em 1em}dialog img{max-width:none;max-height:none;cursor:zoom-out}
@media screen{
 .ready header{display:flex}
 .ready .footnotes,.ready #doc-注释,.ready .footnote-back,.short article,.short select,.full main,.full b{display:none}
 .short #read,.full #back{display:block}
}
@media screen and (min-width:960px){
 .short main:has(aside){display:grid;grid-template-columns:1.62fr 1fr;gap:6%;max-width:none}
 .short main section figure{display:none}
 .short aside{display:block;padding-top:3.8em}
 .short aside figure{margin:0 auto 2.1em}
 .short aside figcaption{text-align:left}
}
"""

SCRIPT = """
const $ = s => document.querySelector(s), book = $('article'), lead = $('main'), menu = $('select'), popup = $('dialog');
const headings = [...book.querySelectorAll('h2,h3')].filter(h => h.id !== 'doc-注释');
for (const h of headings) menu.add(new Option(h.textContent));
if (!headings.length) menu.hidden = true;
const mode = state => document.body.className = 'ready ' + state;
mode(lead ? 'short' : '');
if (lead) {
  const figures = [...lead.querySelectorAll('figure')];
  if (figures.length) {
    const aside = document.createElement('aside');
    aside.append(...figures.map(f => f.cloneNode(true)));
    lead.append(aside);
  }
}
let origin, offset;
function follow(target, from) {
  if (document.body.classList.contains('short')) {
    origin = from;
    offset = scrollY;
    mode('full');
  }
  if (target) target.scrollIntoView();
  else window.scrollTo(0,0);
}
$('#read').onclick = e => follow(null,e.currentTarget);
$('#back').onclick = () => {
  mode('short');
  origin.focus({preventScroll:true});
  window.scrollTo(0,offset);
};
menu.onchange = () => { follow(headings[menu.selectedIndex - 1], menu); menu.blur(); };
window.onscroll = () => {
  if (!book.offsetWidth) return;
  menu.selectedIndex = headings.filter(h => h.getBoundingClientRect().top < 130).length;
};
document.addEventListener('click', e => {
  const link = e.target.closest('a[href^="#"]'), image = e.target.closest('img');
  if (popup.open || (!link && !image)) return;
  const target = image || document.getElementById(decodeURIComponent(link.hash.slice(1)));
  if (!target) return;
  e.preventDefault();
  if (!image && !link.matches('.footnote-ref')) return follow(target,link);
  const box = $('dialog div');
  $('dialog span').textContent = image ? '原图尺寸 · 滚动查看' : '注 ' + link.textContent;
  box.replaceChildren(...(image ? [image.cloneNode()] : [...target.childNodes].map(n => n.cloneNode(true))));
  const group = !image && document.getElementById('group-' + link.textContent);
  if (group) box.append(group.content.cloneNode(true));
  popup.showModal();
  box.scrollTo(image ? (box.scrollWidth-box.clientWidth)/2 : 0, image ? (box.scrollHeight-box.clientHeight)/2 : 0);
});
popup.onclick = e => { if (e.target === popup || e.target.matches('img')) popup.close(); };
"""
