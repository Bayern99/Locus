"""Offline and Chrome smoke tests for Locus v2 visual conception, sandbox security, and visual audit."""

from base64 import b64encode
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from engine import config, runner, visual_audit as va, visual_conception as vc


TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02"
    b"\x08\x02\x00\x00\x00\xfd\xd4\x9as\x00\x00\x00\x14IDATx\x9cc\xf8\xcf"
    b"\xc0\xc0\xc0\xc0\xc4\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)
TINY_PNG_URI = "data:image/png;base64," + b64encode(TINY_PNG).decode("ascii")

PALETTE_A = {
    "paper": "#faf7f0",
    "paperAlt": "#efe9dc",
    "ink": "#1f2a29",
    "inkMuted": "#626d68",
    "accent": "#9e3b2c",
    "counter": "#1e5f58",
    "voidTone": "#dfd9c9",
}

PALETTE_B = {
    "paper": "#f5f6f8",
    "paperAlt": "#e8ecf0",
    "ink": "#182028",
    "inkMuted": "#596573",
    "accent": "#b55224",
    "counter": "#2b5c8f",
    "voidTone": "#d6dde5",
}

REFS = ["r-folio-01", "r-folio-02", "r-note-01", "w2:r-comp-01"]
FIGS = ["f-plate-01", "f-plate-02"]


def _sample_landscape(topology="constellation"):
    nodes = [
        {
            "id": "n1",
            "label": "初版木刻版式",
            "sublabel": "单栏留白",
            "x": 22,
            "y": 35,
            "weight": 4,
            "tone": "origin",
            "targetPart": 1,
            "refs": ["r-folio-01"],
            "figure": "f-plate-01",
            "epistemicKind": "source",
        },
        {
            "id": "n2",
            "label": "修订双栏排印",
            "sublabel": "旁注移位",
            "x": 76,
            "y": 62,
            "weight": 5,
            "tone": "tension",
            "targetPart": 2,
            "refs": ["r-folio-02", "r-note-01"],
            "figure": "",
            "epistemicKind": "editor",
        },
    ]
    edges = [{"from": "n1", "to": "n2", "label": "旁注迁徙", "style": "tension"}]
    tracks = []
    strata = []
    void_spans = []
    sandbox = None
    if topology == "dual_axis":
        tracks = [
            {
                "id": "tr-main",
                "label": "正文主栏",
                "tone": "primary",
                "events": [
                    {
                        "id": "ev1",
                        "pos": 20,
                        "label": "首刻刊行",
                        "detail": "行距疏朗",
                        "targetPart": 1,
                        "ref": "r-folio-01",
                        "figure": "",
                        "epistemicKind": "source",
                    }
                ],
            },
            {
                "id": "tr-gloss",
                "label": "批注旁栏",
                "tone": "counter",
                "events": [
                    {
                        "id": "ev2",
                        "pos": 75,
                        "label": "夹注合排",
                        "detail": "版心压缩",
                        "targetPart": 2,
                        "ref": "r-folio-02",
                        "figure": "f-plate-02",
                        "epistemicKind": "note",
                    }
                ],
            },
        ]
    elif topology == "strata":
        strata = [
            {
                "id": "st1",
                "depthLabel": "底层 · 原刻",
                "title": "大字疏行底本",
                "summary": "保留页边宽白",
                "epistemicKind": "source",
                "targetPart": 1,
                "refs": ["r-folio-01"],
                "figure": "f-plate-01",
                "silence": "未录刻工姓名",
            },
            {
                "id": "st2",
                "depthLabel": "上层 · 改排",
                "title": "增补校勘记",
                "summary": "压缩页眉并入双行小注",
                "epistemicKind": "editor",
                "targetPart": 2,
                "refs": ["r-note-01"],
                "figure": "",
                "silence": "缺失删改草稿",
            },
        ]
    elif topology == "void_stage":
        void_spans = [
            {
                "id": "vs1",
                "label": "佚失序跋",
                "gapText": "卷首原序残缺三行",
                "boundaryNote": "不可凭后世重刻补字",
                "x": 38,
                "y": 18,
                "w": 26,
                "h": 42,
                "targetPart": 1,
                "refs": ["r-folio-01"],
                "epistemicKind": "source",
            }
        ]
    elif topology == "custom_sandbox":
        sandbox = _sample_sandbox()
    return {
        "topology": topology,
        "title": "版式与旁注张力图",
        "subtitle": "追踪栏位如何改写阅读秩序",
        "centralTension": "正文主栏稳定而旁注位置两次迁徙（结构示意图，非实体复原）",
        "nodes": nodes,
        "edges": edges,
        "tracks": tracks,
        "strata": strata,
        "voidSpans": void_spans,
        "sandbox": sandbox,
    }


def _sample_sandbox():
    return {
        "html": (
            '<div id="stage">'
            '<h2 id="st-title">版心切换</h2>'
            '<div id="bar" class="bar"></div>'
            "</div>"
        ),
        "css": ".bar{height:24px;border-radius:6px;background:var(--locus-accent);transition:width .2s;}",
        "js": (
            "function applyState(stIdx){"
            "  var init = window.__LOCUS_INIT__ || {};"
            "  var states = init.states || [];"
            "  var cur = states[stIdx] || states[0] || {};"
            "  var t = document.getElementById('st-title');"
            "  var b = document.getElementById('bar');"
            "  if(t){ t.textContent = cur.label || 'default'; }"
            "  if(b){ b.style.width = (stIdx % 2 === 0) ? '35%' : '82%'; }"
            "}"
            "applyState((window.__LOCUS_INIT__ && window.__LOCUS_INIT__.stateIndex) || 0);"
            "window.addEventListener('message', function(e){"
            "  if(e.data && (e.data.type === 'locus:init' || e.data.type === 'locus:stateChange')){"
            "    applyState(e.data.stateIndex || 0);"
            "  }"
            "});"
        ),
        "bindings": {"refs": ["r-folio-01"], "figures": ["f-plate-01"]},
        "states": [
            {"id": "early", "label": "初刻单栏", "caption": "页边宽阔，批注独立"},
            {"id": "late", "label": "改排合栏", "caption": "旁注挤入行间并压缩字距"},
        ],
    }


def _all_sample_exhibits():
    return {
        "aligned_timelines": {
            "kind": "aligned_timelines",
            "title": "两版刊刻对照轴",
            "instruction": "观察两版栏位变化",
            "epistemicNote": "根据 r-folio-01 与 r-folio-02 的版面记录对齐，时间轴比例仅为相对顺序。",
            "data": {
                "tracks": [
                    {
                        "id": "ed1",
                        "label": "初刻本",
                        "tone": "origin",
                        "events": [
                            {
                                "id": "e1",
                                "pos": 25,
                                "label": "单栏十行",
                                "detail": "每行二十字",
                                "ref": "r-folio-01",
                                "figure": "f-plate-01",
                                "epistemicKind": "source",
                            }
                        ],
                    },
                    {
                        "id": "ed2",
                        "label": "重校本",
                        "tone": "tension",
                        "events": [
                            {
                                "id": "e2",
                                "pos": 70,
                                "label": "双行小注",
                                "detail": "增入校语",
                                "ref": "r-folio-02",
                                "figure": "",
                                "epistemicKind": "note",
                            }
                        ],
                    },
                ],
                "alignments": [
                    {
                        "fromTrack": "ed1",
                        "fromEvent": "e1",
                        "toTrack": "ed2",
                        "toEvent": "e2",
                        "relation": "版式改排",
                        "note": "小字夹注挤占行距",
                    }
                ],
            },
            "sandbox": None,
        },
        "negative_space_plate": {
            "kind": "negative_space_plate",
            "title": "残叶留白对读",
            "instruction": "切换原貌留白与校记补读",
            "epistemicNote": "空白方框代表原件漫漶之处；补字来自二级校注，不可当作原文。",
            "data": {
                "lines": [
                    {
                        "id": "ln1",
                        "text": "凡建屋必先审风向与高差。",
                        "gaps": [
                            {
                                "id": "g1",
                                "placeholder": "漫漶三字",
                                "reveal": "依声学记补",
                                "epistemicKind": "note",
                                "ref": "r-note-01",
                                "note": "后世批校推拟",
                            }
                        ],
                    }
                ],
                "states": [
                    {"id": "raw", "label": "原文残缺态", "revealedGapIds": [], "caption": "保留原件空缺"},
                    {"id": "annotated", "label": "显示校注推拟", "revealedGapIds": ["g1"], "caption": "标示校记补读"},
                ],
            },
            "sandbox": None,
        },
        "assemblage_swap": {
            "kind": "assemblage_swap",
            "title": "锚定词句的语境互换",
            "instruction": "切换相邻段落观察句意转移",
            "epistemicNote": "用于比较同一构件在不同编排语境中的推论边界。",
            "data": {
                "anchor": {
                    "id": "anc",
                    "label": "回廊尺度句",
                    "detail": "原文仅记步数未写材质",
                    "ref": "r-folio-01",
                    "figure": "f-plate-01",
                },
                "contexts": [
                    {
                        "id": "ctx1",
                        "label": "测量语境",
                        "caption": "与尺度表同读",
                        "claimShift": "偏重比例规则",
                        "neighbors": [
                            {
                                "label": "柱距记录",
                                "role": "约束尺度",
                                "epistemicKind": "source",
                                "ref": "r-folio-01",
                                "figure": "",
                            }
                        ],
                        "boundary": "未涉屋面结构",
                    },
                    {
                        "id": "ctx2",
                        "label": "声学推想语境",
                        "caption": "与混响笔记同读",
                        "claimShift": "转向传播衰减假说",
                        "neighbors": [
                            {
                                "label": "假想反射面",
                                "role": "待测条件",
                                "epistemicKind": "hypothesis",
                                "ref": "",
                                "figure": "",
                            }
                        ],
                        "boundary": "缺少实测波形",
                    },
                ],
            },
            "sandbox": None,
        },
        "counterfactual_stage": {
            "kind": "counterfactual_stage",
            "title": "两种布局假想舞台",
            "instruction": "对比两种重构假设的空间差别",
            "epistemicNote": "舞台坐标均为假想重构，用于辨别所需新证据，不能视为测量。",
            "data": {
                "marks": [
                    {"id": "m1", "label": "主厅", "tone": "origin"},
                    {"id": "m2", "label": "侧廊", "tone": "counter"},
                ],
                "scenarios": [
                    {
                        "id": "s1",
                        "label": "近距耦合",
                        "caption": "假设二者直接连通",
                        "epistemicKind": "hypothesis",
                        "marks": [{"id": "m1", "x": 30, "y": 50}, {"id": "m2", "x": 50, "y": 50}],
                        "links": [{"from": "m1", "to": "m2", "label": "直通", "kind": "hypothetical"}],
                        "testNeeded": "核对地基门坎痕迹",
                    },
                    {
                        "id": "s2",
                        "label": "隔院分离",
                        "caption": "假设中间存在隔墙",
                        "epistemicKind": "hypothesis",
                        "marks": [{"id": "m1", "x": 20, "y": 40}, {"id": "m2", "x": 80, "y": 65}],
                        "links": [{"from": "m1", "to": "m2", "label": "隔墙阻断", "kind": "contrast"}],
                        "testNeeded": "查对剖面夯土记录",
                    },
                ],
            },
            "sandbox": None,
        },
        "plate_dissection": {
            "kind": "plate_dissection",
            "title": "原版插图框选细读",
            "instruction": "逐一查看图版局部框区",
            "epistemicNote": "框选坐标对应扫描图版归一化区域，观察与疑问分开标明。",
            "data": {
                "figure": "f-plate-01",
                "caption": "植物标本铜版插图",
                "hotspots": [
                    {
                        "id": "h1",
                        "label": "叶脉刻线",
                        "x": 0.1,
                        "y": 0.15,
                        "w": 0.35,
                        "h": 0.3,
                        "observation": "细密平行斜线刻画背面纹理",
                        "tension": "正文未提背面绒毛",
                        "ref": "r-folio-01",
                        "epistemicKind": "source",
                    },
                    {
                        "id": "h2",
                        "label": "右侧比例尺",
                        "x": 0.6,
                        "y": 0.55,
                        "w": 0.3,
                        "h": 0.35,
                        "observation": "印有分寸刻画线",
                        "tension": "与附录换算略有出入",
                        "ref": "r-note-01",
                        "epistemicKind": "note",
                    },
                ],
            },
            "sandbox": None,
        },
        "stratigraphy_layers": {
            "kind": "stratigraphy_layers",
            "title": "文本层位剖面",
            "instruction": "由早至晚查看各层来源",
            "epistemicNote": "分层反映文献传抄顺序，不代表每层内部均完备无缺。",
            "data": {
                "layers": [
                    {
                        "id": "ly1",
                        "depthLabel": "底层 · 一手测绘",
                        "title": "野外手稿记录",
                        "epistemicKind": "source",
                        "summary": "记录原始角度读数",
                        "items": [{"label": "南侧基线", "detail": "注记方位角", "ref": "r-folio-01"}],
                        "silence": "未写天气误差",
                    },
                    {
                        "id": "ly2",
                        "depthLabel": "表层 · 编者综论",
                        "title": "合刊定稿推论",
                        "epistemicKind": "editor",
                        "summary": "归纳整体地形趋势",
                        "items": [{"label": "地形综论", "detail": "合并三处读数", "ref": "r-folio-02"}],
                        "silence": "略去中间计算稿",
                    },
                ]
            },
            "sandbox": None,
        },
        "spatial_constellation": {
            "kind": "spatial_constellation",
            "title": "概念与材料重分组星图",
            "instruction": "切换分组标准观察连线重写",
            "epistemicNote": "星图位置体现分析关联，不表示地理方位。",
            "data": {
                "items": [
                    {"id": "i1", "label": "水准仪", "detail": "水平基准器", "ref": "r-folio-01", "figure": "f-plate-01"},
                    {"id": "i2", "label": "星表注记", "detail": "历法对齐依据", "ref": "r-folio-02", "figure": ""},
                ],
                "views": [
                    {
                        "label": "按器械门类",
                        "result": "两项分属测量与文献",
                        "groups": [
                            {"label": "器物", "entries": [{"item": "i1", "reading": "提供水平参考"}]},
                            {"label": "文献", "entries": [{"item": "i2", "reading": "记录日期校准"}]},
                        ],
                        "links": [{"from": "i1", "to": "i2", "label": "校准"}],
                    },
                    {
                        "label": "按误差来源",
                        "result": "共归为基准传递环节",
                        "groups": [
                            {
                                "label": "误差链",
                                "entries": [
                                    {"item": "i1", "reading": "器身倾角漂移"},
                                    {"item": "i2", "reading": "抄写换算舍入"},
                                ],
                            }
                        ],
                        "links": [{"from": "i2", "to": "i1", "label": "反推器差"}],
                    },
                ],
            },
            "sandbox": None,
        },
        "concept_drift": {
            "kind": "concept_drift",
            "title": "跨作品概念漂移带",
            "instruction": "追踪核心概念在两部作品间的操作转向",
            "epistemicNote": "跨书对照仅依据各自明确引文，保留原书限定。",
            "data": {
                "concept": "尺度校准",
                "stops": [
                    {
                        "id": "st-1",
                        "workId": "work-alpha",
                        "workTitle": "测绘手记",
                        "operation": "anchor",
                        "meaning": "以实体杆长作固定参考",
                        "excerpt": "基准杆长不可易",
                        "ref": "r-folio-01",
                        "tension": "仅适用平地短距",
                        "epistemicKind": "source",
                    },
                    {
                        "id": "st-2",
                        "workId": "work-beta",
                        "workTitle": "图版算学",
                        "operation": "reframe",
                        "meaning": "转为比例尺换算系数",
                        "excerpt": "比例随时改易而比例关系守恒",
                        "ref": "w2:r-comp-01",
                        "tension": "放大图版引入纸张伸缩",
                        "epistemicKind": "author",
                    },
                ],
            },
            "sandbox": None,
        },
        "custom_sandbox": {
            "kind": "custom_sandbox",
            "title": "定制版心交互沙盒",
            "instruction": "切换初刻与改排两种状态",
            "epistemicNote": "条宽比例为示意数值，非毫米级实测。",
            "data": {"states": _sample_sandbox()["states"]},
            "sandbox": _sample_sandbox(),
        },
    }


class VisualConceptionTests(TestCase):
    def test_palette_and_typography_validation(self):
        vc.check_palette(PALETTE_A)
        vc.check_typography("editorial-serif")
        vc.check_typography("poetic-spacious")
        vc.check_typography("archival-plate")

        bad_palettes = [
            {**PALETTE_A, "accent": "#12345"},
            {**PALETTE_A, "paper": "white"},
            {**PALETTE_A, "ink": PALETTE_A["paper"]},
            {k: v for k, v in PALETTE_A.items() if k != "voidTone"},
        ]
        for bad in bad_palettes:
            with self.assertRaises(ValueError):
                vc.check_palette(bad)

        with self.assertRaises(ValueError):
            vc.check_typography("sans-fallback")

    def test_landscape_five_topologies_and_rejections(self):
        for topo in vc.LANDSCAPE_TOPOLOGIES:
            with self.subTest(topology=topo):
                vc.check_landscape(_sample_landscape(topo), 2, REFS, FIGS)

        # topologySpecJson normalization check without mutating input
        raw_dual = _sample_landscape("dual_axis")
        spec_payload = json.dumps({"tracks": raw_dual.pop("tracks")})
        raw_dual.pop("strata")
        raw_dual.pop("voidSpans")
        raw_dual.pop("sandbox")
        raw_dual["topologySpecJson"] = spec_payload
        vc.check_landscape(raw_dual, 2, REFS, FIGS)
        self.assertIn("topologySpecJson", raw_dual)

        # Reject invalid bounds, weights, tones, targetPart, refs, figures
        def mut_bad_xy(l):
            l["nodes"][0]["x"] = 105

        def mut_bad_weight(l):
            l["nodes"][0]["weight"] = 6

        def mut_bad_part(l):
            l["nodes"][1]["targetPart"] = 3

        def mut_foreign_ref(l):
            l["nodes"][0]["refs"] = ["r-unknown"]

        def mut_foreign_fig(l):
            l["nodes"][0]["figure"] = "f-unknown"

        def mut_nested_track_ref(l):
            l["tracks"][0]["events"][0]["ref"] = "r-foreign"

        def mut_missing_sandbox(l):
            l["sandbox"] = None

        for mut in (mut_bad_xy, mut_bad_weight, mut_bad_part, mut_foreign_ref, mut_foreign_fig):
            bad = _sample_landscape("constellation")
            mut(bad)
            with self.assertRaises(ValueError):
                vc.check_landscape(bad, 2, REFS, FIGS)

        bad_dual = _sample_landscape("dual_axis")
        mut_nested_track_ref(bad_dual)
        with self.assertRaises(ValueError):
            vc.check_landscape(bad_dual, 2, REFS, FIGS)

        bad_sb = _sample_landscape("custom_sandbox")
        mut_missing_sandbox(bad_sb)
        with self.assertRaises(ValueError):
            vc.check_landscape(bad_sb, 2, REFS, FIGS)

    def test_all_eight_declarative_exhibits_and_nested_refs(self):
        exhibits = _all_sample_exhibits()
        for kind in vc.DECLARATIVE_EXHIBIT_KINDS:
            with self.subTest(kind=kind):
                ex = deepcopy(exhibits[kind])
                vc.check_exhibit(ex, REFS, FIGS)

                # Also verify raw payloadJson path works cleanly in check_exhibit & build_exhibit
                raw = {
                    "kind": kind,
                    "title": ex["title"],
                    "instruction": ex["instruction"],
                    "epistemicNote": ex["epistemicNote"],
                    "payloadJson": json.dumps(ex["data"], ensure_ascii=False),
                }
                vc.check_exhibit(raw, REFS, FIGS)

        # Reject plate_dissection out-of-bounds and foreign figure
        bad_plate = deepcopy(exhibits["plate_dissection"])
        bad_plate["data"]["hotspots"][0]["w"] = 0.95
        with self.assertRaises(ValueError):
            vc.check_exhibit(bad_plate, REFS, FIGS)

        bad_plate_fig = deepcopy(exhibits["plate_dissection"])
        bad_plate_fig["data"]["figure"] = "f-missing"
        with self.assertRaises(ValueError):
            vc.check_exhibit(bad_plate_fig, REFS, FIGS)

        # Reject nested foreign ref in stratigraphy & concept_drift
        bad_strat = deepcopy(exhibits["stratigraphy_layers"])
        bad_strat["data"]["layers"][0]["items"][0]["ref"] = "r-alien"
        with self.assertRaises(ValueError):
            vc.check_exhibit(bad_strat, REFS, FIGS)

        bad_drift = deepcopy(exhibits["concept_drift"])
        bad_drift["data"]["stops"][1]["ref"] = "w2:missing"
        with self.assertRaises(ValueError):
            vc.check_exhibit(bad_drift, REFS, FIGS)

        # build_exhibit with mock run without tier argument
        def mock_ask(name, instruction, data, schema, validate):
            ans = {
                "kind": "negative_space_plate",
                "title": "残叶",
                "instruction": "切换状态",
                "epistemicNote": "补字仅作校注提示。",
                "payloadJson": json.dumps(exhibits["negative_space_plate"]["data"], ensure_ascii=False),
            }
            validate(ans)
            return ans

        class MockRun:
            ask = staticmethod(mock_ask)

        built = vc.build_exhibit(
            MockRun(),
            {"summary": "残叶校读"},
            {"partIndex": 1, "kind": "negative_space_plate", "focus": "留白", "designPrompt": "对照"},
            REFS,
            FIGS,
        )
        self.assertIsNone(built["sandbox"])
        self.assertIn("lines", built["data"])

    def test_custom_sandbox_security_rejections_and_limits(self):
        valid_sb = _sample_sandbox()
        vc.validate_sandbox_exhibit(valid_sb, REFS, FIGS, epistemic_note="示意图")
        vc.check_exhibit(_all_sample_exhibits()["custom_sandbox"], REFS, FIGS)

        unsafe_snippets = [
            ("fetch", {"js": "fetch('/api/x');"}),
            ("xhr", {"js": "new XMLHttpRequest();"}),
            ("ws", {"js": "new WebSocket('ws:x');"}),
            ("eventsource", {"js": "new EventSource('x');"}),
            ("beacon", {"js": "navigator.sendBeacon('x');"}),
            ("win_open", {"js": "window.open('x');"}),
            ("win_top", {"js": "window.top.x = 1;"}),
            ("win_parent", {"js": "window.parent.postMessage('a','*');"}),
            ("parent_dot", {"js": "parent.postMessage('a','*');"}),
            ("top_dot", {"js": "top.location='x';"}),
            ("cookie", {"js": "var c = document.cookie;"}),
            ("localStorage", {"js": "localStorage.getItem('k');"}),
            ("sessionStorage", {"js": "sessionStorage.setItem('k','v');"}),
            ("indexedDB", {"js": "indexedDB.open('db');"}),
            ("eval", {"js": "eval('1+1');"}),
            ("new_Function", {"js": "new Function('return 1')();"}),
            ("dynamic_import", {"js": "import('mod');"}),
            ("http_url", {"css": "body{background:url(http://example.com/a.png);}"}),
            ("https_url", {"html": "<img src='https://example.com/a.png'>"}),
            ("proto_relative", {"html": "<img src='//example.com/a.png'>"}),
            ("js_line_comment", {"js": "// hidden comment\nvar x=1;"}),
            ("script_src", {"html": "<script src='evil.js'></script>"}),
            ("iframe", {"html": "<iframe></iframe>"}),
            ("object", {"html": "<object data='x'></object>"}),
            ("embed", {"html": "<embed src='x'>"}),
            ("link_href", {"html": "<link rel='stylesheet' href='a.css'>"}),
        ]
        for label, override in unsafe_snippets:
            with self.subTest(pattern=label):
                bad = deepcopy(valid_sb)
                bad.update(override)
                with self.assertRaises(ValueError):
                    vc.validate_sandbox_exhibit(bad, REFS, FIGS, epistemic_note="示意图")

        # Size limits
        for field, limit in vc.SANDBOX_LIMITS.items():
            bad = deepcopy(valid_sb)
            bad[field] = "a" * (limit + 1)
            with self.assertRaises(ValueError):
                vc.validate_sandbox_exhibit(bad, REFS, FIGS, epistemic_note="示意图")

        # Foreign bindings, empty states, empty epistemicNote
        bad_ref = deepcopy(valid_sb)
        bad_ref["bindings"]["refs"] = ["r-unknown"]
        with self.assertRaises(ValueError):
            vc.validate_sandbox_exhibit(bad_ref, REFS, FIGS, epistemic_note="示意图")

        bad_fig = deepcopy(valid_sb)
        bad_fig["bindings"]["figures"] = ["f-unknown"]
        with self.assertRaises(ValueError):
            vc.validate_sandbox_exhibit(bad_fig, REFS, FIGS, epistemic_note="示意图")

        bad_states = deepcopy(valid_sb)
        bad_states["states"] = []
        with self.assertRaises(ValueError):
            vc.validate_sandbox_exhibit(bad_states, REFS, FIGS, epistemic_note="示意图")

        with self.assertRaises(ValueError):
            vc.validate_sandbox_exhibit(valid_sb, REFS, FIGS, epistemic_note="   ")

    def test_multi_proposal_conception_and_assets(self):
        landscape_raw = _sample_landscape("dual_axis")
        tracks = landscape_raw.pop("tracks")
        landscape_raw.pop("strata")
        landscape_raw.pop("voidSpans")
        landscape_raw.pop("sandbox")
        landscape_raw["topologySpecJson"] = json.dumps({"tracks": tracks}, ensure_ascii=False)

        proposal_winner = {
            "id": "p-dual",
            "title": "双轨版面流变",
            "metaphor": "将正文与批注排作并驰双轴",
            "topology": "dual_axis",
            "palette": PALETTE_A,
            "typography": "editorial-serif",
            "exhibitKinds": ["aligned_timelines", "negative_space_plate"],
            "strength": "直接展示批注何时挤入正文栏心",
            "whyChosenOrRejected": "最直接呈现两版栏位关系的迁移与边界。",
            "selected": True,
        }
        proposal_rejected = {
            "id": "p-void",
            "title": "留白舞台",
            "metaphor": "以空白凸显残缺",
            "topology": "void_stage",
            "palette": PALETTE_B,
            "typography": "poetic-spacious",
            "exhibitKinds": ["negative_space_plate"],
            "strength": "突出佚失位置",
            "whyChosenOrRejected": "难以同时展示两版多行排印的对齐变化，故改用双轨拓扑。",
            "selected": False,
        }

        conception_reply = {
            "centralRelation": "让读者亲眼看见批注如何从页外迁入正文行间",
            "proposals": [proposal_winner, proposal_rejected],
            "palette": PALETTE_A,
            "typography": "editorial-serif",
            "landscape": landscape_raw,
            "exhibitBlueprints": [
                {"partIndex": 1, "kind": "aligned_timelines", "focus": "双版对齐", "designPrompt": "排成两轨"},
                {"partIndex": 2, "kind": "negative_space_plate", "focus": "残缺留白", "designPrompt": "标出补字层"},
            ],
        }

        calls = []

        class MockRunNoTier:
            def ask(self, name, instruction, data, schema, validate):
                calls.append(name)
                vc.check_shape(conception_reply, schema)
                validate(conception_reply)
                return conception_reply

        res = vc.conceive_visual_system(
            MockRunNoTier(),
            {"title": "版式流变研究"},
            [{"title": "初刻"}, {"title": "重校"}],
            REFS,
            FIGS,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(res["landscape"]["topology"], "dual_axis")
        self.assertEqual(len(res["landscape"]["tracks"]), 2)

        # Reject invalid multi-proposal states (both selected or missing rejection reason)
        bad = deepcopy(res)
        bad["proposals"][1]["selected"] = True
        with self.assertRaises(ValueError):
            vc.check_conception(bad, 2, REFS, FIGS)

        bad_reason = deepcopy(res)
        bad_reason["proposals"][1]["whyChosenOrRejected"] = "不好"
        with self.assertRaises(ValueError):
            vc.check_conception(bad_reason, 2, REFS, FIGS)

        # Reject plate_dissection on a step whose own parts_outline figures list is empty even when global FIGS is non-empty
        bad_plate_reply = deepcopy(conception_reply)
        bad_plate_reply["exhibitBlueprints"][1]["kind"] = "plate_dissection"

        class MockPlateMismatchRun:
            def ask(self, name, instruction, data, schema, validate):
                validate(bad_plate_reply)
                return bad_plate_reply

        with self.assertRaisesRegex(ValueError, "plate_dissection"):
            vc.conceive_visual_system(
                MockPlateMismatchRun(),
                {"title": "版式流变研究"},
                [
                    {"title": "初刻", "figures": ["f-plate-01"]},
                    {"title": "重校", "figures": []},
                ],
                REFS,
                FIGS,
            )

        # Assets check
        valid_assets = [
            {
                "id": "ill-01",
                "assetName": "margin-schematic.png",
                "caption": "栏位示意插图（AI 生成）",
                "provenance": "generated-illustration",
                "notPrimaryEvidence": True,
                "promptSummary": "展示双栏排印结构",
                "refs": ["r-folio-01"],
            }
        ]
        vc.check_assets(valid_assets, REFS)

        bad_asset = deepcopy(valid_assets)
        bad_asset[0]["notPrimaryEvidence"] = False
        with self.assertRaises(ValueError):
            vc.check_assets(bad_asset, REFS)


class VisualAuditTests(TestCase):
    def test_render_preview_html_all_modes_and_state_switching(self):
        for topo in vc.LANDSCAPE_TOPOLOGIES:
            with self.subTest(landscape=topo):
                html_0 = va.render_preview_html(
                    _sample_landscape(topo),
                    palette=PALETTE_A,
                    figures_data_uris={"f-plate-01": TINY_PNG_URI},
                    kind="landscape",
                    state_index=0,
                )
                self.assertIn("<!doctype html>", html_0.lower())
                self.assertIn(PALETTE_A["accent"], html_0)
                if topo == "custom_sandbox":
                    html_1 = va.render_preview_html(
                        _sample_landscape(topo),
                        palette=PALETTE_A,
                        figures_data_uris={"f-plate-01": TINY_PNG_URI},
                        kind="landscape",
                        state_index=1,
                    )
                    self.assertNotEqual(html_0, html_1)
                    self.assertIn("allow-scripts", html_0)

        exhibits = _all_sample_exhibits()
        fig_map = {
            "f-plate-01": {"dataUri": TINY_PNG_URI, "box": [0.1, 0.1, 0.8, 0.8], "caption": "标本图版"},
        }
        for kind, ex in exhibits.items():
            with self.subTest(exhibit=kind):
                h0 = va.render_preview_html(ex, palette=PALETTE_A, figures_data_uris=fig_map, kind="exhibit", state_index=0)
                h1 = va.render_preview_html(ex, palette=PALETTE_A, figures_data_uris=fig_map, kind="exhibit", state_index=1)
                self.assertIn(ex["epistemicNote"], h0)
                if kind in ("negative_space_plate", "assemblage_swap", "counterfactual_stage", "spatial_constellation", "custom_sandbox", "plate_dissection", "stratigraphy_layers", "concept_drift"):
                    self.assertNotEqual(h0, h1)

        # Inline placeholder substitution for {{id}}, 【id】, [id], and placeholder text in negative_space_plate
        inline_ex = deepcopy(exhibits["negative_space_plate"])
        inline_ex["data"]["lines"] = [
            {
                "id": "ln1",
                "text": "首句有{{g1}}，次句有【g2】，末句见[g3]。",
                "gaps": [
                    {"id": "g1", "placeholder": "缺词甲", "reveal": "补词甲", "epistemicKind": "note", "ref": "r-note-01", "note": "甲注"},
                    {"id": "g2", "placeholder": "缺词乙", "reveal": "补词乙", "epistemicKind": "source", "ref": "r-folio-01", "note": "乙注"},
                    {"id": "g3", "placeholder": "缺词丙", "reveal": "补词丙", "epistemicKind": "editor", "ref": "r-folio-02", "note": "丙注"},
                ],
            }
        ]
        inline_ex["data"]["states"] = [
            {"id": "s0", "label": "全隐", "revealedGapIds": [], "caption": "仅占位"},
            {"id": "s1", "label": "全显", "revealedGapIds": ["g1", "g2", "g3"], "caption": "展开全注"},
        ]
        ih0 = va.render_preview_html(inline_ex, palette=PALETTE_A, kind="exhibit", state_index=0)
        ih1 = va.render_preview_html(inline_ex, palette=PALETTE_A, kind="exhibit", state_index=1)
        for raw_marker in ("{{g1}}", "【g2】", "[g3]"):
            self.assertNotIn(raw_marker, ih0)
            self.assertNotIn(raw_marker, ih1)
        self.assertIn("缺词甲", ih0)
        self.assertIn("补词甲", ih1)
        self.assertNotIn('<div class="ns-gaps">', ih0)

        # void_stage places transparent SVG above quiet void-zone backdrop
        void_html = va.render_preview_html(_sample_landscape("void_stage"), palette=PALETTE_A, kind="landscape")
        self.assertIn(".void-zone{position:absolute;", void_html)
        self.assertIn("z-index:1;", void_html)
        self.assertIn("z-index:2;", void_html)
        self.assertIn('fill="none" stroke="none"', void_html)
        self.assertIn("void-legend-grid", void_html)

    def test_capture_screenshots_mocked_and_missing_chrome_fallback(self):
        html_doc = va.render_preview_html(_sample_landscape("constellation"), palette=PALETTE_A, kind="landscape")
        specs = [{"id": "land-0", "label": "星图", "kind": "landscape", "stateIndex": 0, "html": html_doc}]

        # Graceful fallback when Chrome path is missing
        with TemporaryDirectory() as tmp:
            shots = va.capture_screenshots(specs, tmp, chrome_path="/nonexistent/google-chrome")
            self.assertEqual(len(shots), 1)
            self.assertEqual(shots[0]["method"], "geometry")
            self.assertFalse(shots[0]["ok"])
            self.assertEqual(shots[0]["pngPath"], "")
            self.assertTrue(Path(shots[0]["htmlPath"]).is_file())

        # Mocked subprocess verifying exact Chrome flags
        with TemporaryDirectory() as tmp:
            fake_chrome = Path(tmp) / "fake-chrome"
            fake_chrome.write_text("#!/bin/sh\n", encoding="utf-8")
            seen_cmds = []

            def fake_run(cmd, **kwargs):
                seen_cmds.append(cmd)
                for arg in cmd:
                    if arg.startswith("--screenshot="):
                        Path(arg.split("=", 1)[1]).write_bytes(TINY_PNG)
                return type("Proc", (), {"returncode": 0, "stdout": "", "stderr": ""})()

            with patch.object(va.subprocess, "run", side_effect=fake_run):
                shots = va.capture_screenshots(specs, tmp, chrome_path=str(fake_chrome))

            self.assertTrue(shots[0]["ok"])
            self.assertEqual(shots[0]["method"], "chrome")
            self.assertIn("--headless=new", seen_cmds[0])
            self.assertIn("--window-size=1280,820", seen_cmds[0])
            self.assertIn("--virtual-time-budget=2500", seen_cmds[0])

    def test_real_chrome_smoke_when_installed(self):
        chrome = va._detect_chrome("")
        if not chrome:
            self.skipTest("Google Chrome not installed on this host")

        ex = _all_sample_exhibits()["custom_sandbox"]
        h0 = va.render_preview_html(ex, palette=PALETTE_A, kind="exhibit", state_index=0)
        h1 = va.render_preview_html(ex, palette=PALETTE_A, kind="exhibit", state_index=1)
        with TemporaryDirectory() as tmp:
            shots = va.capture_screenshots(
                [
                    {"id": "sb-s0", "label": "状态0", "kind": "custom_sandbox", "stateIndex": 0, "html": h0},
                    {"id": "sb-s1", "label": "状态1", "kind": "custom_sandbox", "stateIndex": 1, "html": h1},
                ],
                tmp,
                chrome_path=chrome,
            )
            self.assertTrue(shots[0]["ok"] and shots[1]["ok"], shots)
            b0 = Path(shots[0]["pngPath"]).read_bytes()
            b1 = Path(shots[1]["pngPath"]).read_bytes()
            self.assertTrue(b0.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertNotEqual(b0, b1)

    def test_audit_visuals_repair_loop_and_geometry_fallback(self):
        landscape = _sample_landscape("constellation")
        conception = {
            "centralRelation": "追踪栏位迁徙",
            "proposals": [
                {
                    "id": "p1",
                    "title": "张力星图",
                    "metaphor": "空间连线",
                    "topology": "constellation",
                    "palette": PALETTE_A,
                    "typography": "editorial-serif",
                    "exhibitKinds": ["negative_space_plate"],
                    "strength": "直观呈现对立",
                    "whyChosenOrRejected": "选中用于主呈现",
                    "selected": True,
                },
                {
                    "id": "p2",
                    "title": "层位剖面",
                    "metaphor": "垂直叠压",
                    "topology": "strata",
                    "palette": PALETTE_B,
                    "typography": "archival-plate",
                    "exhibitKinds": ["stratigraphy_layers"],
                    "strength": "分层清楚",
                    "whyChosenOrRejected": "弱化横向跨版对照，不如星图直观。",
                    "selected": False,
                },
            ],
            "palette": PALETTE_A,
            "typography": "editorial-serif",
            "landscape": landscape,
            "exhibitBlueprints": [
                {"partIndex": 1, "kind": "negative_space_plate", "focus": "残叶", "designPrompt": "对照"},
                {"partIndex": 2, "kind": "aligned_timelines", "focus": "两版对比", "designPrompt": "并轨"},
            ],
        }
        all_ex = _all_sample_exhibits()
        exhibits = [all_ex["negative_space_plate"], all_ex["aligned_timelines"]]

        # Missing Chrome fallback
        with TemporaryDirectory() as tmp:
            out_c, out_e, info = va.audit_visuals(
                None,
                conception,
                exhibits,
                out_dir=tmp,
                chrome_path="/nonexistent/chrome",
                allowed_refs=REFS,
                allowed_figures=FIGS,
            )
            self.assertEqual(info["method"], "geometry")
            self.assertEqual(info["verdict"], "pass")
            self.assertEqual(len(out_e), 2)

        # Chrome revise -> pass repair loop with mocked Chrome and mocked run
        with TemporaryDirectory() as tmp:
            fake_chrome = Path(tmp) / "chrome"
            fake_chrome.write_text("#!/bin/sh\n", encoding="utf-8")

            def fake_subproc(cmd, **kwargs):
                for arg in cmd:
                    if arg.startswith("--screenshot="):
                        Path(arg.split("=", 1)[1]).write_bytes(TINY_PNG)
                return type("Proc", (), {"returncode": 0, "stdout": "", "stderr": ""})()

            audit_calls = []
            audit_packets = []

            class MockAuditRun:
                def ask(self, name, instruction, data, schema, validate, plates=(), **kwargs):
                    audit_calls.append(list(plates))
                    audit_packets.append(json.loads(data))
                    if len(audit_calls) == 1:
                        reply = {
                            "verdict": "revise",
                            "note": "微调图注边界说明与副标题",
                            "checks": {
                                "focalClarity": "重心明确",
                                "overlapClipping": "无遮挡",
                                "whitespaceRhythm": "留白充足",
                                "stateTransition": "两态区别清楚",
                                "epistemicBoundary": "须加强二级补字提示",
                            },
                            "repairs": [
                                {
                                    "target": "exhibit",
                                    "partIndex": 1,
                                    "reason": "增强边界提示",
                                    "patchJson": json.dumps(
                                        {"epistemicNote": "空白代表原文缺损；补字为校勘推拟，非一手原话。"},
                                        ensure_ascii=False,
                                    ),
                                }
                            ],
                        }
                    else:
                        reply = {
                            "verdict": "pass",
                            "note": "修订后五项均通过",
                            "checks": {
                                "focalClarity": "清楚",
                                "overlapClipping": "无",
                                "whitespaceRhythm": "平衡",
                                "stateTransition": "明显",
                                "epistemicBoundary": "清晰",
                            },
                            "repairs": [],
                        }
                    vc.check_shape(reply, schema)
                    validate(reply)
                    return reply

            with patch.object(va.subprocess, "run", side_effect=fake_subproc):
                out_c, out_e, info = va.audit_visuals(
                    MockAuditRun(),
                    conception,
                    exhibits,
                    out_dir=tmp,
                    max_rounds=2,
                    chrome_path=str(fake_chrome),
                    allowed_refs=REFS,
                    allowed_figures=FIGS,
                )

            self.assertEqual(info["method"], "chrome")
            self.assertEqual(info["verdict"], "pass")
            self.assertEqual(len(info["rounds"]), 2)
            self.assertTrue(all(len(p) >= 2 for p in audit_calls))
            self.assertIn("dataShape", audit_packets[0]["exhibits"][0])
            self.assertIn("1440×1040", va.AUDIT_GUIDE)
            self.assertIn("非一手原话", out_e[0]["epistemicNote"])

    def test_runner_and_runtime_config_integration(self):
        # Verify runner.check_shape validates all our schemas consistently
        runner.check_shape(PALETTE_A, vc.PALETTE)
        runner.check_shape("editorial-serif", vc.TYPOGRAPHY)
        ex = _all_sample_exhibits()["aligned_timelines"]
        runner.check_shape(ex, vc.EXHIBIT)
        vc.check_shape(ex, vc.EXHIBIT)

        # Verify _call_run(None, ...) delegates cleanly to runner.ask_json
        seen_tiers = []

        def fake_ask_json(prompt, schema, **kwargs):
            seen_tiers.append(kwargs.get("tier"))
            ans = {
                "kind": "aligned_timelines",
                "title": ex["title"],
                "instruction": ex["instruction"],
                "epistemicNote": ex["epistemicNote"],
                "payloadJson": json.dumps(ex["data"], ensure_ascii=False),
            }
            runner.check_shape(ans, schema)
            kwargs["validate"](ans)
            return ans, {"ok": True}

        with patch.object(runner, "ask_json", side_effect=fake_ask_json):
            built = vc.build_exhibit(
                None,
                {"summary": "两版对比"},
                {"partIndex": 1, "kind": "aligned_timelines", "focus": "对齐", "designPrompt": "两轨"},
                REFS,
                FIGS,
                tier="fast",
            )
        self.assertEqual(seen_tiers, ["fast"])
        self.assertEqual(built["data"]["tracks"][0]["id"], "ed1")

        # Verify _detect_chrome delegates cleanly to config.runtime_config()
        with patch.object(config, "runtime_config", return_value={"chrome": ""}), patch.object(
            va.shutil, "which", return_value=None
        ), patch.object(va.Path, "is_file", return_value=False):
            self.assertEqual(va._detect_chrome(""), "")


if __name__ == "__main__":
    main()
