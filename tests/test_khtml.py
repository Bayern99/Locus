from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, mock, skipUnless

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import kernel, kexport, khtml


class LocatorTest(TestCase):
    def test_archive_note_shows_its_layer_and_keeps_original_address(self):
        with mock.patch.object(kernel, "work_titles", return_value={"work": "《例》"}), \
                mock.patch.object(kernel, "resolve", return_value=dict(ok=True, layer="reader", locator="精读 L9–9")):
            reading, mapping = kexport.export("一种解释。〔work:n123〕")
        self.assertIn("《例》，读者判断 精读 L9。", reading)
        self.assertEqual(mapping["notes"][0]["occurrences"][0]["marker"], "〔work:n123〕")


@skipUnless(shutil.which("pandoc"), "HTML export needs Pandoc")
class HtmlTest(TestCase):
    def test_reading_link_must_reach_retained_argument(self):
        md = "# 河水\n\n看[水尺](#换尺以后)。\n\n## 详读\n\n## 换尺以后\n\n零点上移。"
        page = khtml.render(md, ".")
        self.assertIn('href="#doc-换尺以后"', page)
        self.assertIn('id="doc-换尺以后"', page)
        self.assertIn("零点上移。", page)
        with self.assertRaisesRegex(ValueError, "详读位置"):
            khtml.render(md.replace("## 换尺以后", "## 改了标题"), ".")

    def test_grouped_note_retains_both_sentences_without_exposing_markup_or_paths(self):
        reading, mapping = kexport.export("甲 <b>。〔work:s1〕乙。〔work:s1〕", titles={"work": "《书》"})
        page = khtml.render(reading, ".", mapping["notes"])
        self.assertIn('<template id="group-1">', page)
        self.assertIn("<li>甲 &lt;b&gt;。</li><li>乙。</li>", page)
        self.assertNotIn("work:s1", page)

    def test_local_figure_footnote_and_code_survive_without_executable_markup(self):
        with TemporaryDirectory() as d:
            (Path(d) / "图 1.png").write_bytes(b"example")
            reading, _ = kexport.export("# 测试\n\n甲。〔book:s1〕\n\n![看刻度](图%201.png)\n\n"
                                        "<script>bad()</script>\n\n[链接](javascript:bad)\n\n"
                                        "```\n![示例](missing.png)\n```", titles={"book": "《书》"})
            page = khtml.render(reading, d)
        self.assertIn("data:image/png;base64,ZXhhbXBsZQ==", page)
        self.assertIn("看刻度", page)
        self.assertIn('href="#doc-fn1"', page)
        self.assertIn('id="doc-fn1"', page)
        self.assertIn("《书》", page)
        self.assertIn("missing.png", page)
        self.assertNotIn("<script>bad()", page)
        self.assertNotIn("javascript:bad", page)

    def test_no_remote_missing_or_out_of_scope_images(self):
        with TemporaryDirectory() as d:
            root = Path(d) / "draft"
            root.mkdir()
            outside = Path(d) / "other.png"
            outside.write_bytes(b"private")
            (root / "link.png").symlink_to(outside)
            for src in ("https://example.org/x.png", "missing.png", "../other.png", "link.png", str(outside)):
                with self.subTest(src=src), self.assertRaises(ValueError):
                    khtml.render(f"![图]({src})", root)
