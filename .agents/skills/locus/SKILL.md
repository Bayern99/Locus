---
name: locus
description: 从 deep-reading 精读档案编创整部作品的视觉研读，支持多项目研究工作流。适用于查原文与出处核证、从局部续问、检验推理、导出 Argdown、迁移方法、修订专题和检验学习效果。
---

从 `/Users/dmus/Documents/Locus` 运行主入口 `python3 locus.py`（`reading-palace` 保留为指向 `locus` 的兼容软链接，`palace.py` 保留为兼容入口）。先区分本地索引、作品编创和专题核查；只读评估优先查看已有版本，用 `python3 locus.py compose <id> --check` 或 `python3 locus.py atlas-check` 核验。除非用户明确要求，否则不要运行高开销的全书/长文生成调用（如不带 `--check`/`--packets` 的 `compose`、不带 `--prepare` 的 `propose`、或 `develop --generate`）。

接入外部研究项目时，在命令前传 `--project <项目目录>`（也可指定 `--readings`/`--sources` 或 `LOCUS_PROJECT`/`LOCUS_READINGS`/`LOCUS_SOURCES`），或运行 `python3 locus.py link <项目目录>` 一次登记到本机 `locus.local.json`（项目根目录尚无 `.locus.json` 时可加 `--init-manifest`）。随后用 `python3 locus.py projects` 与 `python3 locus.py scan` 检查发现到的项目、原文与精读档案，更新本地索引用 `python3 locus.py compile`。用 `ingest` 导入纯文本只能说明已接收材料，需另外核查真实精读范围与版次；未挂载外部档案时，内置预编示例仅作只读浏览。

编创视觉研读、用本书材料续问、导出 `.argdown`（`python3 locus.py argdown <id>`）或试用另一部作品的方法，见 [作品编创与续读](../../../README.md#给一部作品编创视觉研读)。`compose` 会调用本机登录的模型并发送档案材料，`--packets` 可在当前会话按包完成。每份任务读完指定文字和原页图再作答，审校换一个会话。明确区分原文、精读转述、模型推导和假想情境。结束时运行 `python3 locus.py compose <id> --check` 并在 `python3 locus.py launch --open` 核对读法、图示变化、原文和改判记录。

重建论证、提出新解释或检验方法时，先用 `inspect-reading 编号` 查看已有推导及变动。需从专题缺口或单书重新选题，用 `develop`（默认 `--prepare` 仅本地准备，加 `--generate` 才调用模型）。准备、核查和发布见 [主动研读](../../../docs/主动研读.md)。交代旧判断、增加的推理、竞争解释与能改变结论的观察。先封存推导与预测，再揭新证据。区分命中、落空、未决与检验后才提出的办法。读者的答案只作为读者判断。

维护旧地标或核查特定出处，用 `lookup 专题ID '问题原文'`。同时检查前提、来源作用、原页和上游。具体命令见 [统合与修订](../../../docs/统合与修订.md)。

新问题用 `init`。由已编写的专题继续追查一个地标，使用 `focus`，并核对未带入的外部引文。精读有明确范围时用 `propose 专题ID --pages 档案:页码`，非分页稿用 `--lines`。范围未定时先用 `--auto 5 --prepare`，查看节笔记和候选页，核对页间漏掉的图表、另一侧的正文、注释及反证。选页的语言对应是检索线索。正式解释只引用确实读过的范围。

`propose` 默认调用本机已登录的 Codex；加 `--prepare` 可交给当前会话按 `prompt.txt` 写结果，再用 `supply` 交回。收到 `ready-for-review` 后，打开 `review.md` 逐条对照对应版次的页图和上游报告。分清观察、转述、作者论证与综合，逐项核对引句、口径和范围。发生歧义、遗漏或错误时修正 `answer`，再用 `supply` 保留每次原答。完成核证后用 `accept` 填实际核证者和结论，再用 `warm` 准备原图。发现错误就修正，不代填人的分数。

新书用 `add` 后重新 `propose`；选过的页自动带入。已用原件核改的 `observation` 会随未变的页段进入后续生成。要推翻该读法，用 `--reopen` 标出相应编号并重新核证。已改或撤下的材料会触发依赖核对。撤回某条依据用 `--withdraw`。检验假说或做撤回演练可用 `accept --branch` 保存一个有独立链接的对照快照。对照前后结论及其视图，检查旧结论是否只作为历史出现。跨会话在 `proposals` 里续接。

旧式专题的手工表格与多层上游挂接参见 [原专题维护](../../../README.md)。正式人测使用独立固定版本，先读 [研究规程](../../../study/PROTOCOL.md) 并用 `python3 study/manage.py verify` 验证版本锁。人的原答、外部盲评和延迟表现只能来自真实参与者。
