# 更新日志

版本号记的是哪天发布：`vYY.MMDD.R`，年、月日、当天第几次发布。更新了什么写在这里。

## v26.1227.1

[简体中文](https://github.com/Bayern99/Locus/blob/v26.1227.1/README.md) | [English](https://github.com/Bayern99/Locus/blob/v26.1227.1/README.en.md)

### 新增

- `k-read` 的档案概览显示上次记录的续读节号和待查问题。把搜索结果的完整 `ref` 传给同一作品的 `--ref`，就能回到原段或 PDF 页。原有的短编号仍可用。

### 修复

- 档案概览的笔记条数与分节查询一致，单独的小标题不再计入笔记。
- 同一句里多次引用同一出处时，`k-verify` 只计一次，避免误报定位失败。
- `k-diff` 优先匹配未改动的段落，避免把详读里才有的词误判为导读删掉的内容。原样保留的作者与出处差异仍会提示核对，不再当作新增的高风险改动。
- PDF 档案只核过转写时，不再把转写当作已核对的 PDF 原件。页图缓存按实际 PDF 区分，取图失败时会指出页码。
- 续读指南更正了记录无法辨认页码的字段名。旧档案如用 `unreadable` 记录整页缺失，请把物理页码填入 `extraction.unreadable_pages`。

### 迁移

- 复查旧流程时，如果 `k-run check` 提示 `61-diff.json` 已过期，请用对应的底本和叙事稿重新运行 `k-diff`，核对新的段落配对。

### English

- Archive note counts now match section results and exclude standalone headings.
- The `k-read` archive overview now shows the next section and open questions saved at the last checkpoint. Pass a search result’s full `ref` to `--ref` for the same work to return to a passage or PDF page. Short IDs still work.
- `k-verify` counts a repeated citation once per sentence, fixing false reports of missing sources.
- `k-diff` matches unchanged paragraphs first. It still flags an existing author and citation mismatch for review without treating it as a new high-risk change.
- Locus distinguishes a checked transcript from a verified PDF. Page images are cached by PDF content, and rendering errors identify the requested page.
- The reading guide now names the correct field for unreadable pages. If an older archive lists whole pages under `unreadable`, record their physical page numbers in `extraction.unreadable_pages`.
- If `k-run check` reports a stale `61-diff.json`, rerun `k-diff` on the original pair of drafts and review the paragraph matches.

## v26.1226.2

[简体中文](https://github.com/Bayern99/Locus/blob/v26.1226.2/README.md) | [English](https://github.com/Bayern99/Locus/blob/v26.1226.2/README.en.md)

### 新增

- 每个版本的精读笔记可以连续写在一份 `notes.md` 里。续读时可以查到各节进度，区分读完的页面和只查过的片段。
- `k-export --html` 可导出包含图片和尾注的离线阅读版。读者可以放大图片、查看详文，再回到原句。
- `k-run check --require edition` 重新生成阅读版、尾注和 HTML，检查它们与核证稿和配图是否一致。`--require workflow` 检查完整写作流程。
- 新增英文 README 和 Magpie 评论修订复验工具。

### 修改

- 精读、核验和写作共用一个 `locus` Skill。中英文 README 都列出了 macOS 安装方法、PDF 提取工具和各项功能的依赖。

### 迁移

- 旧的分节笔记可以继续使用。原先单独调用 `locus-kernel` 或 `locus-workflow` 的用户，改用 `locus`。
- 旧版 `61-diff.json` 若缺少两稿指纹，请用当前底本和叙事稿重跑 `k-diff`，再检查完整流程。

### English

- Keep one continuous notebook per edition. Resume by section and distinguish pages read in full from passages consulted.
- Export a self-contained HTML file with images and endnotes using `k-export --html`. Readers can enlarge a figure, open a detailed discussion, and return to the original sentence.
- Use `k-run check --require edition` to rebuild and compare the reading copy, endnote map, and HTML. Use `--require workflow` to check the full writing process.
- The new English README covers macOS setup, PDF extraction, and optional dependencies. A new script checks revisions against comments in Magpie Artifacts.
- Use the single `locus` skill in place of `locus-kernel` and `locus-workflow`. Existing notebooks split into separate files still work.
- If an older `61-diff.json` lacks draft fingerprints, rerun `k-diff` on the current base and narrative drafts before checking the full workflow.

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
