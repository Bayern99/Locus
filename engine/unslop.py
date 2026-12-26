"""Mechanical part of the unslop gate: AI writing tells that a pattern can see, in Chinese and English.

Rule ids follow the unslop skill (https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md),
so a report line such as "U7" means that skill's rule 7. Only rules a pattern can check are here; the
rest (one idea per sentence, concrete words, active voice...) need the rewrite pass the skill describes.

What is skipped: book titles in 《》, Locus citation markers, inline code, fenced code, and a quotation
longer than four characters in a sentence that cites a source (that is the source's wording). Everything
else is the writer's own words and is checked, including 『』, short quotes, block quotes and plain 〔〕.

Errors block k-save unless a waiver with a reason is given. Warnings are listed for the writer to judge.
No model calls.
"""
import re

GATE_VERSION = "u4"

ADDR = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}:[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
VOICES = ("原文", "笔记", "作者", "编者", "读者", "假说", "背景")
BRACKET = re.compile(r"〔([^〔〕\n]{1,400})〕")
TITLE = re.compile(r"《[^《》\n]{1,80}》")
CODE = re.compile(r"`[^`\n]+`")
QUOTE = re.compile(r"“([^“”\n]*)”|「([^「」\n]*)」|(?<![A-Za-z0-9])\"([^\"\n]*)\"")

# (rule id, severity, pattern, message). English word lists match lower case only, so names such as
# Foster, Testament or May are not caught; a capitalised tell at the start of a sentence is missed.
RULES = [
    ("U7", "error", re.compile(r"\b(?:additionally|crucial|delve[sd]?|delving|enhance[sd]?|foster(?:s|ed|ing)?|"
                               r"pivotal|showcase[sd]?|testament|underscore[sd]?|vibrant)\b"), "AI 套话词"),
    ("U7", "error", re.compile(r"至关重要|深入探讨|深度剖析|赋能|彰显|不可或缺|举足轻重|日益凸显|蓬勃发展|璀璨|瑰宝|"
                               r"熠熠生辉|独具匠心|深刻揭示|生动诠释|叹为观止|淋漓尽致|注入了?新的活力|指明了?方向|"
                               r"想象空间|闪烁着[^。，；]{0,8}光芒|构筑了?[^。，；]{0,10}桥梁|向纵深发展"), "AI 套话词"),
    ("U8", "error", re.compile(r"\b(?:serves as|stands as|boasts)\b"), "用“是/有”代替"),
    ("U8", "error", re.compile(r"扮演着?[^。，；]{0,12}(?:角色|作用)|作为重要载体"), "用“是/有”代替"),
    ("U9", "warning", re.compile(r"\bnot (?:just|only)\b[^.]{0,80}\bbut\b"), "“不只是 X，而是 Y”句式"),
    ("U9", "warning", re.compile(r"不仅仅?是?[^。；]{0,40}(?:更是|而且是|还是)|不只是[^。；]{0,40}(?:更是|而是)"),
     "“不仅…更是”句式，直接说要点"),
    ("U9", "warning", re.compile(r"(?:不是|并非)[^。；！？]{1,40}[，,]\s*而是|与其说[^。；！？]{1,40}不如说"),
     "“不是 X，而是 Y”句式，直接说要点"),
    ("U16", "warning", re.compile(r"^\s*(?:[-*+]\s+)?\*\*[^*\n]{1,20}(?:[：:]\*\*|\*\*[：:])", re.M),
     "粗体标签加冒号，检查是否在复述本行"),
    # Emoji and pictographs; musical signs ♩–♯ (U+2669–266F) are notation, not decoration.
    ("U18", "error", re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u2668\u2670-\u27BF\u2B50\u2705\u274C]"), "装饰性表情符号"),
    ("U20", "error", re.compile(r"希望(?:这|以上|本文)?对你有(?:所)?帮助|如有(?:任何)?(?:问题|需要)[，,]?(?:请)?随时|欢迎随时|"
                                r"I hope this helps|Let me know if|Feel free to"), "聊天机器人套话"),
    ("U22", "error", re.compile(r"^(?:好问题|很好的问题|你说得(?:非常|很)?对|Great question|Excellent point)", re.M),
     "夸奖或附和开头"),
    ("U23", "error", re.compile(r"值得注意的是|值得一提的是|需要指出的是|需要注意的是|不难发现|不难看出|显而易见|毋庸置疑|"
                                r"不言而喻|不可否认的是|毫无疑问|\bin order to\b|it is (?:important|worth) (?:to note|noting) that"),
     "填充语，删掉"),
    ("U25", "warning", re.compile(r"(?:^|。)\s*(?:总之|综上所述|总而言之|总的来说|一言以蔽之|In conclusion|Overall)[，,]", re.M),
     "泛泛的结尾，换成具体的计划或事实"),
    ("U26", "error", re.compile(r"\b(?:north star|flywheel)\b|抓手|飞轮|北极星指标|底层逻辑|顶层设计|组合拳"), "抽象比喻名词，换成具体的词"),
    ("U31", "error", re.compile(r"\b(?:utiliz(?:e|es|ed|ing)|leverag(?:e|es|ed|ing))\b"), "用 use"),
]
VAGUE = re.compile(r"学界(?:普遍)?认为|专家(?:们)?认为|(?:普遍|一般|历来)认为|众所周知|有(?:学者|人)认为|不少学者指出|"
                   r"(?:^|(?<=[，。；：,;\s])|(?<=现有的)|(?<=已有的)|(?<=许多)|(?<=很多)|(?<=大量)|(?<=越来越多的)|(?<=相关)|"
                   r"(?<=一些)|(?<=近年来的)|(?<=最新))研究表明|大量证据表明|公认|\bexperts? (?:believe|say)\b|\bstudies show\b")
VAGUE_OK = re.compile(r"(?:并非|不是|未见|与)\s*$")  # 并非公认, 与一般认为相反: a negation names no authority
HEDGE = re.compile(r"(?<!不)可能(?!性)|或许|也许|似乎|大概|恐怕|未必|在一定程度上|某种程度上|\b(?:may|might|perhaps|possibly|arguably)\b")
HEDGE_NOUN = re.compile(r"(?:[两几多]|另一|一)[种个]可能")
# A citation a reader can follow in the reading copy: 〔谭惟 第3页〕 or （李尚信 2021，第 5 页）.
HUMAN_CITE = re.compile(r"〔[^〔〕\n]{0,30}第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页[^〔〕\n]{0,10}〕|"
                        r"[（(][^（）()\n]{0,30}第\s*\d+(?:\s*[–—-]\s*\d+)?\s*页[^（）()\n]{0,10}[）)]")


def _word(text, i, step):
    out = ""
    while 0 <= i < len(text) and text[i].isalnum():
        out = out + text[i] if step > 0 else text[i] + out
        i += step
    return out


def _dashes(text):
    """U13: a dash used as a dash. ——, ── and a dash next to punctuation always count. Allowed: a range
    between numbers (3 – 5, 555 — 前 552), an unspaced relation between two characters (宫—角), and a
    minus sign between short symbols or numbers (8 - 8, f2 - f1)."""
    for m in re.finditer(r"——|──", text):
        yield m[0]
    for m in re.finditer(r"(?<![—─])[—–](?![—─])|(?<=\s)-{1,2}(?=\s)", text):
        i, j = m.start() - 1, m.end()
        spaced = (i >= 0 and text[i].isspace()) or (j < len(text) and text[j].isspace())
        while i >= 0 and text[i].isspace():
            i -= 1
        while j < len(text) and text[j].isspace():
            j += 1
        left, right = (text[i] if i >= 0 else ""), (text[j] if j < len(text) else "")
        if not left or not right or not (left.isalnum() and right.isalnum()):
            yield m[0]
            continue
        near_right = re.sub(r"\s", "", text[j:j + 4])
        near_left = re.sub(r"\s", "", text[max(0, i - 3):i + 1])
        lw, rw = _word(text, i, -1), _word(text, j, 1)
        if m[0] == "--":
            yield m[0]  # -- is never a minus sign
        elif m[0] == "-":
            symbolic = lambda w: any(c.isdigit() for c in w) or (len(w) <= 2 and w.isascii())
            if not (symbolic(lw) and symbolic(rw)):
                yield m[0]
        elif not spaced:
            continue  # 宫—角, 1990年—2000年, 1990—至今, A–1: a range or relation
        elif not ((left.isdigit() and any(c.isdigit() for c in near_right))
                  or (right.isdigit() and any(c.isdigit() for c in near_left))):
            yield m[0]  # a spaced dash is a range only with numbers on both sides (3 – 5, 555 — 前 552)


def _is_marker(inner):
    toks = [t for t in re.split(r"[；;，,、\s]+", inner) if t]
    return any(t in VOICES or re.search(r"[:：A-Za-z§]", t) for t in toks)


def _paragraphs(markdown):
    """Yield (first line number, text) per paragraph, joining wrapped lines; skip fenced code."""
    fenced, start, buf = False, None, []
    for n, line in enumerate(markdown.splitlines(), 1):
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith("<!--"):
            continue
        s = line.strip()
        alone = s.startswith("#") or s.startswith("|")  # a heading or a table row stands alone
        new_block = not s or alone or re.match(r"^(?:[-*+]|\d+[.)])\s+|^>", s) or (buf and buf[-1].lstrip()[:1] in "#|")
        if new_block and buf:
            yield start, "\n".join(buf)
            buf, start = [], None
        if s and s.startswith("|"):
            cells = [c for c in s.strip("|").split("|") if not re.fullmatch(r"[\s:\-—–]*", c)]
            if cells:
                yield n, "。".join(c.strip() for c in cells)
            continue
        if s:
            if start is None:
                start = n
            buf.append(line)
    if buf:
        yield start, "\n".join(buf)


def _sentences(paragraph):
    """Split the way k-verify does, so a full quotation with its stop inside the quote stays one sentence."""
    from . import kernel  # lazy: kernel imports this module
    codes = CODE.findall(paragraph)
    cites = HUMAN_CITE.findall(paragraph)
    # Reading-copy citations become markers k-verify's splitter already attaches to the sentence before.
    flat = HUMAN_CITE.sub("〔cite:\x01〕", CODE.sub("\x00", paragraph.replace("\n", " ")))
    out = []
    for sent in kernel._split(flat):
        while "\x00" in sent and codes:
            sent = sent.replace("\x00", codes.pop(0), 1)
        while "〔cite:\x01〕" in sent and cites:
            sent = sent.replace("〔cite:\x01〕", cites.pop(0), 1)
        out.append(sent)
    return [x for x in out if x.strip()]


def _own_words(sentence):
    """The writer's own words in one sentence: titles, code, citation markers and cited long quotes removed."""
    cited = any(ADDR.search(m) for m in BRACKET.findall(sentence) if _is_marker(m)) or bool(HUMAN_CITE.search(sentence))
    text = CODE.sub("", HUMAN_CITE.sub("", sentence))
    text = BRACKET.sub(lambda m: "" if _is_marker(m[1]) else m[1], text)
    if cited:
        text = QUOTE.sub(lambda m: "“”" if len(next(filter(None, m.groups()), "")) > 4 else m[0], text)
    text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+|^\s*>\s?", "", text, flags=re.M)
    return text, cited


def check(markdown):
    """Return the gate report. `ok` is True when there are no errors."""
    errors, warnings = [], []
    for line, para in _paragraphs(markdown):
        if re.fullmatch(r"[\s|:\-*_]*", para):
            continue  # markdown rules
        for sent in _sentences(para):
            text, cited = _own_words(sent)
            untitled = TITLE.sub("《》", text)  # a book title keeps its own dashes and words
            for rule, level, pattern, message in RULES:
                for m in pattern.finditer(untitled if rule == "U7" else text):
                    (errors if level == "error" else warnings).append(dict(rule=rule, line=line, match=m[0], message=message))
            for d in _dashes(untitled):
                errors.append(dict(rule="U13", line=line, match=d, message="破折号当插入语，改用句号或逗号"))
            for m in VAGUE.finditer(text):
                if VAGUE_OK.search(text[:m.start()]):
                    continue
                # Rule 5: name the source. Only a citation in the same sentence counts as naming it.
                (warnings if cited else errors).append(
                    dict(rule="U5", line=line, match=m[0], message="模糊归属，写明是谁" + ("（本句有出处，核对是否对应）" if cited else "")))
            # "可能指 A，也可能指 B" lists alternatives under one hedge; the second 可能 is not a new hedge.
            hedges = HEDGE.findall(re.sub(r"(?<=[，,；;])\s*(?:也|或者?|还)可能", "", HEDGE_NOUN.sub("", text)))
            if len(hedges) >= 2:
                errors.append(dict(rule="U24", line=line, match="、".join(hedges), message="一句里限定语超过一个"))
    return dict(gate=GATE_VERSION, ok=not errors, errors=errors, warnings=warnings,
                notice="机械门槛只查得出一部分。呈现前仍要按 unslop 规则通读改写一遍（一句一意、具体的词、主动语态等）。",
                source="https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md")


def waiver_ok(waiver):
    """A waiver must say something: at least four letters or characters once spaces and punctuation go."""
    return bool(waiver) and len(re.sub(r"[\W_\u200b-\u200f\u2060\ufeff]+", "", waiver)) >= 4
