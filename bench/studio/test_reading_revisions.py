"""Offline boundary checks on existing editions. No publication or model calls."""

from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import composition as c, lenses, notebook, research


class Revisions(TestCase):
    def setUp(self):
        self.run = c.Run("luchai")
        self.book = self.run.book
        self.original = c.open_edition("luchai", "cca2bf3301de6cd83b1bbbaaec12368ef4e7a430")
        self.desk = research.Desk(self.run, self.original)
        self.content = self.original["content"]
        self.ref = self.content["parts"][0]["quotation"]["ref"]
        self.lens = lenses.available(self.book.f, self.original)[0]
        self.issue = next(k for k, x in self.desk.entries.items() if x["kind"] == "精读问题")
        self.inquiry = dict(
            question="人语可以定位吗",
            observation="图只画光的落处",
            visualReview="captions",
            entries=[self.desk.note(self.issue)],
            readings=[
                dict(
                    text="有光",
                    objection="声源未知",
                    refs=[self.ref],
                    readRefs=[self.ref],
                    readFigures=[],
                    imagePages=[],
                    purpose="重读末句",
                )
            ],
        )

    def test_figure_and_suspended_reason_have_local_scope(self):
        rule = self.content["parts"][0]["graph"]["rules"][0]["id"]
        request = dict(question="这个推法暂停以后呢")
        self.desk.focus(request, self.original, True, {"1": [rule]}, "", None, "")
        self.assertEqual(set(request["suspended"][0]["off"]), {rule})
        with self.assertRaisesRegex(ValueError, "所选图"):
            self.desk.focus(request, self.original, True, {}, "other-work-figure", None, "")

        def proposed(name, guide, body, schema, validate):
            validate(
                dict(
                    mode="rebuild",
                    question="能否保持",
                    title="旧说",
                    reason="候选",
                    steps=[dict(fromReading="V1", part=1, reason="沿用", write=[])],
                )
            )

        with patch.object(self.run, "ask", proposed), self.assertRaisesRegex(ValueError, "已暂停"):
            self.desk.revise(self.content, request, "", self.inquiry)

    def test_question_progress_and_comparison_survive_without_becoming_public(self):
        alias = self.desk.R[self.ref]
        portrait = deepcopy(self.lens)
        cited = {r for part in self.content["parts"] for r in c.scene_refs(part)}
        new_material = {ref for item in lenses.rows(portrait) for ref in item["refs"]} - cited
        memo = self.inquiry["readings"][0]
        memo["refs"].extend(new_material)
        memo["readRefs"].extend(new_material)
        for m in portrait["movements"]:
            m["visual"].setdefault("stage", dict(title="", marks=[], states=[]))
        for obj in lenses.rows(portrait):
            obj["refs"] = [self.desk.R[k] for k in obj["refs"]]
        node = self.content["parts"][0]["graph"]["root"]
        place = dict(part=1, claim=node)
        finding = dict(
            title="回读",
            text="方位仍未给出",
            kind="表达",
            relation="维持",
            alignment="同一判断",
            refs=[alias],
            current=[place],
            previous=[dict(place, edition="V1")],
        )
        report = dict(
            lens=portrait,
            summary="仍有分歧",
            findings=[finding],
            issues=[
                dict(
                    entry=self.issue,
                    question="声源在哪里",
                    resolution="原句没有定位",
                    remaining="另一种画法",
                    status="部分推进",
                    refs=[alias],
                )
            ],
        )

        def reply(name, guide, body, schema, validate, **kwargs):
            if schema is research.REPORT:
                bad = deepcopy(report)
                bad["findings"][0]["previous"][0]["claim"] = "foreign"
                with self.assertRaisesRegex(ValueError, "判断"):
                    validate(bad)
                a = report
            else:
                self.assertIs(schema, research.AUDIT)
                a = dict(verdict="pass", note="offline fixture")
            c.check_shape(a, schema)
            validate(a)
            return a

        with patch.object(self.run, "ask", reply), patch.object(research, "preview", return_value=[]):
            new, _ = self.desk.compare(deepcopy(self.content), None, self.inquiry, [], "沿用")
        new["from"] = {"whole": True, "edition": self.original["id"]}
        c.check_edition(new, self.book.f)
        row = dict(id="a" * 40, content=new, digest=c.digest(new))
        index = notebook.build(self.book.f, row)
        entry = next(x for x in index["entries"] if x["id"] == self.issue)
        self.assertTrue(entry["progress"])
        result = notebook.compare(self.book.f, self.original, row)
        self.assertEqual(result["readings"][0]["findings"][0]["previous"][0]["edition"], self.original["id"])
        self.assertFalse(any(r["id"] == row["id"] for r in notebook.build(self.book.f)["versions"]))
        self.assertNotIn("research", self.content)

    def test_no_unrelated_material_or_invented_endpoint(self):
        for wrong in ("source", "endpoint"):
            lens = deepcopy(self.lens)
            if wrong == "source":
                lens["movements"][0]["paragraphs"][0]["refs"] = ["alien"]
            else:
                state = next(
                    m["visual"]["stage"]["states"][0]
                    for m in lens["movements"]
                    if m["visual"].get("stage", {}).get("states")
                )
                state["links"].append({"from": "no-such-speaker", "to": "light", "label": "亲历"})
            with self.assertRaises(ValueError):
                lenses.check(lens, self.book.f["references"], self.book.f["figures"], self.content["art"])


if __name__ == "__main__":
    main()
