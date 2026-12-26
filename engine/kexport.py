"""k-export: turn a verify draft (〔work:ref〕 and external parentheticals) into a reading copy with endnotes.

One pass, in reading order, so note numbers always run 1, 2, 3 ... A run of identical citations inside one
paragraph becomes one note at its last position; every occurrence is still recorded in the map with its line
and sentence, so a front end can go from any note back to the sentence and the cited page. Zero-model.
"""
import hashlib
import re

from . import kernel
from .kdiff import EXT_CITE, LOCAL_TOKEN

TAIL = re.compile(r"^##\s*外部文献\s*$", re.M)


def _local_note(body, titles):
    groups = {}
    for tok in LOCAL_TOKEN.split(body):
        m = kernel.ADDR.fullmatch(tok)
        if not m:
            continue
        work, ref = m[1], m[2]
        groups.setdefault(work, [])
        p = re.fullmatch(r"p(\d+)", ref)
        label = f"第{p[1]}页" if p and re.fullmatch(r"s[0-9a-f]{10}", work) else ref
        if label not in groups[work]:
            groups[work].append(label)
    parts = []
    for work, labels in groups.items():
        pages = [x[1:-1] for x in labels if re.fullmatch(r"第\d+页", x)]
        refs = [x for x in labels if not re.fullmatch(r"第\d+页", x)]
        shown = ([f"第{'、'.join(pages)}页"] if pages else []) + refs
        parts.append(f"{titles.get(work, work)}，{'，'.join(shown)}")
    return "；".join(parts) + "。"


def _sentence_before(text, pos):
    """The sentence a citation at `pos` closes: back to the previous full stop, markers removed."""
    head = text[:pos].rstrip()
    cut = max(head.rfind(c, 0, len(head) - 1) for c in "。！？")
    sent = head[cut + 1:]
    sent = kernel.MARK.sub("", EXT_CITE.sub("", sent))
    return sent.strip()


def _is_cite(m):
    if m.group(0).startswith("〔"):
        return any(kernel.ADDR.fullmatch(t) for t in LOCAL_TOKEN.split(m.group(1)))
    return True


def export(markdown, titles=None):
    if titles is None:
        try:
            titles = kernel.work_titles()
        except (OSError, ValueError):
            titles = {}
    split = TAIL.search(markdown)
    body, tail = (markdown[:split.start()], markdown[split.start():]) if split else (markdown, "")
    any_cite = re.compile(kernel.MARK.pattern + "|" + EXT_CITE.pattern)
    notes, out_paras, line = [], [], 1
    fenced = False
    for para in re.split(r"(\n\s*\n)", body):
        if re.fullmatch(r"\n\s*\n", para):
            out_paras.append(para)
            line += para.count("\n")
            continue
        fences = len(re.findall(r"^\s*(?:`{3,}|~{3,})", para, re.M))
        if fenced or fences:
            if fences % 2:
                fenced = not fenced
            out_paras.append(para)
            line += para.count("\n")
            continue
        marks = [m for m in any_cite.finditer(para) if _is_cite(m)]
        runs = []
        for m in marks:
            if runs and runs[-1][-1].group(0) == m.group(0):
                runs[-1].append(m)
            else:
                runs.append([m])
        keep = {}
        for run in runs:
            last = run[-1]
            text = (_local_note(last.group(1), titles) if last.group(0).startswith("〔")
                    else EXT_CITE.fullmatch(last.group(0))[1].strip() + "。")
            occ = [dict(line=line + para.count("\n", 0, m.start()), sentence=_sentence_before(para, m.start()),
                        marker=m.group(0)) for m in run]
            keep[last.start()] = (len(notes) + 1, run)
            notes.append(dict(n=len(notes) + 1, text=text, occurrences=occ))
        pieces, pos = [], 0
        for m in marks:
            pieces.append(para[pos:m.start()])
            if m.start() in keep:
                pieces.append(f"[^{keep[m.start()][0]}]")
            pos = m.end()
        pieces.append(para[pos:])
        out_paras.append("".join(pieces))
        line += para.count("\n")
    reading = "".join(out_paras).rstrip() + "\n\n## 注释\n\n" + "\n".join(f"[^{x['n']}]: {x['text']}" for x in notes)
    if tail:
        reading += "\n\n" + tail.strip()
    reading = reading.rstrip() + "\n"
    prose = re.sub(r"^\s*(`{3,}|~{3,}).*?^\s*\1[^\n]*$", "", reading, flags=re.M | re.S)
    left = [m.group(0) for m in kernel.MARK.finditer(prose) if _is_cite(m)]
    return reading, dict(tool="k-export", kernel=kernel.KERNEL_VERSION,
                         draftSha256=hashlib.sha256(markdown.encode("utf-8")).hexdigest(),
                         readingSha256=hashlib.sha256(reading.encode("utf-8")).hexdigest(),
                         notes=notes, occurrences=sum(len(x["occurrences"]) for x in notes), leftover=left,
                         notice="尾注里的篇名作者取自档案或原件文件名。每条尾注的 occurrences 记着它在核证稿里"
                                "原本挂在哪几句，合并重复注不丢位置。")
