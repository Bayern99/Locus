---
name: locus
description: Locus 的入口。用内核从精读档案或分页 PDF 取材、核验、存档；派子代理把题目做成外行可读的成品；维护已发布专题、推理研读和图读。适用于查原文与出处核证、写有出处的研究文章、修订专题和陶寺测试。
---

在 `/Users/dmus/Documents/Locus` 运行 `python3 locus.py`。Locus 本身不调用模型。

- 取材、写作、核验、导出阅读版、存档：读 [locus-kernel](../locus-kernel/SKILL.md)。
- 派多个子代理做成品（摸底、破题与对照、样张、底本、盲算复核、叙事、语义核对、润色）：读 [locus-workflow](../locus-workflow/SKILL.md)。
- 挂载外部项目：`python3 locus.py link <项目目录>`，或在命令前加 `--project`、`--readings`、`--sources`。`python3 locus.py projects` 和 `python3 locus.py scan` 查看挂载结果。

## 冻结的旧功能

下面这些还能用，但不再扩展。用法见 [README.md](../../../README.md)、[docs/主动研读.md](../../../docs/主动研读.md) 和 [docs/统合与修订.md](../../../docs/统合与修订.md)。

- 专题修订：`init`、`add`、`match`、`review`、`focus`、`propose --prepare`、`supply`、`accept`、`check`、`impact`、`build`、`lookup`、`topics`。不带 `--prepare` 的 `propose` 会调用模型。
- 推理研读：`inquiries`、`inspect-reading`、`publish-reading`，网页 `/inquiry`。`develop --generate` 会调用模型。
- 图读：`atlas-check`，网页 `/atlas`。图读里生成推理和图的接口会调用模型。
- 陶寺测试：`/?study=1`，规程见 [study/PROTOCOL.md](../../../study/PROTOCOL.md)。

v2 Studio（`compose`、`concept`、`probe`、`resonance`、`/studio`）已退役，代码和成稿留在 Git 标签 `v2-final`。浏览器里的旧个人记录可在 `python3 locus.py launch` 后打开 `/export` 导出。
