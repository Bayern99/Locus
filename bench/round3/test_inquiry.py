"""Meaningful publication, withdrawal and reader follow-up checks against the real materials."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HOME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOME))
from engine import inquiries as q, continuation as c
from engine.catalog import archive_dirs, read_json, hash_file, Archive, allowed_notes

HERE = HOME / "bench" / "round3"
BASE = read_json(HERE / "freeze.json")["methods"]


class InferenceTest(unittest.TestCase):
    def test_complete_versions_and_dependencies(self):
        for entry in q.catalog():
            row = q.inspect(entry["id"])
            q.validate(row["reading"])
            self.assertFalse(row["changed"])
            q.check_trial(row["reading"],row["stamp"])
        d = q.snapshot("tradition")["reading"]
        self.assertEqual(q.affected(d, ["stones"]),["listener","region","replacement"])
        d["steps"][0]["parents"] = ["listener"]
        with self.assertRaisesRegex(ValueError, "上一步"):
            q.validate(d)

    def test_edited_argument_map_invalidates_its_readings(self):
        ident = "ensemble"
        baseline = q.snapshot(ident,BASE[ident])
        slug = "social-memory-state-formation"
        dirs = archive_dirs()
        a = Archive(dirs[slug])
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"deep-reading"/slug
            dest.mkdir(parents=True)
            (Path(tmp)/"research").symlink_to(a.original().parent,target_is_directory=True)
            for f in [*allowed_notes(a).values(),a.root/"checkpoint.json"]:
                target = dest/f.relative_to(a.root)
                target.parent.mkdir(exist_ok=True)
                shutil.copy(f,target)
            dirs[slug] = dest
            with patch.object(q,"archive_dirs",return_value=dirs):
                self.assertFalse(q.inspect(ident,BASE[ident])["changed"])
                with (dest/"argument-map.md").open("a") as f:
                    f.write("\n重审配置相似的比较。")
                edit=q.inspect(ident,BASE[ident])
                self.assertEqual(edit["changed"]["similar"],"argument-map.md")
                self.assertEqual(set(edit["affected"]),{"units","selection","test"})
                self.assertEqual(edit["reading"],baseline["reading"])

    def test_only_selected_pages_support_continuations(self):
        r=q.snapshot("ensemble")
        request=dict(id="ensemble",release=r["release"],step="units",refs=["absence","similar"],
                     note="两人谈的活动范围是否一样？")
        packet=c.prepare(request)
        self.assertEqual([s["page"] for s in packet["sources"]],[210,92])
        self.assertTrue(packet["sources"][1]["corrections"])
        s=packet["sources"][0]
        a={part:"测试候选" for part in c.PARTS}
        a["basis"]=[dict(ref=s["id"],quote=s["quote"],role="比较陈设")]
        result=c.check(packet,a)
        self.assertEqual(len(result["offsets"]),1)
        a["basis"][0]["ref"]="task"
        with self.assertRaisesRegex(ValueError,"未选"):
            c.check(packet,a)
        a["basis"][0].update(ref=s["id"],quote="Newly fabricated sentence")
        with self.assertRaisesRegex(ValueError,"原句"):
            c.check(packet,a)
        with self.assertRaisesRegex(ValueError,"不同"):
            c.respond(dict(request,input=result["input"],note="新的问题",answer=a),"supply")

    def test_trial_bound_to_pretest_version(self):
        originals=set()
        for ident,v in BASE.items():
            d=q.snapshot(ident,v)["reading"]
            originals.update((s["book"],s["page"]) for s in d["sources"])
        for ident,v in BASE.items():
            row=q.snapshot(ident)
            d=row["reading"]
            trial=d["trial"]
            self.assertEqual(trial["basedOn"],v)
            for ref,s in q.all_anchors(d):
                if ref.startswith("trial/"):
                    self.assertNotIn((s["book"],s["page"]),originals)
            d["method"].append("事后补写一个步骤")
            with self.assertRaisesRegex(ValueError,"封存"):
                q.check_trial(d,row["stamp"])

    def test_integrity_and_blinded_predictions(self):
        freeze=read_json(HERE/"freeze.json")
        for name,h in freeze["cases"].items():
            self.assertEqual(hash_file(HERE/"cases"/name),h)
        for name,h in freeze["code"].items():
            self.assertEqual(hash_file(HOME/name),h)
        seal=read_json(HERE/"predictions-seal.json")
        self.assertEqual(hash_file(HERE/"allocation.json"),seal["allocation"])
        self.assertGreater(seal["utc"],freeze["utc"])
        for k,h in seal["answers"].items():
            self.assertEqual(hash_file(HERE/"predictions"/(k+".json")),h)
        revisions=read_json(HERE/"revision-seal.json")
        for k,h in revisions["answers"].items():
            self.assertEqual(hash_file(HERE/"revisions"/(k+".json")),h)


if __name__=="__main__":
    unittest.main()

