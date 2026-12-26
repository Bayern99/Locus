# 更新日志

版本号记的是哪天发布：`vYY.MMDD.R`，年、月日、当天第几次发布。更新了什么写在这里。

## v26.1226.1

第一个按日期编号的版本。Locus 从 v2 的网页研读系统改成一个不调用模型的研读内核，写作和审稿交给你自己的 agent。

新增
- 内核命令：`k-index` 列出材料，`k-read` 取材，`k-verify` 核对地址与逐字引文（`--mask` 撤证、`--packet` 出复核包），`k-diff` 列出改写可能改了意思的地方，`k-unslop` 检查文风，`k-export` 导出带尾注的阅读版，`k-run check` 检查多阶段运行是否齐全、各阶段是否过了门槛，`k-save` 连同证据快照存档。
- `k-save` 拒存没过文风检查的稿子；一起存的阅读版必须是 `k-export` 从这份核证稿导出的。
- Skill：`locus-kernel` 讲命令和写作约定，`locus-workflow` 讲怎样派多个子代理把一个题目做成外行读得懂的成品。
- `python3 locus.py --version`。

删除
- v2 的网页（图读、推理研读、作品阅读、专题学习、正式测试、Studio）和它们的数据、旧评测。v2 代码留在 Git 标签 `v2-final`。
- 仓库里所有带他人书刊原文的数据。现在仓库只跟踪内核、Skill 和测试，有测试守着。
- 模型后端设置（`--backend`、`--model` 等）。内核不调用模型。

迁移
- 测试从 `bench/studio/` 移到 `tests/`。
- 原来放在 `palace/readings/` 的示例档案不再内置。精读档案和原件都从挂载的研究项目读取（`python3 locus.py link <项目目录>`）。
