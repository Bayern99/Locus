"""Develop an edition by studying what its argument and pictures leave unresolved.

The durable unit is a reviewed edition. The desk is an ephemeral view restricted
to this book, its public readings and any private reading explicitly selected.
"""

from copy import deepcopy
import subprocess

from . import argdown, composition as c, illustration, lenses, notebook
from .composition import encode, enum, require, scene_refs
from .generation import _object as obj, _array as arr, _STRING as S, _STRINGS as many

I = {"type": "integer"}
RANGE = obj(purpose=S, sections=many, pages=arr(I), figures=many, refs=many)
SEEK = obj(question=S, observation=S, entries=many, readings=arr(RANGE))
MEMO = obj(text=S, objection=S, refs=many)
STEP_CHOICE = obj(fromReading=S, part=I, reason=S, write=arr(c.STEP))
REVISION = obj(
    title=S, question=S, throughline=S, returnTo=S, reason=S, mode=enum("keep", "rebuild"), steps=arr(STEP_CHOICE)
)
PLACE = obj(part=I, claim=S)
PREVIOUS = obj(edition=S, part=I, claim=S)
FINDING = obj(
    kind=enum("表达", "取材", "解释"),
    relation=enum("深化", "互补", "质疑", "分歧", "维持", "纠错", "未决"),
    alignment=enum("同一判断", "条件不同", "作用变化", "不同判断", "整篇比较", "尚难对应"),
    title=S,
    text=S,
    refs=many,
    current=arr(PLACE),
    previous=arr(PREVIOUS),
)
ISSUE = obj(
    entry=S,
    question=S,
    status=enum("已解", "部分推进", "书内未决", "待研究"),
    resolution=S,
    remaining=S,
    refs=many,
)
REPORT = obj(summary=S, findings=arr(FINDING), issues=arr(ISSUE), lens=lenses.LENS)
AUDIT = obj(verdict=enum("pass", "revise", "rebuild"), note=S)

SEEK_GUIDE = """对整部作品再作一次判断。draft 是已经成形的主读法，如附渲染图请逐幅与图注对照。线索、异读、读者的条件均是研究入口。
选择一个最能改变全篇认识、而且能凭本书追究的问题。优先承接 request 或重要未决问题。observation 具体指出画法里一个错位、空白、被压成同一箭头的不同过程，或值得从另一面看的优点。设想换一种构图会显出哪种关系、必须回书查什么。没附图只据图注和视角说明。勿把你画出的关系当作证据。
entries 选最值得推进的 1–4 个已列 n- 条目编号，如有 request.entry 必选，清单空则 []。readings 写 1–3 个有具体 purpose 的重读范围，寻找原先没有采用的关键材料、最强反例及支持。每项至少一个 sections 编号，refs 可选已列 R 编号，pages 至多12个 PDF物理页，figures 至多4个 F 编号。可跨全书重新选章节及页。图像有关时请明确列 F 以便查原图。"""
MEMO_GUIDE = """在本包原文、图注及所附原页内重查 purpose。text 展开有利于回答问题的实际发现，objection 讲清异说、缺口、或前稿哪一步超出材料。写明材料怎样约束画法。分别说明作者原说、引用别人的话和你的推论，不代读者断言。refs 选2–6个本包真正使用的 R（资料少可仅1个）。"""
REVISE_GUIDE = """依据回书研究重编全篇。注意同一实体可以承担不同角色；推法被质疑时，拆出仍有独立依据的较窄判断，保留作者原说，明确哪些是暂时搁置条件下的推想。比较已有读法的长处和遗漏，用新发现决定是否换开篇、次序、措辞和视觉表达。reason 具体说明哪项发现怎样改变了编辑决定。
若第一稿已足够且没有新请求，可 keep，此时 steps=[]，用后续异读补充。若有新问题/新读法请求，或发现影响主读法，必须 rebuild。列出完整的2–8步（极短作品可1步）。沿用一段时 fromReading 写对应版本代号，part 从1起，write=[]。核查此段的过渡和假定放在新主线仍合适；暂停了推法的整段不能照搬。新写或重写时 fromReading=''，part=0，write 放一个编创步骤。每步 reason 说明为何保留或重写。正文中变动的判断必须写进拟重写的步骤，交代图如何相应改变。请优先复用已充分核对且仍适合的步骤，不要为了显新而改写。读者指定的问题必须贯穿全篇，种子材料可以是反例。"""
REPORT_GUIDE = """你负责本书的另一种完整图文读法及两种读法之间的推理。输出中文。所有依据 refs 只选同包可用 R，至少一个。可疑结论保留分歧。新的认识须有独立根据。不同转述同一材料不可算互证。
summary 具体讲读者现在能重新理解哪一处以及为什么。findings 写1–6项，区别表达变化、材料取舍和实质解释变化。比较时判断哪些命题真正相同、哪种语境交换了角色、异说分歧针对材料/推法/结论哪一步。指出原读法仍有力量之处；不能裁决则说明分歧条件。每项 current 指主读法中的一处以上，previous 指有关旧稿（用给出的版本代号；无旧版则 []）。每个 required 旧稿至少比较一次。part 从1起，指整篇用0；claim 填该步原有判断、材料或推法id，指整段才用空串。不要把读者暂停的推论改写为作者撤回。
issues 对本次选择的每个 n- 编号至少交代一次实质进展、现存分歧和重新追查需要什么。可用 entry='' 补1个新问题。已解以外 remaining 必填。找不到只限定于核过的材料。
lens 是从一个细节重新读全篇的独立视觉异读。id 短英文，opening 写出有吸引力的入手场景，relation 说清与当前主线的关系。movements 通常3–5段，各写足以独立理解的连续学术中文，段落加出处。把原作方法怎样产生认识、局部如何改变整体写到读者能自行运用。voice 用 source 原文所见、author 作者解释、editor 编者推想。仅有笔记时不用 source。
每段的 visual 选择 comparison（并看）、sequence（有序变化）或 layers（逐层展开）。2–4幅 panels：具体可见的差别写在 focus，用 detail 解释，假想标 hypothesis。asset 可用 figure（已列 F 编号）或 frame（本次主读法扉页的一基画幅编号写成字符串），无合适图片用 none 和空key，勿为凑图冒用相似图。优先借本作图版或画幅展开对照。turn 写从这幅构图看出什么、还不能确定什么。回到开篇写 returnTo，交代 disagreement、未决 open 与可从材料继续追问的 directions。全篇有信息增量，不把图上假定当新证据。"""


STAGE_GUIDE = """在最值得亲手改变一次来理解的地方设计 stage，至少一段有这个交互图。其余段可用空 title、空 marks、空 states。给2–6个标记固定的小写字母或数字 id（字母开头）和极短 label，tone 用 material 所见、relation 关系、unknown 未知。2–4个 states 用同一空间比较。frame 是本版画幅编号字符串或空串，marks 中的 x/y 均为12至88的百分比整数，标记离其他标记至少在一个方向相差24。links 只能连接当下显示的不同对象。用移动、显隐或关系的变化呈现作品独有的观察，让它反过来帮助读者理解全篇。caption 必须解释变化，根据取自本段已列材料。假想、无时间先后、并非实际位置或因果，须明确说。"""
ALIGN_GUIDE = """alignment 描述所指判断如何对应。选『同一判断』须给出至少两处具体编号，比较主语、时间、条件、归属与语气，讲清为什么可当同一判断。相似措辞不足以归并。一个图上标记的显隐无需撤证，作者被转述也不表示读者接受了该说。对 request.suspended 的每个 off 编号，至少有一项 previous 精确指向 V1 的对应步骤和编号，讲清它在新读法里究竟改变了什么，以及仍可保留的较窄判断。"""


def clipped(s, n):
    return s if len(s) <= n else s[:n] + "…（节选）"


def uniq(items):
    return list(dict.fromkeys(items))


def preview(run, art):
    if art:
        try:
            path = illustration._preview(run, art)
            return [path] if path else []
        except (OSError, subprocess.SubprocessError):
            pass
    return []


def nodes(part):
    return {node["id"]: node for k in ("sources", "claims", "rules") for node in part["graph"][k]}


def position(place, content):
    n, key = place["part"], place["claim"]
    require(
        0 <= n <= len(content["parts"]) and (not key or (n and key in nodes(content["parts"][n - 1]))),
        "比较中的判断不在所指读法或步骤内",
    )


def check_published(content, f):
    record = content["research"]
    require(record["review"]["verdict"] == "pass" and content["lenses"], "全篇比较或异读没有完成核对")
    refs = {r for p in content["parts"] for r in scene_refs(p)}
    for memo in record["readings"]:
        require(
            set(memo["readRefs"]) <= f["references"].keys()
            and set(memo["refs"]) <= set(memo["readRefs"])
            and set(memo["readFigures"]) <= f["figures"].keys(),
            "回书重读材料已失效",
        )
        refs.update(memo["refs"])
    for item in record["findings"] + record["issues"]:
        require(item["refs"] and set(item["refs"]) <= refs, "全篇判断缺少本轮依据")
        for loc in item.get("current", []):
            position(loc, content)
    for lens in content["lenses"]:
        lenses.check(lens, {r: f["references"][r] for r in refs}, f["figures"], content.get("art"))


class Desk:
    def __init__(self, run, base=None, against=None):
        self.run, self.b = run, run.book
        f = self.b.f
        self.R = {v: k for k, v in self.b.keys.items()}
        self.F = {v: k for k, v in self.b.images.items()}
        self.entries = {x["id"]: x for x in notebook.build(f, base)["entries"] if x["kind"] != "历史读法"}
        self.versions = {}
        if base:
            self.versions["V1"] = base
        if against:
            require(base and base["id"] != against["id"], "请选择同书另一版比较")
            c.check_edition(against["content"], f)
            self.versions["V2"] = against
            self.entries.update(
                (x["id"], x)
                for x in notebook.build(f, against)["entries"]
                if x["kind"] != "历史读法" and x["id"] not in self.entries
            )
        self.seed = None
        for item in [base, against, c.open_edition(run.work)]:
            if item and item["content"]["fingerprint"] == f["fingerprint"] and item["content"].get("art"):
                c.check_edition(item["content"], f)
                self.seed = item
                if item["id"] not in [r["id"] for r in self.versions.values()]:
                    self.versions["V3"] = item
                break
        self.excluded = set()
        self.pages = {row["page"] for row in self.b.refs.values() if "page" in row}

    def focus(self, q, base, whole, off, figure, lens, entry):
        if whole:
            q["whole"] = True
        if entry:
            require(entry in self.entries, "底稿条目已变化，请重新选择")
            q.update(entry=entry, item=self.note(entry, 1500))
        if figure:
            require(figure in self.F, "所选图不在本作")
            q.update(figure=self.F[figure], caption=self.b.f["figures"][figure]["text"])
        if lens is not None:
            options = lenses.available(self.b.f, base)
            require(type(lens) is int and 0 <= lens < len(options), "所选读法不存在")
            picked = options[lens]
            q["lens"] = {k: picked[k] for k in ("title", "question", "relation", "returnTo", "disagreement")}
            q["lens"]["turns"] = [m["visual"]["turn"] for m in picked["movements"]]
        if off:
            require(base and isinstance(off, dict), "请标明暂缓的版本和推法")
            q["suspended"] = []
            parts = base["content"]["parts"]
            for index, ids in off.items():
                require(str(index) in [str(n + 1) for n in range(len(parts))], "撤证步骤不在本版")
                part = parts[int(index) - 1]
                by_id = nodes(part)
                require(isinstance(ids, list) and set(ids) <= by_id.keys(), "撤证对象不在本步骤")
                if not ids:
                    continue
                self.excluded.add(c.digest(part["graph"]))
                status = argdown.evaluate(part["graph"], ids)
                q["suspended"].append(
                    dict(
                        part=int(index),
                        off={k: by_id[k]["label"] for k in ids},
                        claims={
                            x["label"]: ["缺理由", "有争议", "有理由"][status[x["id"]]]
                            for x in part["graph"]["claims"]
                        },
                    )
                )
        require(len(encode(q)) < 18000, "重读条件过长，请缩小选段")

    def note(self, ident, length=360):
        x = self.entries[ident]
        return dict(
            entry=ident,
            kind=x["kind"],
            status=x.get("status"),
            title=x["title"],
            text=clipped(x["text"], length),
            sections=x["sections"][:6],
            previousReplies=[
                clipped(self.entries[k]["text"], 180) for k in x.get("progress", [])[:2] if k in self.entries
            ],
            refs=[self.R[r] for r in x["refs"][:6]],
        )

    def corrections(self, aliases):
        keys = {self.b.keys[r] for r in aliases}
        edits = {}
        for item in self.entries.values():
            if item["kind"] in ("已核改动", "核对记", "编创复核") and keys.intersection(item["refs"]):
                # Do not silently feed an earlier rejected sentence back as evidence.
                text = item["text"].split("\n\n原稿　")[0]
                edits[text] = len(item["refs"])
        priority = sorted(edits, key=edits.get)
        return (
            (
                "\n有关的既往核改及复核（原有适用范围须保留，如改读要交代原因）\n"
                + clipped("\n".join(priority), 5500)
                + "\n"
            )
            if edits
            else ""
        )

    def ranges(self, ranges):
        for item in ranges:
            require(item["sections"] and set(item["sections"]) <= self.b.sid.keys(), "重读节号不在档案中")
            require(set(item["refs"]) <= self.b.refs.keys() and len(item["refs"]) <= 14, "重读材料超出本书")
            require(
                len(item["figures"]) <= 6
                and set(item["figures"]) <= self.b.images.keys()
                and len(item["pages"]) <= 16
                and set(item["pages"]) <= self.pages,
                "重读图版或页超出本书",
            )

    def map(self, content, rich=False):
        steps = []
        art = content.get("art", {}).get("frames", [])
        for n, p in enumerate(content["parts"], 1):
            graph = p["graph"]
            row = dict(
                step=n,
                title=p["title"],
                pivot=p["pivot"],
                root=graph["root"],
                nodes={k: v["label"] for k, v in nodes(p).items()},
                rules=[[v["id"], v["from"], v["to"], clipped(v["warrant"], 120)] for v in graph["rules"]],
                sections=p["sections"],
                refs=[self.R[k] for k in scene_refs(p)],
                blocked=c.digest(graph) in self.excluded,
            )
            if rich:
                row.update(
                    conclusion=nodes(p)[graph["root"]]["detail"],
                    limits=graph["boundary"],
                    views=[v["result"] for v in p["visual"]["views"]],
                    frame=art[n - 1]["caption"] if art else "",
                )
            steps.append(row)
        return {
            **{k: content[k] for k in ("title", "question", "throughline", "returnTo")},
            "steps": steps,
            "pairs": [[l["a"], l["b"], l["reading"]] for l in content["links"]],
        }

    def shortlist(self, request, draft):
        # Give every open problem a chance. The full item remains in the desk.
        ids = [
            k
            for k, v in self.entries.items()
            if v["kind"] not in ("编创复核", "已核改动", "核对记", "论证脉络", "历史读法")
        ]
        cue = encode(dict(question=draft["question"], reader=(request or {}).get("question", "")))
        while len(ids) > 24:
            groups = [ids[i : i + 120] for i in range(0, len(ids), 120)]

            def choose(group):
                if len(group) <= 5:
                    return group
                data = "\n".join(
                    k
                    + " "
                    + self.entries[k]["kind"]
                    + " "
                    + self.entries[k]["status"]
                    + " "
                    + clipped(self.entries[k]["text"], 310)
                    + " "
                    + clipped(
                        " ".join(
                            self.entries[x]["status"] + " " + self.entries[x]["text"]
                            for x in self.entries[k].get("progress", [])
                            if x in self.entries
                        ),
                        150,
                    )
                    for k in group
                )

                def check(a):
                    require(1 <= len(a["ids"]) <= 5 and set(a["ids"]) <= set(group), "选出1–5个已列底稿编号")

                return self.run.ask(
                    "比较本书未决问题与已有认识",
                    "选择最可能推进或修正目前全篇的1–5项。关注可用书内材料研究的分歧、跨节呼应和未处理的反例。"
                    "若先前已答或已缺证，只有新视角可能带来实质进展时再追。"
                    "仅返回本批 n- 编号，不推断原文没有的事实。",
                    cue + "\n" + data,
                    obj(ids=many),
                    check,
                )["ids"]

            ids = uniq(k for group in self.run.steps(choose, groups) for k in group)
        if request and request.get("entry"):
            ids = uniq([request["entry"], *ids])
        return ids

    def investigate(self, draft, request, fresh):
        run, b = self.run, self.b
        ids = self.shortlist(request, draft)
        survey = draft.get("survey", [])
        payload = dict(
            request=request,
            variant=bool(fresh),
            draft=self.map(draft, True),
            others={k: self.map(r["content"]) for k, r in self.versions.items() if r != self.seed},
            entries=[self.note(k) for k in ids],
        )
        outline = [f"{s['id']} {s['locator']} {s['title'][:32]}" for s in b.sid.values()]
        figures = [
            k + " " + str(b.f["figures"][fid]["page"]) + " " + b.f["figures"][fid]["text"][:50]
            for k, fid in b.images.items()
        ]
        points = [pt["thought"] + " " + " ".join(self.R[r] for r in pt["refs"]) for pt in survey]
        body = encode(payload)
        # Install a work-wide table of contents even when the dossier is large.
        # The model chooses ranges itself. No vector index or outside source is used.
        for name, group, limit in [
            ("目录", outline, 14000),
            ("原图 F 与页", figures, 12000),
            ("全篇通读线索", points, 25000),
        ]:
            room = min(limit, max(1000, 85000 - len(body)))
            stride = max(1, (sum(len(s) + 1 for s in group) + room - 1) // room)
            body += (
                "\n"
                + name
                + ("（抽列）" if stride > 1 else "")
                + "\n"
                + clipped("\n".join(group[::stride]), room)
            )

        def verify(a):
            require(
                a["observation"].strip() and a["question"].strip() and 1 <= len(a["readings"]) <= 3,
                "必须提出具体的回书研究与绘图问题",
            )
            require(
                (a["entries"] or not ids) and len(a["entries"]) <= 4 and set(a["entries"]) <= set(ids),
                "请选择本轮提供的底稿条目",
            )
            require(
                not request or not request.get("entry") or request["entry"] in a["entries"],
                "须交代读者所选条目的进展",
            )
            self.ranges(a["readings"])

        plates = preview(run, draft.get("art"))
        seek = run.ask("看全篇图，决定回书追查什么", SEEK_GUIDE, body, SEEK, verify, salt=fresh, plates=plates)
        selected = [self.note(k, 1300) for k in seek["entries"]]
        chosen = deepcopy(seek["readings"])
        if request:
            chosen[0]["refs"] = uniq([*request.get("anchors", []), *chosen[0]["refs"]])
            if request.get("figure"):
                chosen[0]["figures"] = uniq([request["figure"], *chosen[0]["figures"]])

        def read(item):
            refs, figures, material = c.evidence_pack(b, item)
            pages = uniq(b.f["figures"][b.images[x]]["page"] for x in item["figures"])
            task = encode(
                dict(
                    question=seek["question"],
                    purpose=item["purpose"],
                    draft=draft["question"],
                    observation=seek["observation"],
                    entries=selected,
                    reader=(request or {}).get("question", ""),
                )
            )

            def check(a):
                require(
                    a["text"].strip()
                    and a["objection"].strip()
                    and 1 <= len(a["refs"]) <= 6
                    and set(a["refs"]) <= set(refs),
                    "复读发现缺少推理或本包材料",
                )

            memo = run.ask(
                "回书核对 · " + item["purpose"][:28],
                MEMO_GUIDE,
                task + "\n" + material + self.corrections(refs),
                MEMO,
                check,
                pages=pages,
            )
            return dict(
                text=memo["text"],
                objection=memo["objection"],
                purpose=item["purpose"],
                refs=[b.keys[r] for r in memo["refs"]],
                readRefs=[b.keys[r] for r in refs],
                readFigures=[b.images[k] for k in figures],
                imagePages=pages,
            )

        memos = run.steps(read, chosen)
        return dict(
            question=seek["question"],
            observation=seek["observation"],
            entries=selected,
            readings=memos,
            visualReview="raster" if plates else "captions",
        )

    def brief(self, research):
        return dict(
            observation=research["observation"],
            question=research["question"],
            conclusions=[
                dict(text=m["text"], objection=m["objection"], refs=[self.R[r] for r in m["refs"]])
                for m in research["readings"]
            ],
        )

    def revise(self, draft, request, fresh, inquiry, feedback=""):
        run, b = self.run, self.b
        prior = {k: r["content"] for k, r in self.versions.items()}
        if not self.seed:
            prior["draft"] = draft
        force = bool(request or fresh or feedback)
        refs = uniq(self.R[r] for m in inquiry["readings"] for r in m["refs"])
        fig_ids = uniq(self.F[k] for m in inquiry["readings"] for k in m["readFigures"])
        body = encode(
            dict(
                request=request,
                required="rebuild" if force else "keep 或 rebuild",
                inquiry=self.brief(inquiry),
                correction=feedback,
                candidates={k: self.map(v, True) for k, v in prior.items()},
            )
        )
        body += self.sources(refs, max(8000, 65000 - len(body))) + self.figure_list(fig_ids)
        body += "\n目录\n" + clipped(
            "\n".join(s["id"] + " " + s["locator"] + " " + s["title"][:25] for s in b.sid.values()), 13000
        )

        def validate(plan):
            if plan["mode"] == "keep":
                require(not force and not plan["steps"], "本次需要针对指定问题重编全篇")
                return
            require(
                (1 if len(b.sid) <= 2 else 2) <= len(plan["steps"]) <= 8
                and plan["question"].strip()
                and plan["title"].strip()
                and plan["reason"].strip(),
                "重编需要完整的次序、问题及理由",
            )
            used = set()
            for x in plan["steps"]:
                k, n = x["fromReading"], x["part"]
                require(x["reason"].strip(), "缺少沿用或重写理由")
                if k:
                    require(not x["write"] and k in prior and 1 <= n <= len(prior[k]["parts"]), "无此旧段")
                    key = c.digest(prior[k]["parts"][n - 1]["graph"])
                    require(key not in used and key not in self.excluded, "重复或已暂停的推理不能原样沿用")
                    used.add(key)
                else:
                    require(n == 0 and len(x["write"]) == 1 and x["write"][0]["refs"], "缺新编步骤或依据")
                    self.ranges(x["write"])

        plan = run.ask(
            "决定主线、重排与沿用范围",
            c.PLAN_GUIDE.split("如果提供 request")[0] + REVISE_GUIDE,
            body,
            REVISION,
            validate,
        )
        if plan["mode"] == "keep":
            return deepcopy(draft), [], plan["reason"]
        p = {k: plan[k] for k in ("title", "question", "throughline", "returnTo")}
        p["steps"] = []
        kept, decisions = {}, []
        for i, x in enumerate(plan["steps"]):
            k, n = x["fromReading"], x["part"]
            if k:
                part = kept[i] = prior[k]["parts"][n - 1]
                step = dict(title=part["title"], lead=part["pivot"], refs=[self.R[r] for r in scene_refs(part)])
            else:
                step = x["write"][0]
            decisions.append(
                dict(
                    step=i + 1,
                    edition=self.versions[k]["id"] if k in self.versions else "",
                    part=n,
                    reason=x["reason"],
                )
            )
            p["steps"].append(step)
        run.preview(
            fingerprint=b.f["fingerprint"],
            question=p["question"],
            steps=[dict(title=s["title"], refs=[b.keys[k] for k in s["refs"]]) for s in p["steps"]],
        )

        def build(i):
            step = p["steps"][i]
            if i in kept:
                run.event("保留已审段落 · " + step["title"])
                scene = deepcopy(kept[i])
            else:
                scene = c.compose_step(run, p, i, request, self.corrections)
                scene.update({k: step[k] for k in ("title", "pivot", "sections", "design")})
            run.preview(**{str(i): dict(visual=scene["visual"], paragraphs=scene["paragraphs"])})
            return scene

        scenes = run.steps(build, range(len(p["steps"])))
        focus = encode(dict(plan=plan["reason"], research=self.brief(inquiry), review=feedback))
        ending = c.join(run, p, scenes, request, research="重编提示，仅据已展开步骤论证主线\n" + focus + "\n")
        content = {k: draft[k] for k in ("work", "schemaVersion", "fingerprint", "sourceStatus", "survey")}
        content.update(parts=scenes, title=p["title"], question=p["question"], **ending)
        content["art"] = illustration.paint(run, content)
        return content, decisions, plan["reason"]

    def sources(self, refs, budget):
        if not refs:
            return ""
        room = max(120, budget // len(refs))
        return "\n可用 R 材料\n" + "\n".join(clipped(self.b.line(k), room) for k in refs)

    def figure_list(self, ids):
        return "\n可用图版\n" + "\n".join(
            k + " " + self.b.f["figures"][self.b.images[k]]["text"][:110] for k in ids
        )

    def compare(self, content, request, inquiry, decisions, reason, feedback=""):
        run, b = self.run, self.b
        refs = uniq(
            [self.R[r] for m in inquiry["readings"] for r in m["refs"]]
            + [self.R[r] for part in content["parts"] for r in scene_refs(part)]
        )
        texts = {k: b.refs[k] for k in refs}
        figures = uniq(
            [self.F[i["figure"]] for part in content["parts"] for i in part["visual"]["items"] if i["figure"]]
            + [
                self.F[f]
                for m in inquiry["readings"]
                for f in m["readFigures"]
                if b.f["figures"][f]["page"] in m["imagePages"]
            ]
        )
        issues = {x["entry"] for x in inquiry["entries"]}
        context = encode(
            dict(
                current=self.map(content, True),
                motive=reason,
                required={k: self.map(v["content"]) for k, v in self.versions.items()},
                research=self.brief(inquiry),
                entries=inquiry["entries"],
                request=request,
            )
        )
        context += self.figure_list(figures)
        plates = preview(run, content["art"])

        def validate(a):
            require(a["summary"].strip() and a["findings"] and a["issues"], "缺少实质比较或问题进展")
            require({x["entry"] for x in a["issues"] if x["entry"]} == issues, "问题进展编号不对应所选问题")
            require(
                {x["edition"] for p in a["findings"] for x in p["previous"]} == set(self.versions),
                "请对照指定读法，勿引用其他版本",
            )
            for row in a["findings"] + a["issues"]:
                require(row["refs"] and set(row["refs"]) <= texts.keys(), "全篇解释引证超出本次材料")
            for row in a["findings"]:
                require(row["current"] and row["text"].strip() and row["title"].strip(), "缺少实际认识或位置")
                for loc in row["current"]:
                    position(loc, content)
                for loc in row["previous"]:
                    position(loc, self.versions[loc["edition"]]["content"])
                if row["alignment"] == "同一判断":
                    points = row["previous"] + row["current"]
                    require(
                        len({encode(loc) for loc in points if loc["claim"]}) >= 2,
                        "同一判断必须落实到两个具体语境",
                    )
            affected = {(s["part"], k) for s in (request or {}).get("suspended", []) for k in s["off"]}
            addressed = {
                (loc["part"], loc["claim"])
                for x in a["findings"]
                for loc in x["previous"]
                if loc["edition"] == "V1"
            }
            require(affected <= addressed, "还须解释暂缓的这些材料或推法 " + str(affected - addressed))
            for row in a["issues"]:
                require(
                    row["question"].strip()
                    and row["resolution"].strip()
                    and (row["status"] == "已解" or row["remaining"].strip()),
                    "请交代问题的进展和缺口",
                )
            lenses.check(a["lens"], texts, figures, content["art"])
            require(
                any(m["visual"]["stage"]["states"] for m in a["lens"]["movements"]), "至少设计一处可探索的构图"
            )
            require(
                sum(len(x["text"]) for m in a["lens"]["movements"] for x in m["paragraphs"]) >= 320,
                "异读需要展开推理和材料",
            )
            used = {r for x in a["findings"] + a["issues"] + list(lenses.rows(a["lens"])) for r in x["refs"]}
            reread = {self.R[r] for m in inquiry["readings"] for r in m["refs"]}
            require(used & reread, "比较或异读须实际采用本次回书研究的材料")

        for attempt in range(2):
            packet = context + "\n上轮审校建议 " + feedback + self.corrections(refs)
            packet += self.sources(refs, max(8000, 82000 - len(packet)))
            a = run.ask(
                "比较读法，编创从细节重读全篇的图文",
                REPORT_GUIDE + "\n" + ALIGN_GUIDE + "\n" + STAGE_GUIDE,
                packet,
                REPORT,
                validate,
                plates=plates,
            )
            # Review against unabridged cited passages, compared nodes and actual pages.
            # Long packets are split; no single reviewer is represented as seeing all of them.
            rows = [*a["findings"], *a["issues"], *lenses.rows(a["lens"])]
            cited = uniq(r for x in rows for r in x["refs"])
            images = uniq(
                b.f["figures"][b.images[x["asset"]["key"]]]["page"]
                for x in rows
                if x.get("asset", {}).get("kind") == "figure"
            )
            instruction = """在新会话复核全篇重读。检查对照的旧说和本版说法是否准确，局部与主线、图示是否一致，读者暂停的条件是否得到尊重。逐项审视本包可核的引文、共源、语气、图例及不同解释的理由。允许有依据的不同读法。分批材料时只判断本批可核部分。图的假设不能当作材料。若主读法本身仍须改动给 rebuild，若只需修改异读或研究比较给 revise，否则 pass。note 具体指出需要改哪里或查过哪些关键关系。"""
            frame = "各读法与回书发现\n" + context + "\n待复核稿\n" + encode(a) + "\n原文和推导分批复核\n"
            blocks = [b.line(r) for r in cited]
            targets = uniq(
                (loc.get("edition", "current"), loc["part"])
                for x in a["findings"]
                for loc in x["previous"] + x["current"]
                if loc["part"]
            )
            for k, n in targets:
                part = (content if k == "current" else self.versions[k]["content"])["parts"][n - 1]
                blocks.append(self.argument(k, n, part))
            blocks.append(self.corrections(cited))
            batches = chunk(blocks, 89000 - len(frame))
            reviews = []
            for idx, batch in enumerate(batches):
                review = run.ask(
                    "复核全篇比较与异读",
                    instruction,
                    frame + f"第 {idx + 1}/{len(batches)} 批\n" + batch,
                    AUDIT,
                    lambda r: require(r["note"].strip(), "请说明复核范围或问题"),
                    pages=images,
                    plates=plates,
                )
                reviews.append(review)
            problems = [r["note"] for r in reviews if r["verdict"] != "pass"]
            if not problems:
                break
            feedback = "\n".join(problems)
            if any(r["verdict"] == "rebuild" for r in reviews):
                return None, feedback
        else:
            raise ValueError("异读与全篇的关系仍待核对 · " + feedback)

        a = deepcopy(a)
        for item in [*a["issues"], *a["findings"], *lenses.rows(a["lens"])]:
            item["refs"] = [b.keys[k] for k in item["refs"]]
            if item.get("asset", {}).get("kind") == "figure":
                item["asset"]["key"] = b.images[item["asset"]["key"]]
        for finding in a["findings"]:
            finding["parts"] = uniq(loc["part"] for loc in finding["current"] if loc["part"])
            for loc in finding["previous"]:
                loc["edition"] = self.versions[loc["edition"]]["id"]
        content["lenses"] = [a.pop("lens")]
        content["research"] = dict(
            **a,
            question=inquiry["question"],
            observation=inquiry["observation"],
            reason=reason,
            visualReview=inquiry["visualReview"],
            readings=inquiry["readings"],
            decisions=decisions,
            reused=[x for x in decisions if x["edition"]],
            review=dict(
                verdict="pass",
                note="\n".join(r["note"] for r in reviews),
                imagePages=images,
                readRefs=[b.keys[k] for k in cited],
                art="raster" if plates else "captions",
            ),
        )
        return content, ""

    def argument(self, version, n, part):
        sources = [
            dict(id=x["id"], kind=x["kind"], detail=x["detail"], refs=[self.R[r] for r in x["refs"]])
            for x in part["graph"]["sources"]
        ]
        return (
            encode(
                dict(
                    version=version,
                    step=n,
                    reading=[x["text"] for x in part["paragraphs"]],
                    graph=dict(part["graph"], sources=sources),
                )
            )
            + "\n"
        )

    def develop(self, draft, request, fresh):
        inquiry = self.investigate(draft, request, fresh)
        feedback = ""
        for _ in range(2):
            content, decisions, reason = self.revise(draft, request, fresh, inquiry, feedback)
            content, feedback = self.compare(content, request, inquiry, decisions, reason, feedback)
            if content:
                return content
        raise ValueError("图与全篇解释仍有分歧，未发布 · " + feedback)


def chunk(blocks, limit):
    batches, group, size = [], [], 0
    for block in blocks:
        require(len(block) <= limit, "复核包过大，请减少一次比较的内容")
        if size + len(block) > limit and group:
            batches.append("".join(group))
            group, size = [], 0
        group.append(block)
        size += len(block)
    return [*batches, "".join(group)]
