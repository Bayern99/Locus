"""k-diff: where a rewrite may have changed meaning. Zero-model; it lists risks for a reviewer, never errors.

Built for two hand-offs: fact base -> narrative, and draft -> unslop rewrite. Numbers, addresses and quotes
can all survive a rewrite while its causes, sources and limits change, so the list points at sentences a
reviewer must read against the old text. It cannot tell whether a change is wrong.
"""
from collections import Counter
import re

from . import kernel

LOCAL_TOKEN = re.compile(r"[；;，,、\s]+")
EXT_CITE = re.compile(r"（([^（）]*?(?:[A-Z][A-Za-z'’\-]+[^（）]*?\b\d{4}\b|《[^》]+》[^（）]*?)[^（）]*)）")
LABEL = re.compile(r"【[^】]{1,8}】")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*(?:/\d+)?")
CAUSAL = ("因为", "因此", "所以", "由于", "导致", "于是", "可见", "因而", "以致", "如果不", "否则", "才是", "正因")
# Words that say where a number or claim came from (high) and words that say how sure it is (check).
SOURCE_WORDS = ("反推", "推算", "估算", "换算", "摘录", "摘要", "转引", "照这个办法", "自算", "重算", "复算")
STATUS_WORDS = ("复原", "拟补", "推测", "假说", "猜想", "尚未", "待考", "未核", "未见", "缺失", "残损")
LIMITS = ("不能", "不是", "没有", "无法", "并非", "不足以", "不宜", "未必", "不一定", "只能", "仅", "只说明", "可能",
          "或许", "如果", "若", "除非", "条件")
ORDER = ("retired", "cite-pairing", "name-vs-cite", "number-new", "source-word-lost", "causal-added", "status-word-lost",
         "number-moved", "limits-fewer", "unmatched")
HIGH = {"retired", "cite-pairing", "name-vs-cite", "number-new", "source-word-lost", "causal-added"}


def _numbers(text):
    """Numbers, with each side of a fraction or ratio also counted: 27/311 holds 27 and 311."""
    out = []
    for n in NUMBER.findall(text.replace(",", "")):
        out.append(n)
        if "/" in n:
            out += n.split("/")
    return out


def _cites(sentence):
    local, ext = [], []
    for m in kernel.MARK.finditer(sentence):
        local += [t for t in LOCAL_TOKEN.split(m[1]) if kernel.ADDR.fullmatch(t)]
    for m in EXT_CITE.finditer(sentence):
        got = re.search(r"([A-Z][A-Za-z'’\-]+)[^，,；;]*?(\d{4})", m[1]) or re.search(r"(《[^》]+》)()", m[1])
        ext.append(f"{got[1]} {got[2]}".strip() if got else m[1])
    return local, ext


def _bare(sentence):
    s = kernel.MARK.sub("", sentence)
    s = EXT_CITE.sub("", s)
    return LABEL.sub("", s).strip()


def _paragraphs(markdown):
    """Paragraphs of prose sentences (as the kernel splits them) plus fenced blocks as their own paragraphs."""
    paras = {}
    for line, para, sent in kernel._sentences(markdown):
        local, ext = _cites(sent)
        bare = _bare(sent)
        p = paras.setdefault(("p", para), dict(line=line, sentences=[]))
        p["sentences"].append(dict(line=line, text=bare, raw=sent, local=local, ext=ext,
                                   numbers=_numbers(bare)))
    out = list(paras.values())
    for start, text in kernel._fences(markdown):
        out.append(dict(line=start, fence=True, sentences=[dict(line=start, text=text, raw=text, local=[], ext=[],
                                                                numbers=_numbers(text))]))
    out.sort(key=lambda p: p["line"])
    for p in out:
        p["text"] = "".join(s["text"] for s in p["sentences"])
        p["cites"] = {c for s in p["sentences"] for c in s["local"] + s["ext"]}
        p["bigrams"] = {p["text"][i:i + 2] for i in range(len(p["text"]) - 1)}
    return out


def _score(a, b):
    if not a["bigrams"] or not b["bigrams"]:
        return 0.0
    sim = len(a["bigrams"] & b["bigrams"]) / len(a["bigrams"] | b["bigrams"])
    if a["cites"] and b["cites"]:
        sim += 0.5 * len(a["cites"] & b["cites"]) / len(a["cites"] | b["cites"])
    return sim


def _scope(paragraph, i):
    """Cites that cover sentence i in the old text: its own, or the next cited sentence in the paragraph."""
    sents = paragraph["sentences"]
    own = set(sents[i]["local"] + sents[i]["ext"])
    for s in sents[i + 1:]:
        if s["local"] or s["ext"]:
            return own | set(s["local"] + s["ext"])
    return own


MAP_HEAD = re.compile(r"^##\s*段落对应\s*$", re.M)
MAP_ROW = re.compile(r"^\s*[-*]\s*(.+?)\s*(?:→|->)\s*[^:：\n]*[:：]\s*([\d、,，\s]+)\s*$", re.M)


def _split_map(markdown):
    """A writer may end the rewrite with `## 段落对应`, one row per paragraph: `- 本段开头几个字 → 底本.md:12、40`.
    Return the text without that section, and the rows as (prefix, [old lines])."""
    m = MAP_HEAD.search(markdown)
    if not m:
        return markdown, []
    tail = markdown[m.end():]
    nxt = re.search(r"^#{1,2}\s", tail, re.M)
    section, rest = (tail[:nxt.start()], tail[nxt.start():]) if nxt else (tail, "")
    rows = [(r[1].strip(), [int(x) for x in re.findall(r"\d+", r[2])]) for r in MAP_ROW.finditer(section)]
    return markdown[:m.start()] + rest, rows


def diff(old_md, new_md, retired=()):
    new_md, mapping = _split_map(new_md)
    old, new = _paragraphs(old_md), _paragraphs(new_md)
    by_line = {}
    for i, o in enumerate(old):
        for s in o["sentences"]:
            by_line.setdefault(s["line"], i)

    def mapped(p):
        head = "".join(s["raw"] for s in p["sentences"])
        for prefix, lines in mapping:
            if prefix and head.startswith(prefix):
                return [by_line[n] for n in lines if n in by_line]
        return None
    old_numbers = Counter(n for p in old for s in p["sentences"] for n in s["numbers"])
    try:
        titles = kernel.work_titles()
    except (OSError, ValueError):
        titles = {}
    authors = {slug: t.split("《", 1)[0] for slug, t in titles.items() if not t.startswith("《")}
    known = {a for a in authors.values() if 2 <= len(a) <= 4}
    risks, pairs, used = [], [], set()

    def add(kind, sent, detail, olds=()):
        risks.append(dict(kind=kind, line=sent["line"], text=sent["text"], detail=detail,
                          oldLines=[o["line"] for o in olds]))

    for p in new:
        scored = sorted(((_score(p, o), i) for i, o in enumerate(old)), reverse=True)
        best = scored[0][0] if scored else 0
        match = mapped(p)
        if match:
            best = max(_score(p, old[i]) for i in match)
        else:
            match = [i for sc, i in scored[:4] if best >= 0.08 and sc >= max(0.08, 0.6 * best)]
        olds = [old[i] for i in match]
        used.update(match)
        pairs.append(dict(line=p["line"], oldLines=[o["line"] for o in olds], score=round(best, 3),
                          mapped=bool(mapped(p))))
        if not olds:
            for s in p["sentences"]:
                if s["text"]:
                    add("unmatched", s, "底本里找不到对应段落：逐句核对这段的来源")
            continue
        o_text = "".join(o["text"] for o in olds)
        o_numbers = {n for o in olds for s in o["sentences"] for n in s["numbers"]}
        for s in p["sentences"]:
            for n in dict.fromkeys(s["numbers"]):
                if n in o_numbers:
                    continue
                add("number-new" if n not in old_numbers else "number-moved", s,
                    f"{n}：底本{'没有这个数' if n not in old_numbers else '的对应段落里没有这个数，它来自底本别处'}", olds)
            cites = set(s["local"] + s["ext"])
            if cites:
                for n in dict.fromkeys(s["numbers"]):
                    homes = [(o, i) for o in olds for i, x in enumerate(o["sentences"]) if n in x["numbers"]]
                    if homes and not any(_scope(o, i) & cites for o, i in homes):
                        add("cite-pairing", s, f"{n} 在底本里不由 {'、'.join(sorted(cites))} 支持：查它是不是自算或转引的数",
                            [o for o, _ in homes])
            for t in retired:
                if t and t in s["text"]:
                    add("retired", s, f"含已撤说法“{t}”", olds)
            named = {a for a in known if a in s["text"]}
            cited_authors = {authors.get(c.split(":", 1)[0]) for c in s["local"]}
            if s["local"] and named and not named & cited_authors:
                add("name-vs-cite", s, f"句中学者 {'、'.join(sorted(named))} 不是所引篇目的作者"
                    f"（{'、'.join(sorted(a for a in cited_authors if a)) or '作者不明'}）：查是否转引或写错", olds)
        for c in CAUSAL:
            if p["text"].count(c) > o_text.count(c):
                for s in p["sentences"]:
                    if c in s["text"]:
                        add("causal-added", s, f"新增因果或条件词“{c}”：查底本是否给出这层因果", olds)
        for kind, words, what in (("source-word-lost", SOURCE_WORDS, "数字或说法的来源"),
                                  ("status-word-lost", STATUS_WORDS, "说法的确定程度")):
            lost = [w for w in words if w in o_text and w not in p["text"]]
            if lost:
                add(kind, p["sentences"][0], f"底本对应段有“{'、'.join(lost)}”，新段没有：查{what}是否变了", olds)
        fewer = [w for w in LIMITS if o_text.count(w) > p["text"].count(w)]
        if fewer and sum(o_text.count(w) for w in fewer) - sum(p["text"].count(w) for w in fewer) >= 3:
            add("limits-fewer", p["sentences"][0], f"限定或否定词变少：{'、'.join(fewer)}", olds)
    dropped = [dict(line=o["line"], text=o["text"][:120], cites=sorted(o["cites"]))
               for i, o in enumerate(old) if i not in used and o["cites"]]
    for r in risks:
        r["level"] = "high" if r["kind"] in HIGH else "check"
    risks.sort(key=lambda r: (ORDER.index(r["kind"]), r["line"]))
    kinds = Counter(r["kind"] for r in risks)
    return dict(tool="k-diff", kernel=kernel.KERNEL_VERSION, summary=dict(newParagraphs=len(new), oldParagraphs=len(old),
                                                                          mappedParagraphs=sum(p["mapped"] for p in pairs),
                                                                          risks=dict(kinds), droppedOld=len(dropped)),
                risks=risks, droppedOld=dropped, pairs=pairs,
                notice="这是风险清单，不是错误清单。每一条都要对照 oldLines 所指的底本段落读一遍；"
                       "没有列出的句子也可能改了意思，语义核对不能只看这张表。")
