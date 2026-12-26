#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import sys

from engine import catalog, config
from engine.catalog import Archive, archive_dirs

VERSION = "26.1226.1"
CLI_DESCRIPTION = (
    "Locus: a zero-model research kernel. Fetch from reading archives and paged originals, verify\n"
    "citations against the page, export a reading copy, and archive drafts with their evidence."
)


def out(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main():
    cmd = argparse.ArgumentParser(description=CLI_DESCRIPTION)
    cmd.add_argument("--version", action="version", version=f"Locus v{VERSION}")
    cmd.add_argument("--project", action="append", default=[], help="附加研究项目目录（可多次指定）")
    cmd.add_argument("--readings", action="append", default=[], help="附加精读档案父目录（可多次指定）")
    cmd.add_argument("--sources", action="append", default=[], help="附加原件目录（可多次指定）")
    group = cmd.add_subparsers(dest="action", required=True)
    group.add_parser("projects", help="查看当前接入的研究项目、精读目录与原件目录")
    link_cmd = group.add_parser("link", help="接入外部研究项目目录（写入本机 locus.local.json）")
    link_cmd.add_argument("project_dir", help="研究项目根目录路径")
    link_cmd.add_argument("--init-manifest", action="store_true", help="若项目内缺少 .locus.json 则自动创建")
    group.add_parser("scan", help="列出挂载的精读档案、版本和阅读范围")
    group.add_parser("k-index", help="内核：列出精读档案与未精读的分页原件（source-only），不调用模型")
    kr = group.add_parser("k-read", help="内核：按引用、页、节或检索词取材，不调用模型")
    kr.add_argument("work")
    kr.add_argument("--ref")
    kr.add_argument("--page", type=int, help="PDF 页序")
    kr.add_argument("--printed", type=int, help="印刷页码（仅原件，按推断的页码偏移换算）")
    kr.add_argument("--section")
    kr.add_argument("--query")
    kr.add_argument("--context", type=int, default=0, help="前后各带几页")
    kr.add_argument("--limit", type=int, default=20)
    kr.add_argument("--image", action="store_true", help="渲染该页图，返回本地路径")
    kr.add_argument("--raw", action="store_true", help="原件按内容流顺序抽取（双栏排版串栏时换用）")
    kv = group.add_parser("k-verify", help="内核：核验带〔work:ref〕标记的 Markdown 草稿（定位、逐字；支持度不做机械判断）")
    kv.add_argument("draft", help="草稿路径，或 - 读标准输入")
    kv.add_argument("--mask", action="append", default=[], help="撤证：列出依赖这条依据的句子（可多次）")
    kv.add_argument("--brief", action="store_true", help="只输出摘要和有问题的句子")
    kv.add_argument("--packet", action="store_true", help="输出给无工具复核会话用的 Markdown 复核包（句子+所引原文）")
    ks = group.add_parser("k-save", help="内核：原子归档草稿、证据快照与核验报告；--check 查已存稿是否失效")
    ks.add_argument("target", help="草稿路径（保存）或已存目录（配 --check）")
    ks.add_argument("--name", help="保存名（字母数字）")
    ks.add_argument("--host", help="自报宿主模型名，仅作元数据")
    ks.add_argument("--check", action="store_true")
    ks.add_argument("--waiver", help="未过 unslop 门槛仍要保存时，写明理由（至少 4 个字，随稿存档）")
    ks.add_argument("--reading", help="一并存档的阅读版；必须是 k-export 从这份核证稿导出的。草稿名为 70-核证版.md 且同目录有 71-阅读版.md 时自动带上")
    ks.add_argument("--before", help="unslop 改写之前的稿子，随稿存档，便于核对改写")
    kd = group.add_parser("k-diff", help="内核：对照底本列出改写可能改了意思的地方（风险清单，不判错）")
    kd.add_argument("old", help="底本或改写前的稿子")
    kd.add_argument("new", help="改写后的稿子")
    kd.add_argument("--retired", action="append", default=[], help="已撤说法，新稿出现即列为高风险（可多次）")
    kd.add_argument("--high", action="store_true", help="只列高风险项")
    ke = group.add_parser("k-export", help="内核：核证稿导出阅读版，一遍顺序编尾注，另存尾注到原句的映射")
    ke.add_argument("draft", help="带〔work:ref〕的核证稿")
    ke.add_argument("--out", required=True, help="阅读版输出路径")
    ke.add_argument("--html", help="同时导出可离线阅读的单文件 HTML（需本机 Pandoc）")
    ke.add_argument("--map", help="尾注映射 JSON 路径（默认与阅读版同名，后缀 .notes.json）")
    kc = group.add_parser("k-run", help="内核：检查一次多阶段运行目录是否齐全、各阶段是否过了门槛（不调用模型）")
    kc.add_argument("op", choices=("check",))
    kc.add_argument("dir", help="运行目录")
    kc.add_argument("--require", choices=("progress", "edition", "workflow"), default="progress",
                    help="仅查现有阶段、核对完整图文版，或检查重档全流程")
    ku = group.add_parser("k-unslop", help="内核：呈现前的硬门槛，机械检查 AI 写作痕迹（unslop 规则），不调用模型")
    ku.add_argument("draft", help="草稿路径，或 - 读标准输入")
    args = cmd.parse_args()
    config.configure(projects=args.project, readings=args.readings, sources=args.sources)
    if args.action == "projects":
        out(config.project_status(catalog.HOME))
    elif args.action == "link":
        out(config.register_project(args.project_dir, catalog.HOME, init_manifest=args.init_manifest))
    elif args.action == "scan":
        out([Archive(path).descriptor() for path in archive_dirs().values()])
    else:
        from engine import kernel
        if args.action == "k-unslop":
            from engine import unslop
            text = sys.stdin.read() if args.draft == "-" else Path(args.draft).read_text(encoding="utf-8")
            res = unslop.check(text)
            out(res)
            if not res["ok"]:
                raise SystemExit(1)
        elif args.action == "k-run":
            from engine import krun
            res = krun.check(args.dir, require=args.require)
            out(res)
            if not res["ok"]:
                raise SystemExit(1)
        elif args.action == "k-diff":
            from engine import kdiff
            res = kdiff.diff(Path(args.old).read_text(encoding="utf-8"), Path(args.new).read_text(encoding="utf-8"),
                             retired=args.retired)
            if args.high:
                res["risks"] = [r for r in res["risks"] if r["level"] == "high"]
            out(res)
        elif args.action == "k-export":
            from engine import kexport
            draft = Path(args.draft)
            dest = Path(args.out)
            mp = Path(args.map) if args.map else dest.with_suffix(".notes.json")
            paths = [draft, dest, mp] + ([Path(args.html)] if args.html else [])
            if len({p.resolve() for p in paths}) != len(paths):
                raise ValueError("核证稿、阅读版、尾注映射和 HTML 须使用不同路径")
            markdown = draft.read_bytes().decode("utf-8")
            reading, notes = kexport.export(markdown)
            extra = {}
            if args.html and not notes["leftover"]:
                from engine import khtml, unslop
                report = kernel.verify(markdown)
                if not any(kernel.prose_lines(markdown)) or report["status"] == "mechanical-errors":
                    raise ValueError("HTML 导出前请先修正 k-verify 报告中的错误或空稿")
                if not all(unslop.check(t)["ok"] for t in (markdown, reading)):
                    raise ValueError("HTML 导出前核证稿和阅读版须过 k-unslop")
                page = khtml.render(reading, draft.parent, notes["notes"])
                Path(args.html).write_text(page, encoding="utf-8")
                extra["html"] = args.html
            dest.write_text(reading, encoding="utf-8")
            notes["draft"], notes["reading"] = str(draft.resolve()), str(dest.resolve())
            mp.write_text(json.dumps(notes, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            out(dict(reading=str(dest), map=str(mp), notes=len(notes["notes"]), occurrences=notes["occurrences"],
                     leftover=notes["leftover"], **extra))
            if notes["leftover"]:
                raise SystemExit(1)
        elif args.action == "k-index":
            out(kernel.index())
        elif args.action == "k-read":
            out(kernel.read(args.work, ref=args.ref, page=args.page, printed=args.printed, section=args.section,
                            query=args.query, context=args.context, limit=args.limit, image=args.image,
                            raw=args.raw))
        elif args.action == "k-verify":
            text = sys.stdin.read() if args.draft == "-" else Path(args.draft).read_text(encoding="utf-8")
            if args.packet:
                print(kernel.packet(text))
                return
            res = kernel.verify(text, mask=args.mask)
            if not any(kernel.prose_lines(text)):
                res.update(status="mechanical-errors", notice="没有可核验的正文")
            failed = res["status"] == "mechanical-errors"
            if args.brief:
                res["sentences"] = [r for r in res["sentences"] if r["issues"] or
                                    any(not q["state"].startswith("verbatim") and q["state"] != "own-wording" for q in r["quotes"])]
            out(res)
            if failed:
                raise SystemExit(1)
        elif args.check:
            out(kernel.check_saved(args.target))
        else:
            if not args.name:
                raise SystemExit("k-save 需要 --name")
            reading = args.reading
            target = Path(args.target)
            if not reading and target.name == "70-核证版.md" and (target.parent / "71-阅读版.md").is_file():
                reading = target.parent / "71-阅读版.md"
            out(kernel.save(target.read_bytes(), args.name, host=args.host, waiver=args.waiver, reading=reading,
                            before=Path(args.before).read_bytes() if args.before else None))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"未完成：{exc}")
