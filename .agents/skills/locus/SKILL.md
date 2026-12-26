---
name: locus
description: 从 deep-reading 精读档案编创整部作品的视觉研读，支持多项目研究工作流。适用于查原文与出处核证、从局部续问、检验推理、导出 Argdown、迁移方法、修订专题和检验学习效果。
---

从 `/Users/dmus/Documents/Locus` 运行主入口 `python3 locus.py`（`reading-palace` 保留为指向 `locus` 的兼容软链接，`palace.py` 保留为兼容入口）。先区分本地索引、作品编创和专题核查；只读评估优先查看已有版本，用 `python3 locus.py compose <id> --check`、`python3 locus.py concept <slug> --check`、`python3 locus.py resonance`（不加 `--deep` 为零模型本机初筛）或 `python3 locus.py atlas-check` 核验。除非用户明确要求，否则不要运行会触发模型调用的命令（如不带 `--check`/`--packets` 的 `compose` 或 `concept`、`probe`、`resonance --deep`、不带 `--prepare` 的 `propose`、或 `develop --generate`）。

默认模型运行时为 **Pi Agent 双层路由**（可通过 `python3 locus.py models` 查看）：`deep` 层默认 `magpie/kimi-code-cn/k3.1-pro`（`high`），`fast` 层默认 `magpie/opendesign/deepseek-v4.1-flash`（`high`，备选 `workbuddy/deepseek-v4.1-flash`）。可用全局参数 `--backend (pi|packets|codex)`、`--model`、`--fast-model`、`--thinking` 或 `LOCUS_*` 覆盖；`codex`（`gpt-6.2-astra`）严格仅在显式指定 `--backend codex` 或 `LOCUS_BACKEND=codex` 时使用。

接入外部研究项目时，在命令前传 `--project <项目目录>`（也可指定 `--readings`/`--sources` 或 `LOCUS_PROJECT`/`LOCUS_READINGS`/`LOCUS_SOURCES`），或运行 `python3 locus.py link <项目目录>` 一次登记到本机 `locus.local.json`（项目根目录尚无 `.locus.json` 时可加 `--init-manifest`）。随后用 `python3 locus.py projects` 与 `python3 locus.py scan` 检查发现到的项目、原文与精读档案，更新本地索引用 `python3 locus.py compile`（同时刷新零模型 `palace/resonance.json`）。用 `ingest` 导入纯文本只能说明已接收材料，需另外核查真实精读范围与版次；未挂载外部档案时，内置预编示例（含 `memory`/`music` 与已保存的 `concepts`）以只读 `detached-exemplar` 模式打开。

单部作品编创 `python3 locus.py compose <id>` 默认执行 v2 六阶段自主策展（如需旧版可加 `--legacy`）：先以 `fast` 层分批通读，再在只读挂载档案中做多视角选题与证伪核查（生成 `editorialDossier` 候选、淘汰理由与 `rival_pair` 双线判断），设计专属视觉地形与各节声明式/CSP 沙盒图台，调用无头 Chrome 实渲截图自检（无 Chrome 时回退几何校验），最后在无工具独立会话中终审成稿（`schemaVersion: 2`）。`--packets` 或 `--backend packets` 可在当前会话按包完成。

跨书概念剧场与两速追查：
- `python3 locus.py concept <concept>`（可带 `--works`、`--question`、`--edition`、`--whole`、`--variant`、`--packets`、`--check`）从全馆筛选真正相关的作品，追踪概念漂移并强制验证回到第一部作品原句的逐字 `returnTrip`，打开 `/studio?concept=<slug>`。
- `python3 locus.py probe <ident> --question '...'`（可选 `--scope work|concept`、`--edition`、`--part`、`--ref`、`--excerpt`）对应网页端阅读中「就地追查这一处」的快速度，不重编全篇；深度全篇重编（`compose --whole` / `concept --whole`）则保留旧版并生成 `revisionDiff`。
- `python3 locus.py resonance [--work <id>] [--target <id>] [--deep]` 查看本地跨书呼应或在指定 `--work` 时做只读核查与终审。
- 在 `/studio` 可于「沉浸阅读」与「编辑工坊」（选题淘汰档案、视觉构思与实渲截图、新旧读法并置对照、推理与演练、Pi 模型控制台）间切换。

严格区分六层出处：`source`（原文文本层与原图）、`note`（精读笔记与转述）、`author`（作者主张）、`editor`（编读推论）、`reader`（读者判断与 `probe`）、`hypothesis`（假想情境）；纯笔记作品禁标 `source`，带 `AI 示意插图 · 非史料依据` 标记的辅助图版不可当作史料依据。结束编创后运行 `python3 locus.py compose <id> --check`（或 `concept <slug> --check`）并在 `python3 locus.py launch --open` 核对。

导出 `.argdown` 用 `python3 locus.py argdown <id>`，细节见 [作品编创与续读](../../../README.md#给一部作品编创视觉研读)。

重建论证、提出新解释或检验方法时，先用 `inspect-reading 编号` 查看已有推导及变动。需从专题缺口或单书重新选题，用 `develop`（默认 `--prepare` 仅本地准备，加 `--generate` 才调用模型）。准备、核查和发布见 [主动研读](../../../docs/主动研读.md)。交代旧判断、增加的推理、竞争解释与能改变结论的观察。先封存推导与预测，再揭新证据。区分命中、落空、未决与检验后才提出的办法。读者的答案只作为读者判断。

维护旧地标或核查特定出处，用 `lookup 专题ID '问题原文'`。同时检查前提、来源作用、原页和上游。具体命令见 [统合与修订](../../../docs/统合与修订.md)。

新问题用 `init`。由已编写的专题继续追查一个地标，使用 `focus`，并核对未带入的外部引文。精读有明确范围时用 `propose 专题ID --pages 档案:页码`，非分页稿用 `--lines`。范围未定时先用 `--auto 5 --prepare`，查看节笔记和候选页，核对页间漏掉的图表、另一侧的正文、注释及反证。选页的语言对应是检索线索。正式解释只引用确实读过的范围。

`propose` 默认调用本机已登录的 Codex；加 `--prepare` 可交给当前会话按 `prompt.txt` 写结果，再用 `supply` 交回。收到 `ready-for-review` 后，打开 `review.md` 逐条对照对应版次的页图和上游报告。分清观察、转述、作者论证与综合，逐项核对引句、口径和范围。发生歧义、遗漏或错误时修正 `answer`，再用 `supply` 保留每次原答。完成核证后用 `accept` 填实际核证者和结论，再用 `warm` 准备原图。发现错误就修正，不代填人的分数。

新书用 `add` 后重新 `propose`；选过的页自动带入。已用原件核改的 `observation` 会随未变的页段进入后续生成。要推翻该读法，用 `--reopen` 标出相应编号并重新核证。已改或撤下的材料会触发依赖核对。撤回某条依据用 `--withdraw`。检验假说或做撤回演练可用 `accept --branch` 保存一个有独立链接的对照快照。对照前后结论及其视图，检查旧结论是否只作为历史出现。跨会话在 `proposals` 里续接。

旧式专题的手工表格与多层上游挂接参见 [原专题维护](../../../README.md)。正式人测使用独立固定版本，不得修改 `study/lock.json` 锁定的 36 份文件或改名浏览器 `localStorage` 兼容键；先读 [研究规程](../../../study/PROTOCOL.md) 并用 `python3 study/manage.py verify` 验证版本锁。人的原答、外部盲评和延迟表现只能来自真实参与者。

任何生成稿交给用户之前，先按 unslop 规则改写，再过 `python3 locus.py k-unslop`，细则见 [locus-kernel](../locus-kernel/SKILL.md)。
