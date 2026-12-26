---
name: locus
description: Locus 的入口。精读和续读原书，从精读档案或分页 PDF 取材，按页核验引文，导出 Markdown 和离线 HTML 阅读版，连同证据存档。适用于查原文与出处核证、写句句可查回原页的研究文章。
---

在 `/Users/dmus/Documents/Locus` 运行 `python3 locus.py`。Locus 本身不调用模型。

- 新书精读、跨节追踪问题和续读已有档案，读 [locus-deep-reading](../locus-deep-reading/SKILL.md)。
- 取材、核验、导出图文阅读版、处理 Magpie Artifacts 评论和修订、存档，读 [locus-kernel](../locus-kernel/SKILL.md)。
- 派多个子代理做成品（摸底、破题与对照、样张、底本、盲算复核、叙事、语义核对、润色）：读 [locus-workflow](../locus-workflow/SKILL.md)。
- 挂载外部项目：`python3 locus.py link <项目目录>`，或在命令前加 `--project`、`--readings`、`--sources`。`python3 locus.py projects` 和 `python3 locus.py scan` 查看挂载结果。
