"""Offline checks for the publication boundary. No calls to a model."""

from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import composition as c, folio


class EditionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = folio.build("luchai")
        # Use a complete reviewed edition rather than a synthetic graph that mirrors the validator.
        cls.edition = c.open_edition("luchai", "cca2bf3301de6cd83b1bbbaaec12368ef4e7a430")
        cls.content = cls.edition["content"]

    def test_reject_corruption_after_review(self):
        c.check_edition(self.content, self.book)

        def fabricated_quote(a):
            a["parts"][0]["quotation"]["excerpt"] = "山顶上隐约有两名行人"

        def foreign_reference(a):
            a["parts"][0]["paragraphs"][0]["refs"] = ["not-in-this-book"]

        def circle(a):
            graph = a["parts"][0]["graph"]
            graph["rules"][0]["from"] = [graph["root"]]

        def unrelated_visual(a):
            a["art"]["frames"][0]["refs"] = ["different-scene"]

        def false_elimination(a):
            a["experiment"]["tests"][0]["excludes"].append({"id": "missing", "why": "无此情境"})

        for alter in [fabricated_quote, foreign_reference, circle, unrelated_visual, false_elimination]:
            with self.subTest(alter=alter.__name__):
                altered = deepcopy(self.content)
                alter(altered)
                with self.assertRaises(ValueError):
                    c.check_edition(altered, self.book)

    def test_archive_change_invalidates_continuation_and_transfer(self):
        method = c.borrowed_method(dict(work="luchai", edition=self.edition["id"]))
        self.assertEqual(method["tests"], self.content["experiment"]["tests"])
        with patch.object(folio, "build", return_value=dict(self.book, fingerprint="changed")):
            self.assertTrue(c.load("luchai", self.edition["id"])["stale"])
            with self.assertRaisesRegex(ValueError, "更新"):
                c.request_context(c.Run("luchai"), "可以推广吗？", self.edition["id"])
            with self.assertRaisesRegex(ValueError, "提供方法"):
                c.check_edition({**self.content, "from": {"method": method}}, self.book)

    def test_compose_from_selected_passages_never_replaces_default_on_failure(self):
        part = self.content["parts"][0]
        req = dict(
            question="拆开这两句会怎样？",
            token=self.edition["id"],
            scene=0,
            ref=part["quotation"]["ref"],
            related=[self.content["links"][0]["right"]],
            conditions="只保留第一句",
        )
        with (
            TemporaryDirectory() as tmp,
            patch.object(c, "CACHE", Path(tmp)),
            patch.object(c.generation, "run", side_effect=AssertionError),
        ):
            before = (c.destination("luchai") / "current.json").read_bytes()
            with self.assertRaises(c.PacketsNeeded) as raised:
                c.produce("luchai", **req, packets=True)
            task = Path(raised.exception.paths[0])
            packet = c.read_json(task)
            self.assertIn(req["conditions"], packet["prompt"])
            self.assertIn(req["question"], packet["prompt"])
            self.assertIn(self.book["references"][req["ref"]]["text"].splitlines()[0], packet["prompt"])
            c.save(task.with_name("answer.json"), {"steps": []})
            with self.assertRaisesRegex(ValueError, "字段"):
                c.produce("luchai", **req, packets=True)
            self.assertEqual(before, (c.destination("luchai") / "current.json").read_bytes())

    def test_review_cannot_silently_redirect_a_reference(self):
        change = dict(
            verdict="correct", edits=[dict(path="/quotation/ref", text="another-ref", reason="替换引句")]
        )
        with self.assertRaisesRegex(ValueError, "文本字段"):
            c.apply_edits(self.content["parts"][0], change)

    def test_typographical_suggestion_preserves_transcription_and_other_corrections(self):
        candidate = {"quotation": {"excerpt": "何塗之 從而出？"}, "paragraphs": [{"text": "确定无疑。"}]}
        review = {
            "verdict": "correct",
            "note": "核对转写与语气。",
            "edits": [
                {"path": "/quotation/excerpt", "text": "何塗之從而出？", "reason": "多余空格"},
                {"path": "/paragraphs/0/text", "text": "仍待核查。", "reason": "原文保留异说"},
            ],
        }
        result, log = c.apply_edits(candidate, review)
        self.assertEqual(result["quotation"], candidate["quotation"])
        self.assertEqual(result["paragraphs"][0]["text"], "仍待核查。")
        self.assertEqual(len(log["edits"]), 1)
        review["edits"][0]["text"] = "何塗之從而入？"
        with self.assertRaises(ValueError):
            c.apply_edits(candidate, review)


if __name__ == "__main__":
    main()
