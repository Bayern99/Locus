# Locus「移除全部内置模型调用」对抗性审查详尽笔记

- 日期：2026-12-25
- 审查对象：`/Users/dmus/Documents/Locus`（当前分支 `v3/p0`，对比基线标签 `v2-final` `27f873f`）
- 纪律：全程只读，未修改 `/Users/dmus` 任何文件，未调用任何消耗模型配额的命令。已运行零模型 `python3 locus.py compose luchai --check`（通过，返回 3 步 v2 成稿）。

---

## 一、AST 导入图与隐性依赖核查（代码实证）

### 1. `study/lock.json` 36 份锁定文件与陪屏研究安全边界
- `study/lock.json` 共锁 36 份文件，含 3 份 Python：`study/manage.py`、`study/analyse.py`、`engine/service.py`。
- `study/manage.py` 与 `study/analyse.py` 仅导入 Python 标准库，不导入 `engine.*`。
- `engine/service.py:15-18` 仅导入：`engine.catalog`、`engine.baseline`、`engine.releases`。
- 向下传递闭包：
  - `engine/baseline.py:8-9` → `catalog`, `releases`
  - `engine/releases.py:12-13, 254` → `catalog`, `config`, 懒导入 `synthesis.validate_current`
  - `engine/synthesis.py:8-12` → `arguments`, `catalog`, `material`, `releases`, **`generation`**（L8 顶层导入 `generation`，L124/206/219 调用 `generation.prompt`/`generation.generate`）
- **关键结论**：
  1. 删除 Pi/v2 模块（`runner`, `composition`, `editorial`, `concepts`, `resonance`, `visual_conception`）**不会破坏** `study/lock.json` 和 `engine/service.py`；
  2. **但**如果把 v1 的 `engine/generation.py`（内含 Codex 调用 `generation.run` L129-185）一刀删光，会直接打断 `synthesis.py:8` → `releases.py:254`，进而波及锁定服务链！必须保留 `generation.py:13-23` 的 schema 构造器（`_object`/`_array`/`_STRING`/`_STRINGS`，被 11 个模块引用），仅移除 `run`/`generate`。
  3. 核读 `study/PROTOCOL.md:7`：人测基线走 `/baseline` 与参与者自用的 Codex 工作流，不依赖 Locus 内置模型生成。

### 2. 删除模型模块后的连带崩溃面（精确文件与行号）
- **`engine/visual_audit.py:16,1343`**（1603 行，仅 L1556 调 1 次 `_call_run`）：顶层硬导入 `engine.visual_conception` 的 **17 个符号**（`DEFAULT_PALETTE`, `EXHIBIT_KINDS`, `LIGHTWEIGHT_EXHIBIT_KINDS`, `PALETTE_KEYS`, `_allowed_set`, `_call_run`, `_check_sandbox_safety_and_limits`, `_encode`, `_normalize_landscape`, `check_conception`, `check_exhibit`, `check_palette`, `check_shape`, `check_typography`, `editorial_advisories`, `require`, `check_landscape`）。
- **`engine/lenses.py:57,103,166`、`engine/illustration.py:91`、`engine/research.py:10-11`、`engine/relabel.py:11`**（均无 runner）：依赖 `engine.composition` 的 `check_shape`/`require`/`encode`/`enum`/`scene_refs`，且 `engine/notebook.py:621` 懒导入 `lenses`；`relabel.py:11` 还依赖 `visual_conception`。
- **`engine/reader.py:8` 与 `locus.py:16`**：顶层硬导入 `composition`, `concepts`, `editorial`, `resonance`, `runner`。其中 `reader.py` 的**只读 GET 路由**重度依赖模型模块：
  - `/api/studio/edition`（L149）：`composition.load`, `composition.encode`
  - `/api/studio/concepts` & `/api/studio/concept`（L152-156）：`concepts.list_concepts`, `concepts.load_concept`
  - `/api/studio/resonance`（L157）：`resonance.load_resonance`
  - `/api/studio/notebook` & `/api/studio/compare`（L171-180）：`composition.open_edition`, `composition.book_for`
  - `/api/studio/corpus`（L182）：`composition.catalog`
  - `/api/studio/monograph`（L186-191）：`composition.load`
  - `/api/studio/argdown`（L193）：`composition.argument`
  - `/api/studio/models`（L159）：`runner.list_pi_models`
- **已存成稿的读取与校验（`check_edition`）**：实测 `palace/works/` 下共有 26 份已存成稿（`explorable-interactive-media` 4、`loudspeakers-and-rooms` 3、`luchai` 4、`memory` 6、`music` 6、`swept-sine-ir-distortion` 3）。其全部只读与校验入口都在 `composition.py`（`open_edition` L957-970、`check_scene` L609-687、`check_edition` L1064-1153、`_detached_book` L1420-1744、`load` L1771-1808），并进一步调用 `visual_conception`（配色/排版/全景/展台/占位符/层级校验）、`editorial.list_probes`（L1799）、`concepts.incoming_concepts_for_work`（L1800）、`illustration.check`（L1084,1150）和 `research.check_published`（L1087,1153）。

---

## 二、生成端里夹带的非模型确定性资产清单与搬迁规模

| 资产 | 原位置与行号 | 实际性质 | 搬迁建议与估算行数 |
|---|---|---|---|
| Schema 构造原语 | `generation.py:13-23` | 被 11 模块与 `synthesis` 引用 | **必搬**，~15 行 |
| 通用校验与 `scene_refs` | `composition.py:29-60,577-606` | `encode`/`require`/`check_shape`/`one_space` | **必搬**，~55 行 |
| 上下文均衡取材器 | `composition.py:490-544` (`evidence_pack`) + `editorial.py:203-248` (`_balanced_sample_lines`) | 64K 邻页 ±1 扩充、跨节均衡、图版绑定 | **必搬**（做成 `locus.pack`），~110 行 |
| 旧成稿只读＋指纹＋脱机示例 | `composition.py:949-970,1420-1770,1771-1904` | 读旧成稿、`_detached_book`、`branch_store` | **必搬**（若需保留历史成稿可读），~450 行 |
| 旧成稿全量校验 | `composition.py:609-687,866-892,977-1153` | `check_scene`/`check_join`/`check_edition` | 仅在要核旧 v1/v2 成稿时搬，~280 行 |
| CSP 沙盒安全校验＋占位符泄漏扫描 | `visual_conception.py:378-456,1249-1509` | 拦截 XSS/网络/存储、防后台占位词泄漏 | **强烈建议搬**（沙盒安全核心），~220 行（若全搬展台/全景校验则 ~1,000 行） |
| 无头 Chrome 实渲＋几何自检 | `visual_audit.py:79-1393`（不含 L1556 调模型） | 预渲染 HTML、Chrome 截图、纯几何排版自检 | 视是否保留交互图台决定，剥掉 L1556 即可零模型独立运行（现成 ~1,380 行） |
| 个人追查/概念只读/零模型初筛 | `editorial.py:1183-1201`、`concepts.py:469-809`、`resonance.py:147-258` | 读 `probes.json`、旧概念卷、本地呼应初筛 | 按需搬：`probes` ~20 行；旧概念只读 ~200 行；`resonance` 初筛按 RFC 已决定淘汰 |
| `revisionDiff` 对比 | `editorial.py:911-975` | 调 fast 模型总结新旧版差异 | 模型生成部分丢弃，可只留结构化 `R` 编号/段落 diff（~40 行） |
| `packets` 离线任务协议 | `runner.py:27-32,763-810` | 把提示词、schema、图片打包落盘供外部执行并回填校验 | 若做“独立无工具终审包”可复用思路，~60–100 行 |

---

## 三、精度与契约损失实证

- **`--no-tools` 与只读挂载**：`runner.py:865-883,1034` 强制传 `--no-tools --no-session --no-extensions --no-mcp --no-skills --no-context-files`，且检测到 `toolTrace` 非空即报错拒收；`runner.py:1101-1136` 对只读探索挂载目录校验路径越界并记录 `mtime_ns` 指纹；`generation.py:142-168` 对 Codex 禁 `web_search` 与全部工具。
- **独立跨会话终审**：`editorial.py:789-908` `_final_cross_session_audit` 用独立 `--no-tools` 会话拿成稿摘要＋所用 `R` 原文做终审。
- **调用日志与复现指纹**：`runner.py:806,844,1017,1427` 与 `composition.py:231,285` 记录 `promptSha256`、`imagePaths`、用量与耗时。
- **外部宿主 Agent 的真实漏洞**：宿主 Agent 默认联网、读工作区其他文件、带有训练记忆。即使 MCP 强制 `verify` 检查 `〔R…〕` 存在和逐字引句，**也挡不住 Agent 把外部知识/训练记忆写成主张并挂在一个相邻的真 `R` 编号下**（真页码＋假主张/外部掺水）。同时，同一会话内自写自审会继承上下文确认偏误。

---

## 四、实测大书体量与 MCP 生态调研（标明核实状态）

1. **本地实测 583 页书体量（本地代码实测）**：
   - `folio.build("memory")`：105 节、6,821 条引用、150 张图版、**2,500,181 字符**（其中原文 `source` 1,519,769 字符）。
   - `folio.build("loudspeakers-and-rooms")`：8 节、577 条引用、23 张图版、148,070 字符。
   - 若 MCP 仅提供 `search`/`passage`/`page`，Agent 无法通读 250 万字，必退回按关键词抽碎片，丢失邻页连续性与全书均衡覆盖。
2. **主流 MCP 客户端对 `ImageContent` 支持（联网检索公开 GitHub Issues 与文档，均为网页二手核实）**：
   - **Claude Code / Desktop**：支持多模态块传模型，但 UI 默认折叠在展开三角后，且 HTTP MCP 长请求（>60s）曾出现空响应问题。
   - **Codex CLI / Desktop**：存在明确公开 issue——Desktop 不将 `ImageContent` 渲染为可见附件（`openai/codex#43497`）；同时返回 `structuredContent` 时会丢弃 `content[]` 图片块（`#10334`）；大图超限时被降级截断为残缺 base64 文本（`#44126`）；Code Mode 需手写解析器（`#59982`）。
   - **Kiro IDE/CLI**：部分版本将 FastMCP `ImageContent` 序列化为纯 base64 文本灌爆上下文窗口；社区推荐落盘返回本地文件路径。
   - **Cursor**：base64 大图拖慢上下文且缺原生 URI 支持。
   - **Pi（`pi-mono` / `pi-mcp-adapter`）**：原生定义 `ImageContent`，支持经 adapter 透传给视觉模型，但需宿主显式启用视觉模型。
3. **Python 标准库实现 stdio MCP 的坑（MCP 官方规范与工程文章，网页核实）**：
   - 规范强制 **NDJSON**（单行 JSON-RPC 2.0，禁内嵌换行），不是 LSP 的 `Content-Length`；
   - Python 在管道重定向下 `stdout` 切换为块缓冲，必加 `-u` 或每次 `flush()`；
   - 任何 `print()` 或第三方库警告写到 `stdout` 立即破坏帧流断连，日志必须全绑 `stderr`；
   - 同步阻塞 `for line in sys.stdin` 无法响应并发取消与长操作心跳，需 `asyncio` 或线程池。
