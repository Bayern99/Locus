# 「Locus 移除全部内置模型调用」对抗性审查报告

在 `/Users/dmus/Documents/Locus`（`v3/p0`）实地做 AST 依赖与代码核查、结合联网核实 MCP 生态后，先报一条**重要好消息**：`study/lock.json` 锁定的 36 份文件（`engine/service.py:15–18`、`study/manage.py`、`study/analyse.py`）和人测规程（`study/PROTOCOL.md:7` 基线走自用 Codex）**不依赖 Pi/v2 生成层**；**唯一雷点**是 `releases.py:254` 懒导入 `synthesis`、而 `synthesis.py:8` 顶层导入了 `generation.py`（v1 Codex 调用器）——删 `generation.py` 前须留出 L13–23 的 schema 构造器，否则会炸断锁定服务链。

撇开用户明确不在乎的三项，**以下是没想到的 5 项真实损失（按严重程度排序）**：

---

### 一、用户没想到的损失清单

**1. 【严重】出处纪律的“物理防线”塌成软建议：防不住“真 R 编号掺外部记忆”与同会话自审**
- **损失**：内置 `runner.py:865–883,1034`（Pi `--no-tools --no-session --no-context-files`，见工具调用即拒收）与 `generation.py:142–168`（Codex 断网禁工具）物理隔离了外部信息；`editorial.py:789–908` `_final_cross_session_audit` 用全新无记忆会话拿原段复核成稿。交外部宿主 Agent 后，它天然带训练记忆、会联网和读别的文件，即使 MCP 用 `verify` 卡死 `〔R…〕` 存在与逐字引句，也**挡不住 Agent 把外部知识/通识挂在相邻真页码上洗白成“文本所说”**，且同会话自写自审失去盲点拦截。
- **能否保住与代价**：**只能保一半**。正则/结构 `verify` 保格式与逐字引句；要保隔离终审，须保留约 **80–120 行**的“核验任务包”导出（复用 `runner.py:763–810` `packets` 思路），交由另起的无工具审查会话/子任务复核承重主张。

**2. 【高】旧成稿读取/校验、CSP 沙盒与 Chrome 实渲被生成端“绑架”，直删会连带瘫痪**
- **损失**：实查 `palace/works/` 现有 26 份已存成稿，其全部只读与核验代码全寄生在调模型模块里：
  - `composition.py` 藏着 `open_edition`（L957）、`check_scene`（L609）、`check_edition`（L1064–1153）、脱机示例兜底 `_detached_book`（L1420–1744）、`branch_store`（L953）及只读 `load`/`catalog`/`export`/`argument`（L1771–1904）；`lenses.py:57`、`illustration.py:91`、`research.py:10`、`relabel.py:11` 全导入它；
  - `visual_conception.py`（1790 行仅 3 处调模型）藏着 **CSP 沙盒安全校验**（L378–424）与占位符泄漏扫描（L1249–1509）；**零模型为主的 `visual_audit.py`（1603 行仅 L1556 调 1 次模型，前 ~1380 行为 Chrome 截图与几何自检）在 L16 硬导入其 17 个符号**；
  - `concepts.py:469–809` 藏着旧概念卷只读查询，`editorial.py:1183–1201` 藏着个人 `probes.json` 读取；`reader.py:8` 与 `locus.py:16` 顶层硬导入全部模型模块，直删即全体崩溃。
- **能否保住与代价**：**完全能保住**。先拆搬非模型部分：仅保旧成稿只读＋`check_edition`＋`probes`＋schema 辅助约 **~600–800 行**；若一并保住 CSP 沙盒校验与零模型 Chrome 实渲自检，共约 **~2,200 行**（多数是整块移动而非重写）。

**3. 【高】MCP 传原页/图版在主流客户端实测踩坑极多**
- **损失**（联网核实公开 GitHub Issues 与文档，网页二手核实）：`ImageContent`（base64）在各宿主表现割裂——**Codex** 有 Desktop 不渲染附件（`openai/codex#43497`）、同返 `structuredContent` 丢图片块（`#10334`）、大图被截成残缺 base64 文本（`#44126`）；**Kiro** 部分版本将 `ImageContent` 序列化为纯文本 base64 灌爆上下文；**Claude Code** 默认折叠在展开块后；**Cursor** 缺 URI 且大图拖慢上下文；仅 **Pi** 透传较顺。同时 Python 标准库手写 stdio MCP 必踩 NDJSON 协议（非 `Content-Length`）、管道块缓冲（需 `-u`/flush）、`stdout` 杂音断连（日志全转 `stderr`）与同步阻塞坑。
- **能否保住与代价**：**能保住，代价小（~100 行）**。`locus.page` 默认返回**本地渲染 PNG 路径＋图版坐标元数据**（由宿主原生读图或阅读页展示），不押注 `ImageContent` base64；且**先用 CLI＋Skill 跑完小案例，验证工具粒度后再套薄 stdio MCP**。

**4. 【高】583 页大书交给外部 Agent 自取，极易绕回“关键词碎片化检索”**
- **损失**：实测本地 `folio.build("memory")` 含 **105 节、6,821 条引用、150 张图版、250 万字符**（原文 152 万字）。若 MCP 只给 `search`/`passage`/`page`，外部 Agent 面对百万字书必按关键词抽零散片段，直接丢失 `composition.py:490–544` `evidence_pack`（64K 邻页 ±1 扩充＋跨节均衡）与 `editorial.py:203–248` `_balanced_sample_lines`（防顺序偏差）的取材护栏。
- **能否保住与代价**：**完全能保住，代价极低（~110 行）**。必增 **`locus.pack`** 工具，直接搬运这两个函数，给外部 Agent 返回带邻页上下文的均衡证据包。

**5. 【中】多模型对冲、复现指纹与修订摘要退化**
- **损失**：`runner.py:806,1017` 的 `promptSha256`/挂载指纹与 D11 双模型编排消失；外部 Agent 多轮交互不可精准重跑，小案例“同预算对比”较难精确卡齐；`editorial.py:911–975` 的自然语言 `revisionDiff` 退化为纯 `R` 编号/段落结构 diff。不过按 #4 第二轮修订，“模型分路”已降为次要事项（先查独立来源），此项实际痛感有限。
- **能否保住与代价**：复现改靠 `locus.save` 强制归档“草稿＋所用 `R` 清单＋`verify` 报告＋宿主模型名”（~50 行）；将来若想恢复单点模型能力，有 `v2-final`（`27f873f`）留底，重写一个 ~120 行薄 CLI wrapper 即可，无需复活旧编排层。

---

### 二、最终判断与不可颠倒的执行顺序

**判断：大减法应该做，且总体利远大于弊。** 内置 ~1 万行模型编排层维护成本极高，删后并不破坏锁定研究，且大部分真实损失都能以几百行确定性代码保住。**唯一折中建议**：内核保持零内置模型，但把 `locus.verify` 做成两段——先跑确定性硬查，再为承重主张吐出极小**独立核验包**（供另起无工具会话/子 Agent 复核），守住“防外部记忆洗白”这条底线。

**必须按以下 4 步顺序走，不能反：**
1. **先做小案例实证，再动手大删**：暂不动旧模型代码，先抽最小 CLI（`pack`/`page`/`verify`/`mask`）＋Skill 跑完“普通 Agent vs Locus”两域对照，验证大减法路线本身是否真赢过普通 Agent。
2. **先搬迁非模型资产、验证绿灯，再删模型层**：①拆出 `generation.py:13–23` schema 辅助保住 `synthesis`→`releases`→`service.py`；②搬出旧成稿只读加载＋`check_edition`＋`_detached_book`＋`probes`；③搬出 `evidence_pack`＋`_balanced_sample_lines` 做成 `locus.pack`；④按需保留 `visual_conception` 沙盒校验与 `visual_audit` 纯 Chrome 实渲；⑤将 `reader.py` 剥离为纯只读服务。每步跑 `study/manage.py verify` 与 `compose luchai --check`。
3. **删除模型调用层与旧编排测试**：清理 `runner.py` 等 ~1 万行代码及耦合测试（依赖 `v2-final` 归档）。
4. **最后加薄 MCP 壳**：图像走本地路径为主，stdio 用 `python -u`＋`stderr` 隔离＋NDJSON，避免过早在不稳定的工具契约上返工。
