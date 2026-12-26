# Locus

Locus 是一个不内置模型的研读内核。它从精读档案和没做过精读的分页 PDF 里取材，按页核对引文，把成稿连同证据快照存档。写作、审稿和改写由你自己的 agent 完成。只用 Python 标准库；`k-read --image` 渲染页图时用本机的 Poppler（`pdftoppm`）。

## 写一篇句句可查回原页的文章

```sh
python3 locus.py link <研究项目目录>      # 一次性挂载，写入本机 locus.local.json
python3 locus.py k-index                  # 列出精读档案和未精读的 PDF
python3 locus.py k-read <work> --page 3   # 取材
python3 locus.py k-verify 草稿.md --brief # 核对地址与逐字引文
python3 locus.py k-diff 底本.md 新稿.md   # 改写后列出可能改了意思的地方
python3 locus.py k-unslop 草稿.md         # 呈现前的文风门槛
python3 locus.py k-export 核证稿.md --out 阅读版.md
python3 locus.py k-run check 运行目录/      # 多阶段运行是否齐全、各阶段是否过了门槛
python3 locus.py k-save 核证稿.md --name 案例名
```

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

## 测试

```sh
python3 -m unittest discover -s tests -p "test_*.py"
```
