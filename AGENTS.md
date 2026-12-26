# Locus

Locus 是一个不内置模型的研读内核：从精读档案和没做过精读的分页 PDF 里取材，按页核对引文，把成稿连同证据快照存档。写作、审稿和改写都由宿主 agent 派子代理完成。入口是 `python3 locus.py`。

- 精读原书和续读档案，见 [locus-deep-reading](.agents/skills/locus-deep-reading/SKILL.md)。
- 用内核写作、核验、导出图文阅读版和存档，见 [locus-kernel](.agents/skills/locus-kernel/SKILL.md)。
- 派多个子代理把一个题目做成外行可读、句句可查回原页的成品：[.agents/skills/locus-workflow/SKILL.md](.agents/skills/locus-workflow/SKILL.md)。

## 测试管不到、必须自己守住的

- 出处分层：原文、精读笔记、作者主张、编者推论、读者判断、假想情境、背景要分开标。不把精读转述引作作者原话，没有原文就不标原文，缺少记录不等于不存在。
- 仓库里只放内核、Skill 和测试。原书、原文页、精读档案、带原文的数据和生成的成稿都留在挂载的研究项目里，不进这个仓库。
- 测试用的材料只用自己编的短文（`tests/fixtures/`），不用真实书刊的原文。
- 不主动调用模型。`codex` 只在用户点名时用。
- 任何生成稿交给用户前，先按 unslop 规则改写，再过 `k-unslop`，改完重跑 `k-verify`。

## 改代码时要知道的

- `catalog.HOME` 在运行时读取，测试会替换它，不要在导入时缓存。

## 发版

版本号用日期：`vYY.MMDD.R`，年两位、月日四位、当天第几次发布（从 1 起）。当天内部改多少次都不算，只有正式发布才占一个序号。版本号只说明哪天发的，改了什么写进 `CHANGELOG.md`。

1. 在 `main` 上，测试全过。
2. 定版本号：今天的日期；今天已有 `vYY.MMDD.N` 标签就用 N+1，没有就用 1（`git tag -l "v$(date +%y.%m%d).*"`）。
3. 改 `locus.py` 里的 `VERSION`，在 `CHANGELOG.md` 最上面加一条 `## vYY.MMDD.R`，分“新增 / 修改 / 修复 / 删除 / 迁移”写给用户看的变化，没有的类别不写。测试会核对两处一致、日期合法。
4. 提交合入 `main`，打标签 `git tag vYY.MMDD.R`，推送标签，用这一条更新日志建 GitHub Release：`gh release create vYY.MMDD.R --title vYY.MMDD.R --notes-file <这一条的内容>`。

## 交付前要过的检查

```sh
python3 -m unittest discover -s tests -p "test_*.py"
```

这些检查守住：仓库只跟踪内核、Skill 和测试；本机配置、个人记录、缓存、原件和精读档案不进 Git；引擎不自动扫描父目录；`k-save` 拒存未过 unslop 的稿子、只收 `k-export` 导出的阅读版；多阶段运行的文件和门槛由 `k-run check` 检查。
