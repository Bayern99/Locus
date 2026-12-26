# Locus

Locus 是一个不内置模型的研读内核。它从精读档案和没做过精读的分页 PDF 里取材，按页核对引文，把成稿连同证据快照存档。写作、审稿和改写由你自己的 agent 完成。只用 Python 标准库；`k-read --image` 渲染页图时用本机的 Poppler（`pdftoppm`）。

## 精读一本书

需要跨章节追踪一个问题时，用 [locus-deep-reading](.agents/skills/locus-deep-reading/SKILL.md)。新书每个版本留一份可连读的 `notes.md`，和原文转写 `source.md`、续读记录 `checkpoint.json` 放在一起。仍可用 `k-read <work> --section <id>` 单独取一节。旧分节档案可直接续用。只查一页时可以跳过精读。

## 写一篇句句可查回原页的文章

```sh
python3 locus.py link <研究项目目录>      # 一次性挂载，写入本机 locus.local.json
python3 locus.py k-index                  # 列出精读档案和未精读的 PDF
python3 locus.py k-read <work> --page 3   # 取材
python3 locus.py k-verify 草稿.md --brief # 核对地址与逐字引文
python3 locus.py k-diff 底本.md 新稿.md   # 改写后列出可能改了意思的地方
python3 locus.py k-unslop 草稿.md         # 呈现前的文风门槛
python3 locus.py k-export 核证稿.md --out 阅读版.md --html index.html
python3 locus.py k-run check 运行目录/ --require edition   # 重做并比对图文版
python3 locus.py k-save 核证稿.md --name 案例名
```

`--html` 选项需要本机 Pandoc。文章连续排版。长文先把问题和推理讲完整，再用单独一行 `## 详读` 引出完整论证。读者点正文里的链接就能去看相应段落，读完可回到原处。短文直接连读。

把图放在核证稿目录内，用相对路径写成独立一段，例如 `![水尺零点的位置](figures/水尺.png)`。HTML 内含图片，双击即可离线阅读、放大图片和就地查注。改稿或换图后重新导出。省略 `--html` 仍可只导出 Markdown 和尾注映射。

命令细节见 [.agents/skills/locus-kernel/SKILL.md](.agents/skills/locus-kernel/SKILL.md)。派多个子代理把一个题目做成外行可读的成品，按 [.agents/skills/locus-workflow/SKILL.md](.agents/skills/locus-workflow/SKILL.md) 走。

## 材料放在哪里

仓库里只有内核、Skill 和测试。原书、原文页、精读档案和成稿都留在各自的研究项目里，由 Locus 挂载读取：

| 内容 | 位置 |
| --- | --- |
| 内核、Skill、测试 | 本仓库，纳入 Git |
| 挂载配置 | `locus.local.json`（本机，不进 Git） |
| 存档的成稿与证据快照 | `palace/personal/saves/`（本机，不进 Git） |
| 页图和检索缓存 | `.cache/`（本机，可重建） |
| 原书 PDF/EPUB、`deep-reading/` 精读档案 | 外部研究项目，经 `link`、`.locus.json`、`--project` / `--readings` / `--sources` 或 `LOCUS_PROJECT` / `LOCUS_READINGS` / `LOCUS_SOURCES` 挂载 |

引擎不会自动扫描父目录。`python3 locus.py projects` 查看当前挂载了什么。

## 版本

版本号按发布日期编：`vYY.MMDD.R`。`python3 locus.py --version` 查看当前版本，改了什么见 [CHANGELOG.md](CHANGELOG.md)。

## 交付和复验

`k-run check` 默认只查已有阶段。图文版验收用 `--require edition`，核证稿、阅读版、尾注映射与 HTML 在同一目录，按 [locus-kernel](.agents/skills/locus-kernel/SKILL.md) 命名。重档交付用 `--require workflow`，另查各阶段材料、复核所引依据、语义核对行号以及两次实际差异。旧的 `61-diff.json` 若缺两稿指纹，须用当前底本、叙事稿重新运行 `k-diff`。回执里的 `reviewLines` 是需要复查数字的正文行号。重档要求逐项记录。审稿是否独立、解释是否成立，还要看原页和审稿记录。

已经在本机 Magpie 处理过的元素评论，可按相邻两版复验。下列命令只读取作品与评论，重新检查两个目录、版本内容、回复和解决状态，以及原位置是否新增预期文字。用评论时的窗口宽度，必要时传 `--width`。

```sh
python3 tests/eval_magpie.py 作品ID 评论线程ID 旧版目录 新版目录 --expect '预先选定的新增文字'
```

## 测试

```sh
python3 -m unittest discover -s tests -p "test_*.py"
```
