# Locus

Locus 让每部作品从自身的 `deep-reading` 精读档案生出独特、连贯且可持续深化的视觉研读，让读者能从一个细节重新展开全篇、对照多种完整解释，带着核心概念穿梭多部作品（Concept Travel），并把研究追问与视觉创作接在一起推进。

主入口是 `python3 locus.py`（macOS 双击 `打开 Locus.command`，默认端口 `8427`）。`palace.py` 与 `.agents/skills/reading-palace` 保留为兼容入口和别名，新文档与命令一律写 `locus.py` 与 `$locus`。

默认生成运行时采用 **Pi Agent 双层路由**（`deep`: `magpie/kimi-code-cn/k3.1-pro` `high`；`fast`: `magpie/opendesign/deepseek-v4.1-flash` `high`，备选 `workbuddy/deepseek-v4.1-flash`），支持 `--backend packets` 离线编创包；`codex`（`gpt-6.2-astra`）严格作为显式可选项保留（仅在 `--backend codex` 或 `LOCUS_BACKEND=codex` 时启用）。单部作品 `compose` 默认运行 v2 六阶段自主策展、视觉构思（5 种拓扑 + 8 类声明式及 CSP 沙盒交互图台）、无头 Chrome 实渲自检与独立跨会话终审；`/studio` 提供剧场大厅、`沉浸阅读` / `编辑工坊` 双模式与两速句段插问（快速 `probe` 就地查证 vs 全篇重编 `revisionDiff`）。

## 必须守住的约束

- **严格区分出处与证据层级**：清楚分开六层出处（`source` 原文文本层与原图、`note` 精读笔记与转述、`author` 作者主张、`editor` 编读推论、`reader` 读者判断与就地追查 `probe`、`hypothesis` 假想情境）；零模型内核另有 `background` 声部，只写本学科内部的预期，用来标出反常，永远不是证据层。绝不把二级读法或精读转述引作作者原话，纯笔记作品禁标 `source`，不把缺少记录当作不存在，也不把交互图台或带 `AI 示意插图 · 非史料依据` 标记的图版当作史料依据。
- **呈现前必过 unslop 门槛**：任何生成稿交给用户之前，先按 [unslop 规则](https://github.com/cursor/plugins/blob/main/pstack/skills/unslop/SKILL.md)改写，再过 `python3 locus.py k-unslop`，改完重跑 `k-verify`；`k-save` 会拒存未通过的稿，除非用 `--waiver` 写明理由。细则见 [.agents/skills/locus-kernel/SKILL.md](.agents/skills/locus-kernel/SKILL.md)。
- **派多个子代理做成品时按 locus-workflow 走**：把一个题目做成外行可读、句句可查回原页的成品，按 [.agents/skills/locus-workflow/SKILL.md](.agents/skills/locus-workflow/SKILL.md) 分阶段派活；底本改写成叙事后必跑 `k-diff` 并做语义核对，阅读版用 `k-export` 导出。
- **绝不编造人测成绩**：`study/` 与 `bench/` 中的真人作答、双人盲评与延迟重建只能来自真实参与者，禁止用模型代填或把单次工具运行写成人测结论。
- **不主动发起高开销模型生成**：除非用户明确要求，不要运行会触发模型调用的命令（如不带 `--check` 或 `--packets` 的 `compose` / `concept`、`probe`、`resonance --deep`、不带 `--prepare` 的 `propose`、以及 `develop --generate`）；严禁未显式指定 `--backend codex` / `LOCUS_BACKEND=codex` 时调用 `codex`。
- **勿改动 `study/lock.json` 锁定文件**：`web/*`、`engine/service.py`、`engine/baseline.html`、`study/*` 及锁定发布的陶寺基线包（共 36 份文件）受 SHA-256 校验保护。不要修改这些文件；若要开启新一轮正式测试，先按 [study/PROTOCOL.md](study/PROTOCOL.md) 与 [study/manage.py](study/manage.py) 的 `--archive` 规程完成旧版归档。
- **不自动扫描父目录，保持 Git 边界干净**：引擎绝不自动读取 `../deep-reading`；外部项目必须经 `locus.py link`（写入本机 `locus.local.json`）、`.locus.json`、`--project` / `--readings` 或 `LOCUS_*` 显式挂载。`locus.local.json`、`palace/personal/`（含 `probes.json` 与个人概念分支）、`.cache/`（含 Chrome 实渲截图与离线任务包）、`palace/works/{memory,music}/wiki.json`、大体积 `.zip`、原始 PDF/EPUB 与外部 `deep-reading/` 档案均不纳入 Git 提交。
- **保留前端与测试兼容键**：不要改名浏览器 `localStorage` 键（`reading-palace/1/...`、`edition:...` 含 `edition:trail` 与 `edition:probes:...`、`palace-reference:...`、`palace-studio-notes-...`、`palace/reason-trial/...`、`inquiry/...`）及 `service.py` 的 `APP_ID`，否则会丢失既有个人记录或破坏验证。

## 常用核查命令

```sh
python3 locus.py projects
python3 locus.py models
python3 locus.py scan
python3 locus.py compile
python3 locus.py resonance
python3 locus.py compose luchai --check
python3 locus.py atlas-check
python3 study/manage.py verify
python3 -m unittest discover -s bench/studio -p "test_*.py"
python3 -m unittest discover -s bench/round3 -p "test_*.py"
```

## 深入文档

- 系统架构、配置优先级、数据契约（`checkpoint.json`、`folio` 指纹、`detached-exemplar`、锁定文件清单与存储键）见 [.context/CONTEXT.md](.context/CONTEXT.md)。
- 研读、核证、导出 Argdown 与专题修订流程见 [.agents/skills/locus/SKILL.md](.agents/skills/locus/SKILL.md)、[README.md](README.md)、[docs/主动研读.md](docs/主动研读.md) 与 [docs/统合与修订.md](docs/统合与修订.md)。
