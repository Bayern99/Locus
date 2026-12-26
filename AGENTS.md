# Locus

Locus 是一个不内置模型的研读内核：从精读档案和没做过精读的分页 PDF 里取材，按页核对引文，把成稿连同证据快照存档。写作、审稿和改写都由宿主 agent 派子代理完成。入口是 `python3 locus.py`。

- 用内核写作、核验和存档：[.agents/skills/locus-kernel/SKILL.md](.agents/skills/locus-kernel/SKILL.md)。
- 派多个子代理把一个题目做成外行可读、句句可查回原页的成品：[.agents/skills/locus-workflow/SKILL.md](.agents/skills/locus-workflow/SKILL.md)。
- 其余命令（专题修订、推理研读、图读、陶寺测试）：`python3 locus.py --help`，用法见 README。

## 测试管不到、必须自己守住的

- 出处分层：原文、精读笔记、作者主张、编者推论、读者判断、假想情境、背景要分开标。不把精读转述引作作者原话，没有原文就不标原文，缺少记录不等于不存在。
- 人测成绩只能来自真人。`study/` 与 `bench/` 里的作答、盲评和延迟重建不能由模型代填，单次工具运行不能写成人测结论。
- 不主动调用模型。`develop --generate`、不带 `--prepare` 的 `propose`、图读和推理的生成接口都会调用模型，用户明确要求才运行。`codex` 只在用户点名时用。
- 任何生成稿交给用户前，先按 unslop 规则改写，再过 `k-unslop`，改完重跑 `k-verify`。

## 改代码时要知道的

- `catalog.HOME` 在运行时读取，测试会替换它，不要在导入时缓存。
- `engine/transfer.py` 没有代码引用，但 `bench/round3/freeze.json` 封存了它的哈希，不要删。

## 交付前要过的检查

```sh
python3 -m unittest discover -s bench/studio -p "test_*.py"
python3 -m unittest discover -s bench/round3 -p "test_*.py"
python3 study/manage.py verify
```

这些检查守住：36 份锁定文件不变；`APP_ID` 与浏览器存储键前缀不变；本机配置、个人记录、缓存、原件和精读档案不进 Git；引擎不自动扫描父目录；`k-save` 拒存未过 unslop 的稿子；第三轮评测封存的代码不变。
