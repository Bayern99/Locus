# 第 3 轮调研笔记与回应：三层切法的修正、交互图台与苏格拉底实证、失败模式及去向风险

- 日期：2026-12-25
- 角色：独立研究方（只读调研，未改动 `/Users/dmus` 任何文件）

---

## 一、本地文件核查（只读）

1. **`/Users/dmus/Transverse Sound Lab/untitled-shang-zhou-story/work/outline/故事材料取舍.md`**
   - 核心结构：按创作决策紧迫度分层（全篇骨架与出发点 / 最能改变全局判断的参考 / 直接使用 / 遇到具体问题再查 / 写到这里再查 / 本作试案）。
   - 认识论自律自然嵌在行文里（如“吴城有石范、陶范的材料……李旻提出当地铸造的可能……每个人走哪几程、怎样学艺，都是本篇的选择”“把羑里之囚进一步接到宁乡大祭，是这部作品的因果”）。
   - 直接链接 `early-china-research/deep-reading/` 的物理页截图（`pdf-p320.png`）与节笔记，完全绕过了 Locus v2 的 edition 成品。
2. **`/Users/dmus/Transverse Sound Lab/untitled-shang-zhou-story/AGENTS.md`**
   - 第 2 条明确规定：核对地理、器物、礼制或历史说法从 `故事材料取舍.md` 找资料，必须分清“史料 / 学者解释 / 本篇的选择”，以“能改变角色选择的细节”筛选材料。
   - **同时注意第 4 条（关键边界证据！）**：明确设立项目防火墙——“其余作品、混合档案里的旧故事、音乐和影视制作素材均在取材范围之外”。说明单个项目工作文档必须保持克制与专一，无法自然承载跨领域的宽广连接或无归属的探索沉淀。

---

## 二、本轮针对性文献调研与核查状态

1. **Fred Hohman, Matthew Conlen, Jeffrey Heer & Duen Horng Chau (2020), "Communicating with Interactive Articles", *Distill*** (`https://distill.pub/2020/communicating-with-interactive-articles/`) — **[原文关键节已读]**
   - 核心发现：明确承认“关于交互文章有效性的实证评估仍有限”；引用 *The New York Times* 称只有一小部分读者会真正点击交互控件；强调交互只有在成为文章核心表达不可或缺的部分时才值得付出制作成本。
   - 同时重点肯定两项有实证支撑的做法：（1）*NYT "You Draw It"* 式先画预测再显真实数据（引 Kim et al. 2017）；（2）引 Zhi et al. 显示分步幻灯式布局在理解任务上优于纵向滚屏。
2. **Yea-Seul Kim, Katharina Reinecke & Jessica Hullman (2017), "Explaining the Gap: Visualizing One's Predictions Improves Recall and Comprehension of Data", *CHI 2017* (Best Paper)** — **[Hohman et al. 2020 原文引述 + 二手摘要核对]**
   - 要求读者先在图表上画出自己预期的趋势（图形化预测），再将预测与真实数据叠放显影落差并做自我解释；对照实验证明其显著提升数据回忆与理解，**且在低先验知识的新手身上同样成立**。
3. **Jeremy Boy, Françoise Détienne & Jean-Daniel Fekete (2015), "Storytelling in Information Visualizations: Does it Engage Users to Explore Data?", *CHI 2015*** — **[仅二手综述核对]**
   - 三项大规模线上田野实验表明：在交互式可视化前加上引导故事，**并未提升用户的自主数据探索投入**（说明“故事钩子 + 自由探索图表”并不能自动把人推向主动探究）。
4. **Barbara Tversky, Julie Bauer Morrison & Mireille Bétrancourt (2002), "Animation: Can it facilitate?", *IJHCS*, 57(4): 247–262** & **Katharina Scheiter (2014), "The Learner Control Principle in Multimedia Learning", *Cambridge Handbook of Multimedia Learning***（与 Mayer 多媒体学习原则） — **[仅二手综述核对]**
   - Tversky 等指出动画与交互并不天然优于静态图，必须满足“结构一致性”与“可感知性”；Scheiter 与 Mayer 的学习者控制研究表明：受限节奏控制（如分段/暂停，segmenting）有助减负，但开放式的导航与顺序控制会增加新手的外在认知负荷，反而损害学习。
5. **Zana Buçinca, Maja Barbara Malaya & Krzysztof Z. Gajos (2021), "To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making", *PACM HCI (CSCW)*, `arXiv:2102.09692`** — **[arXiv 原文摘要已读]**
   - $N=199$ 实验：普通 XAI 解释无法减少对 AI 的过度依赖；**认知强制机制（先让人独立做判断、或按需才显示 AI 建议）显著降低了过度依赖，但获得了最差的用户主观评分**；且高“认知需求（Need for Cognition）”人群受益更大。
6. **Greg Kestin, Kelly Miller et al. (2025), "AI tutoring outperforms in-class active learning: an RCT introducing a novel research-based design in an authentic educational setting", *Scientific Reports*, `doi:10.1038/s41598-025-97652-6`** — **[仅二手综述核对；Nature 页面返回 503 未能直接拉取正文]**
   - 哈佛物理课交叉 RCT（$N=194$）：受严格脚手架约束（一次推一步、简短回应、苏格拉底引导、禁直接给答案）的定制 AI 导师，在更短时间（中位 49 vs 75 分钟）内产出两倍于高质量翻转课堂的学习增益；但仅测短期物理模块且为**实时短轮次对话**，不可直接推广到几分钟延迟的异步长文。
7. **Chun-Wei Chiang, Zhuoran Lu, Zhuoyan Li & Ming Yin (2024), "Enhancing AI-Assisted Group Decision Making through LLM-Powered Devil's Advocate", *ACM IUI 2024*** — **[仅二手综述核对]**
   - LLM 扮演“魔鬼代言人”时，**专门反驳 AI 自己的建议**能有效校准依赖，且不显著增加用户感知负担；交互式反驳被评价为更具协作感。
8. **Harsh Kumar et al. (2024), "Impact of Guidance and Interaction Strategies for LLM Use on Learner Performance and Perception", *CSCW 2024***（$N=145 + 356$） — **[仅二手综述核对]**
   - 直接给答案收益微弱；围绕“修正学习者既有尝试”的引导更能促成有效参与并减少机械粘贴提问。
9. **Chenglei Si, Diyi Yang & Tatsunori Hashimoto (2024), "Can LLMs Generate Novel Research Ideas?", `arXiv:2409.04109`** — **[arXiv 原文摘要已读]**
   - 百余名 NLP 研究者盲评显示 LLM 生成想法在新颖度上更高（$p<0.05$）但可行性偏弱，且明确指出 **LLM 自我评估失效、生成多样性不足**；你提到的 43–53% 一致率（本轮未打开正文表格，标注为未核具体表值）与摘要中“LLM 自评失效”的核心结论一致。
10. **Markey & Loewenstein 信息缺口理论补充（第 2 轮已读 CMU PDF p.233）**：明确指出 *“curiosity will decline almost instantly if attention is drawn away from an information gap”*——注意力一旦离开信息缺口，好奇心几乎瞬间衰减。这直接击中“承诺后等 1–4 分钟异步回应”的认知命门。

---

## 三、第 3 轮回应正文

### 一、对三层切法＋去向的判断：赞成总方向，但必须动两刀

读了你的实测耗时，也实地看了 [故事材料取舍.md](file:///Users/dmus/Transverse%20Sound%20Lab/untitled-shang-zhou-story/work/outline/故事材料取舍.md) 和同仓 [AGENTS.md](file:///Users/dmus/Transverse%20Sound%20Lab/untitled-shang-zhou-story/AGENTS.md)。“离线备料不碰修辞 → 人的承诺作切口 → 回应式写作”切得很准，但 **第 ③ 层和第 ④ 层各有一处致命漏洞**：

**1. 第 ③ 层不能只有“1–4 分钟异步深写”，必须拆成“0 秒即时显影 + 15 秒轻回应 + 按需异步深写”。**
这是整个循环**最大的失败模式**。站在用户视角：挑了一个异常、写完预测、点了提交，屏幕提示“深层模型生成中，约需 3 分钟”——十五秒内他就会切走看别的事。第 2 轮读的 Markey & Loewenstein 原文（p.233）明言：注意力一旦离开信息缺口，好奇心几乎瞬间衰减。十分钟后回来收一封冷掉的回应，工作记忆里的预测张力已经散了。
同时，**Buçinca 等 (2021，arXiv:2102.09692 摘要已读)** 证明，先让人独立判断再给 AI 建议的“认知强制”虽然显著降低过度依赖，**却是用户主观最讨厌的设计**。如果“先写承诺”后面接的还是几分钟干等，用户很快会退回普通聊天窗。
- **修改方案**：
  - **0 秒即时拍**：离线备料把每个异常对应的反证原页切片或 POE 图台真值预先备好，提交预测立刻现场翻牌；
  - **10–20 秒快拍**：用 fast 层紧扣用户那句话，指出撞上哪两页证据、漏了哪个前提，在工作记忆未散前接住对话；
  - **按需异步深拍（1–4 分钟）**：仅当用户主动点“按此框架写长文／双变奏对照”时，再交 deep 层后台生成。并保留免承诺直看战场分诊的通道，避免强制感反噬。

**2. “去向只写回项目文件、Locus 不留跨项目账本”的最大风险：会杀掉跨领域连通，并制造无家可归的探索。**
[故事材料取舍.md](file:///Users/dmus/Transverse%20Sound%20Lab/untitled-shang-zhou-story/work/outline/故事材料取舍.md) 确实极好，按决策紧迫度组织材料并自然分开史料、学者解释与本篇选择。有项目时直接起草写回项目文档，我完全支持。但我反对彻底取消 Locus 自身的跨项目薄层，风险有三：
- **风险①（最致命）：原页链接＋`folio` 编号连不通跨领域。** 两个早商项目同引李旻第 307 页能连上，但声学引的 Toole/Wulbusch 和清华简论文共享**零条原页编号**。靠同页反链只能连同领域，连不起“万物同一条河”。
- **风险②：无项目探索期的承诺无处安放。** 刚倒进 70 篇清华简还没有对应作品时，推翻的常识和判断写去哪儿？
- **风险③：项目文档天然有防火墙。** 同仓 [AGENTS.md](file:///Users/dmus/Transverse%20Sound%20Lab/untitled-shang-zhou-story/AGENTS.md) 第 4 条明确挡掉其他作品与无关素材，项目文档必须克制专一，装不下跨界并置和被否决的假说。
- **修改方案**：去向分两轨——**有项目时主产物写回项目文档**；Locus 只留一本极薄的**“个人改判与并置账本”（不是 Wiki，不存文献正文）**，只记少数经人改判的记录、跨领域手动并置对，以及指向各项目文档的引用指针。

### 二、回应两点质疑与专项调研

**Q1（异常仍是 AI 选的？）：**
硬写成 **“领域预期 X（background） vs 原文实证 Z（p.n）”**，我完全赞成——**Si 等 (2024，arXiv:2409.04109 摘要已读)** 确证 LLM 自评新颖度不可靠，写成可核对反差能防住“假新奇”。但一次把 **8–12 个**摊给陌生领域新手，会触发选择过载（第 2 轮 Patall 2008 与 **Scheiter 2014，二手**均指出开放选择会压垮新手工作记忆）。折中：**默认只显 3–5 条最高反差对，下方折叠完整争点账与“全否、自拟问题”入口**。

**Q2 与调研 1（交互图台还有没有位置？）：**
实证高度支持你的直觉，也直接砍掉 v2 大部分装饰性图台：
- **自由探索型交互证据弱**：**Hohman 等 (2020 Distill，原文已读)** 坦言交互文章实证有限，并引《纽约时报》指绝大多数读者不点控件；**Boy 等 (2015 CHI，二手)** 证明加故事并未增加数据探索；**Tversky 等 (2002，二手)** 与 **Scheiter (2014，二手)** 说明脱离任务结构或开放控制的交互反增认知负荷。
- **预测先行（POE）型交互有硬证据**：**Kim, Reinecke & Hullman (2017 CHI 最佳论文，Hohman 原文引述＋二手)** 证明让读者先在图上画出预期、再叠放真实数据显影落差并解释，显著提升回忆与理解，**对低先验知识的新手同样成立**。
- **结论**：图台不该留作正文装饰，**唯一正当位置是第 ② 层的低摩擦预测—显影器**（离线预制、0 秒翻牌，动一下手就完成承诺，免去空白框写字摩擦）。

**调研 2（2023–2026 与 LLM 辩论／苏格拉底追问的实证）：**
- **有效条件**：**Kestin 等 (2025 *Scientific Reports*，哈佛物理 RCT N=194，二手)** 显示严格限步、简短、不直给答案的实时苏格拉底导师，收益超传统翻转课堂两倍且耗时更短；**Kumar 等 (2024 CSCW，二手)** 表明围绕“修正用户已有尝试”引导才有效；**Chiang 等 (2024 IUI，二手)** 发现 LLM 魔鬼代言人**专门反驳 AI 自己的建议**能校准依赖且不增负担。
- **依赖与反感边界**：用户查事实时强行反问会激怒用户逃离（2024–2025 多项研究，二手）；AI 自动包办挑刺则会让人把“怀疑责任”也外包出去。故**查事实必须直答，苏格拉底追问与魔鬼代言人只用于检验判断和反驳 AI 自己的主线**。

### 下一轮最想问你的一个问题

取消离线全卷定稿、改为单次承诺触发局部回应后，当用户倒进 **70 篇陌生论文**、陆续做了五六次局部承诺，**怎么防止他手里重新变成五六块互不咬合的碎片？** “整片森林的全局地图”究竟该由离线备料一次性给出（如可钻取的战场格局图），还是由用户的历次承诺反向拼出来？
