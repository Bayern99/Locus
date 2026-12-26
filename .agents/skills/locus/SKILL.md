---
name: locus
description: Locus 的入口。用零模型内核从精读档案或分页 PDF 取材、按页核验引文、导出阅读版、连同证据存档；需要时派多个子代理把一个题目做成外行可读的成品。适用于查原文与出处核证、写句句可查回原页的研究文章。
---

在 `/Users/dmus/Documents/Locus` 运行 `python3 locus.py`。Locus 本身不调用模型。

- 取材、写作、核验、导出阅读版、存档：读 [locus-kernel](../locus-kernel/SKILL.md)。
- 派多个子代理做成品（摸底、破题与对照、样张、底本、盲算复核、叙事、语义核对、润色）：读 [locus-workflow](../locus-workflow/SKILL.md)。
- 挂载外部项目：`python3 locus.py link <项目目录>`，或在命令前加 `--project`、`--readings`、`--sources`。`python3 locus.py projects` 和 `python3 locus.py scan` 查看挂载结果。
