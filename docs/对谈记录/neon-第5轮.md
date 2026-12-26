# 第 5 轮调研与代码核查笔记：MVP 核校、PFL 检验挑战、退路当起点评估与残余分歧

- 日期：2026-12-25
- 角色：独立研究方（只读核查，未改动 `/Users/dmus` 任何文件）

---

## 一、代码核查实录（只读）

1. **`engine/wiki.py::parse_section_note`**（已读完整 116 行源码）：
   - 确实解析 `claims`（含 `stance`）、`evidence`（含 `status`、`bearsOn`、`limits`）、`relations`（含 `supports/challenges/refines/depends-on/causes/contrasts-with/part-of`）、`quotations`（含 `significance`）、`questions`（含 `basis`）与 `locator`。**可安全直接复用**。
2. **`engine/argdown.py::sensitivity_landscape(graph)`**（已读源码及全部调用方 `engine/discovery.py`、`engine/monograph.py`）：
   - **发现复用漏洞**：`sensitivity_landscape` 强依赖已编码的 `graph`（`sources/rules/claims/root`），目前仅存在于精选 `atlas` 示例（`monograph.py`）或 v2 `compose` 第 3–6 阶段产物中。若冻结 v2 第 3–6 阶段，新接入的 70 篇论文或新书根本没有 `graph`，**该函数在 MVP 离线阶段无输入可跑**。
3. **`engine/editorial.py::probe_local`**（已读源码前 35 行关键逻辑）：
   - **发现复用漏洞**：`probe_local` 当前强依赖 `c.open_edition(ident, edition)` 与 `row["content"]["parts"][part - 1]` 抓取 `seed_refs`，无跨论文群落检索能力。要满足第 4 轮“fast 层页码必须由确定性检索给出”的约束，必须将其与 `edition.parts` 解耦，并补一个基于 `folio` / `map.json` 的确定性词面与锚点检索器。
4. **`engine/folio.py` 单书边界**：
   - 现有 `folio` 以单部作品为单位；要在 MVP 里直接跑 15 篇《筮法》或 15 篇《五音图/乐风》论文群落，缺少最轻量的跨论文寻址封装（`ClusterFolio` / `workSlug:refId`）。

---

## 二、第 4 轮关键引用补核实录（PubMed / OpenAlex 一次核查）

1. **Elizabeth J. Marsh & Lisa K. Fazio (2006), "Learning errors from fiction: Difficulties in reducing reliance on fictional stories", *Memory & Cognition*, 34(5): 1140–1149 (`PMID 17128612`)** — **[PubMed 原文摘要已读]**
   - 实验 1：事前警告故事有错，**未降低**受试者对故事错误的依赖；
   - 实验 2：降为六年级阅读难度释放监控资源，仍**未降低**受暗示性；
   - 实验 3：仅当受试者在阅读中**逐处按键检出错误（trial-by-trial）**时，受暗示性才下降（仍未消除）。
2. **Andrea N. Eslick, Lisa K. Fazio & Elizabeth J. Marsh (2011), "Ironic effects of drawing attention to story errors", *Memory & Cognition* (`PMID 21294039`)** — **[PubMed 原文摘要已读]**
   - **反直觉关键证据**：将故事里待核对的错误**用红字标亮**，本意是帮读者节省找错精力、专注判断真伪，结果产生反效果——**标红反而增加了读者后续把这些错误当成真事记住的概率**（即使与常识冲突）！原因在于读者未主动做真伪监控，标红只强化了注意编码。
3. **Lisa K. Fazio, Patrick O. Dolan & Elizabeth J. Marsh (2015), "Learning misinformation from fictional sources: Understanding the contributions of transportation and item-specific processing", *Memory* (`PMID 24499200`)** — **[PubMed 原文摘要已读]**
   - 两项实验发现，误导信息放在**句子列表**里比放在连贯故事里**更易引发受暗示性**；在故事中加逐项加工任务反而提高受暗示性——说明决定误导吸收的不仅是叙事沉浸，更是“有没有做真伪监控”的加工方式。
4. **Melanie C. Green & Timothy C. Brock (2000), *JPSP*, `PMID 11079236`** — **[PubMed 原文摘要已读]**
   - 实验 2（$N=69$）高卷入读者检出更少“假音”；实验 3–4（$N=274, 258$）将故事标为“事实”或“虚构”通常**不影响**卷入度与故事一致信念。
5. **Robert Ariel & Jeffrey D. Karpicke (2018), *JEP: Applied*, `PMID 28604013`** — **[PubMed 原文摘要已读]**
   - 极简策略指导（说明为何提取优于重读及操作标准）显著改善自主学习调节，并在 1 周后迁移至新材料。
6. **Sarit Barzilai, Asnat R. Zohar & Shiri Mor-Hagani (2018), *Educational Psychology Review*, 30(3): 973–999 (`doi:10.1007/s10648-018-9436-8`)** — **[OpenAlex 元数据已核（2018，被引 235），Springer 返回 503 且 OpenAlex 无摘要，综述细则仍标为二手]**。

---

## 三、第 5 轮回应正文

### 先汇报引用补核（含一条直接影响本轮判断的新发现）
已补读 PubMed 原文摘要：
- **Marsh & Fazio (2006, `PMID 17128612`)**：事前警告和降低阅读难度均不减少故事错误吸收；只有阅读中逐处按键检错才降低受暗示性。
- **Eslick, Fazio & Marsh (2011, `PMID 21294039`)**：把故事中待核查的错误**用红字标亮**，反而**提高了**读者把错误当成真事记住的概率（标红强化了注意，但没触发真伪监控）。
- **Green & Brock (2000, `PMID 11079236`)** 证实贴“事实/虚构”标签基本挡不住叙事卷入后的信念吸收；**Ariel & Karpicke (2018, `PMID 28604013`)** 摘要亦已核实。
- **Barzilai 等 (2018)** 仅核实了 OpenAlex 出版元数据（Springer 503），综述细则仍按**二手**处理。

---

### 1. 对 MVP 四构件的代码核查与增删

实地核读了 `wiki.py`、`argdown.py`、`discovery.py`、`monograph.py` 与 `editorial.py`，发现两处复用前提不成立，建议做“两砍两补”：
- **再减①：砍掉 `argdown.py::sensitivity_landscape` 与离线 `discover_and_vet`。** 核查源码，`sensitivity_landscape(graph)` 只吃已编码的 `graph`（来自精选 `atlas` 或已冻结的 v2 第 3–6 阶段），新论文群落离线阶段根本没有 `graph` 可喂。MVP 的“承重”直接用 `wiki.py::parse_section_note` 现成的 `relations`（`depends-on/challenges`）与 `evidence`（`bearsOn/limits`）加争点矩阵就够了。同理，群落备料直接用“分诊模板＋确定性聚合矩阵＋一次轻量归纳 3–5 条反差”，不必在 MVP 跑昂贵的只读探索 `discover_and_vet`。
- **再减②：合并“三种承诺类型”的入口 UI。** 不必让人先选“选候选／写预测／提项目问题”，统一为一个动作：点任一争点或原页，写一句话（可选）即触发 0 秒翻原页＋15 秒快拍。
- **补漏①：缺跨论文寻址层（`ClusterFolio`）与确定性检索器。** 现有 `folio.py` 是单书视角，而 `editorial.probe_local` 源码强依赖已存在的 `edition.parts` 抓 `seed_refs`，既无跨论文群落检索，离开 `edition` 也会失效。要在 15 篇论文上跑通 0 秒翻牌和“页码必由检索给出”的 fast 快拍，必须先补轻量的 `workSlug:refId` 聚合与词面检索。
- **补漏②：薄账本留一个手动“跨领域并置”极简入口。** 不做 AI 自动提议，但允许人手动把两个不同领域条目绑在一起、写一句“同构处与断裂处”，否则 MVP 完全测不到用户核心诉求里的跨界连通。

---

### 2. 对检验设计的挑战

你的 PFL 任务四问（争点站队、反常规处、追问、史料/推论分层）和客观核对思路很扎实，但现有对比方案有三个硬伤：
- **硬伤①：用清华简已写过 16 卷的两个群落做对照，污染会毁掉归因。** 用户不仅读过 16 卷，还亲手导演过它们，已具备两个群落的整体图式。此时拿其中一组进 Locus MVP，实际测的是“卷本＋Locus”而非“Locus 独立进入陌生领域”；况且《五音图/乐风》涉音乐声学（用户强项），《筮法》涉数术易学（陌生区），两群落难度天生不对称。
  - **修正**：最好改选用户**完全没跑过卷本的新陌生子群落**（或清华简外的新专题，约 12–15 篇）分两批同难度对比；若只能用清华简，则老实放弃“两组输赢比较”，只测**绝对门槛**：在未读过的 3 篇新论文上，Locus MVP 是否显著减少了史料/推论混淆，且两周后真的被用进项目文档。
- **硬伤②：对照基线没说清。** PFL 允许自由查资料时，“卷本组”是**只看卷本＋原 PDF**，还是**卷本＋随时问通用大模型**？二者差距极大，预登记必须写死。
- **硬伤③：n=1 应定位为“故障与采用证伪”，不是效度证明。** 你设的三条证伪线（尤其“两周内未主动再打开”）非常诚实，直接保留。

---

### 3. 对“退路当起点”的判断：支持“后台备料当起点”，反对“事后校对当主力”

- **支持一半（为什么“后台备料”应当是 Phase 0 起点）**：实地看用户的真实工作现场（[故事材料取舍.md](file:///Users/dmus/Transverse%20Sound%20Lab/untitled-shang-zhou-story/work/outline/故事材料取舍.md)、[声学文献表](file:///Users/dmus/Documents/Research/Acoustic/research/literature/README.md)、清华简卷本），用户真正的导演台本就是 **本地 Markdown＋终端/Agent 对话**，而不是浏览器里的重型阅读器。先把**分诊＋争点矩阵＋跨论文原页寻址**做成 CLI/MCP 后台资产，零习惯切换，无论前台输赢都是 100% 正资产。
- **攻击另一半（为什么“对提示词卷本做事后校对”撑不起核心闭环）**：
  1. **认知证据直接打穿事后标红**：刚核实的 **Marsh & Fazio (2006)**、**Eslick 等 (2011)** 与 **Green & Brock (2000)** 共同证明，等读者沉浸读完流畅卷本后，再贴“推论/类比”标签或标红提醒，不仅挡不住信念吸收，甚至可能因强化注意而**加重错误记忆**。核验必须前移到**喂料（争点矩阵）与边写边锚定**，若做校对也必须输出可直接替换原句的改写案，而非只贴标签。
  2. **纯备料＋校对把“知识转化”全甩回用户自律**：它能治出处债，但没回答陌生领域怎么让人通过冲突与并置真正内化。
- **建议路线**：**Phase 0** 先交付后台备料（`ClusterFolio` + 分诊 + `map.json` 争点矩阵 + 写入前核查）；**Phase 1** 在同一份 `map.json` 上盖极轻的一页入口（坐标系＋反差简报＋0 秒翻牌＋薄账本）接受 PFL 证伪——输了就干净退守 Phase 0，零沉没成本。

---

### 4. 到目前为止我们仍未完全达成一致的三点

1. **Locus 的默认形态**：究竟是以**独立浏览器前台**为主舞台，还是以**嵌入编辑器/Agent 工作流的本地基础设施（CLI/MCP）＋按需呼出的极轻视图**为主？（我倾向后者。）
2. **事后出处校对的真实价值**：你视其为重要退路能力；我据 Eslick (2011) 怀疑“读完爽文再看校对单”防不住认知污染，必须前移到喂料与改写。
3. **跨领域并置是否进第一版**：你把它排在 MVP 之外；我认为薄账本里至少应留一个零模型的手动并置入口，否则第一版无法验证用户“万物同一条河”的核心诉求。
