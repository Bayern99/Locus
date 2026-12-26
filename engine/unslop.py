"""Mechanical part of the unslop gate: AI writing tells that a pattern can see, in Chinese and English.

Rule ids follow the unslop skill (https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md),
so a report line such as "U7" means that skill's rule 7. Only rules a pattern can check are here; the
rest (one idea per sentence, concrete words, active voice...) need the rewrite pass the skill describes.

Errors block k-save unless a waiver with a reason is given. Warnings are listed for the writer to judge.
No model calls.
"""
import re

GATE_VERSION = "u1"

# (rule id, severity, pattern, message). Patterns run on prose with Locus markers removed.
RULES = [
    ("U7", "error", re.compile(r"\b(?:additionally|crucial|delve[sd]?|delving|enhance[sd]?|foster(?:s|ed|ing)?|landscape|"
                               r"pivotal|showcase[sd]?|testament|underscore[sd]?|vibrant)\b", re.I), "AI 套话词"),
    ("U7", "error", re.compile(r"至关重要|深入探讨|深度剖析|赋能|彰显|见证了|不可或缺|举足轻重|日益凸显|蓬勃发展|"
                               r"璀璨|瑰宝|画卷|交响|熠熠生辉|独具匠心"), "AI 套话词"),
    ("U8", "error", re.compile(r"\b(?:serves as|stands as|boasts)\b", re.I), "用“是/有”代替"),
    ("U8", "error", re.compile(r"扮演着?[^。，；]{0,12}(?:角色|作用)"), "用“是/有”代替"),
    ("U9", "warning", re.compile(r"\bnot (?:just|only)\b[^.]{0,80}\bbut\b", re.I), "“不只是 X，而是 Y”句式"),
    ("U9", "warning", re.compile(r"不仅仅?是?[^。；]{0,40}(?:更是|而且是|还是)|不只是[^。；]{0,40}(?:更是|而是)"),
     "“不仅…更是”句式，直接说要点"),
    ("U9", "warning", re.compile(r"不是[^。；！？]{1,40}[，,]\s*而是"), "“不是 X，而是 Y”句式，直接说要点"),
    # A dash used as a dash: Chinese ——, or a spaced — – - --. A bare dash joining two terms (宫—角, 18–26,
    # pp. 3–5) is a range or relation, not a dash, and is allowed.
    ("U13", "error", re.compile(r"——|\s[—–]\s?|[—–]\s|\s-{1,2}\s|[—–](?=[，。；：,.;:])|(?<=[，。；：,.;:])[—–]"),
     "破折号当插入语，改用句号或逗号"),
    ("U16", "warning", re.compile(r"^\s*[-*]?\s*\*\*[^*\n]{1,20}[：:]\*\*", re.M), "粗体标签加冒号，检查是否在复述本行"),
    ("U18", "error", re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2705\u274C]"), "装饰性表情符号"),
    ("U20", "error", re.compile(r"希望(?:这|以上|本文)?对你有(?:所)?帮助|如有(?:任何)?(?:问题|需要)[，,]?(?:请)?随时|欢迎随时|"
                                r"I hope this helps|Let me know if|Feel free to", re.I), "聊天机器人套话"),
    ("U22", "error", re.compile(r"^(?:好问题|很好的问题|你说得(?:非常|很)?对|Great question|Excellent point)", re.I | re.M),
     "夸奖或附和开头"),
    ("U23", "error", re.compile(r"值得注意的是|需要指出的是|需要注意的是|不难发现|毋庸置疑|不言而喻|"
                                r"\bin order to\b|it is (?:important|worth) (?:to note|noting) that", re.I), "填充语，删掉"),
    ("U25", "warning", re.compile(r"(?:^|。)\s*(?:总之|综上所述|总而言之|一言以蔽之|In conclusion|Overall)[，,]", re.I | re.M),
     "泛泛的结尾，换成具体的计划或事实"),
    ("U26", "error", re.compile(r"\b(?:substrate|nexus|scaffolding|north star|flywheel)\b|抓手|飞轮|北极星指标|底层逻辑|"
                                r"顶层设计|组合拳", re.I), "抽象比喻名词，换成具体的词"),
    ("U31", "error", re.compile(r"\b(?:utiliz(?:e|es|ed|ing)|leverag(?:e|es|ed|ing))\b", re.I), "用 use"),
]
VAGUE = re.compile(r"学界(?:普遍)?认为|专家(?:们)?认为|(?:普遍|一般)认为|众所周知|有(?:学者|人)认为|研究表明|公认|"
                   r"\bexperts? (?:believe|say)\b|\bstudies show\b", re.I)
HEDGE = re.compile(r"可能|或许|也许|似乎|大概|恐怕|未必|在一定程度上|某种程度上|\b(?:may|might|perhaps|possibly|arguably)\b", re.I)
MARK = re.compile(r"〔[^〔〕\n]{1,400}〕")
QUOTED = re.compile(r"`[^`\n]+`|“[^“”\n]*”|「[^「」\n]*」|『[^『』\n]*』|(?<![A-Za-z0-9])\"[^\"\n]*\"")


def _prose(markdown):
    fenced = False
    for n, line in enumerate(markdown.splitlines(), 1):
        if re.match(r"^\s*(`{3,}|~{3,})", line):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith("<!--") or line.lstrip().startswith(">"):
            continue
        yield n, line


def check(markdown):
    """Return the gate report. `ok` is True when there are no errors."""
    errors, warnings = [], []
    for n, line in _prose(markdown):
        cited = bool(re.search(r"〔[^〔〕]*:[^〔〕]*〕", line))
        # Check only the writer's own words: drop markers, list bullets, inline code and quoted text
        # (a quotation is the source's wording, and a mention of a banned word is not a use of it).
        text = MARK.sub("", line)
        text = re.sub(r"^\s*(?:[-*+]|\d+[.)])\s+", "", text)
        text = QUOTED.sub("“”", text)
        for rule, level, pattern, message in RULES:
            for m in pattern.finditer(text):
                (errors if level == "error" else warnings).append(
                    dict(rule=rule, line=n, match=m[0], message=message))
        for m in VAGUE.finditer(text):
            # Rule 5: name the source. A sentence that carries a citation has named it.
            (warnings if cited else errors).append(
                dict(rule="U5", line=n, match=m[0], message="模糊归属，写明是谁" + ("（本行有出处，核对是否对应）" if cited else "")))
        for sent in re.split(r"(?<=[。！？!?])|(?<=\.)\s", text):
            hedges = HEDGE.findall(sent)
            if len(hedges) >= 2:
                errors.append(dict(rule="U24", line=n, match="、".join(hedges), message="一句里限定语超过一个"))
    return dict(gate=GATE_VERSION, ok=not errors, errors=errors, warnings=warnings,
                notice="机械门槛只查得出一部分。呈现前仍要按 unslop 规则通读改写一遍（一句一意、具体的词、主动语态等）。",
                source="https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md")
