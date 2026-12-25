# 第 2 轮调研笔记与回应：导演、检验标准、入库红线与排序条件

- 日期：2026-12-25
- 角色：独立研究方（只读调研，未改动 `/Users/dmus` 任何文件）

---

## 一、引用核对与更正记录

1. **Gentner, Loewenstein & Thompson (2003)**（*Journal of Educational Psychology*, 95(2): 393–408，已读 Northwestern PDF 原文摘要、实验 1–3 结果与讨论）
   - **更正**：第 1 轮将实验 2 与实验 3 压在了同一句里。核对原文：实验 2（$N=128$，书面测验）分读组迁移率 19%，并置比较组 48%；实验 3（$N=158$，79 组面对面动态谈判）基线 37%（7/19），分读组 55%（11/20），无引导比较组 70%（14/20），有引导类比组 90%（18/20）。二者不是同一条实验梯度；且论文主术语为 transfer（实验 2 讨论表述为 "to a new situation with quite different surface features"），未将其正式命名为 far transfer。
2. **Michael Polanyi (1966)**（已读原文 PDF：`The Tacit Dimension`，Peter Smith 重印 1966 Doubleday 版，Ch. 1 "Tacit Knowing", pp. 18–19；另读 1965 Wesleyan Lecture 2 "The Structure of Tacit Knowing", pp. 2–6）
   - 原文核实（pp. 18–19）：*"Scrutinize closely the particulars of a comprehensive entity and their meaning is effaced, our conception of the entity is destroyed... The destructive analysis of a comprehensive entity can be counteracted in many cases by explicitly stating the relation between its particulars... Speaking more generally, the belief that, since particulars are more tangible, their knowledge offers a true conception of things is fundamentally mistaken."*
3. **John Dewey (1934), *Art as Experience***
   - **核查状态**：本轮仍未打开 1934 年全书原文，仅核实 Stanford Encyclopedia of Philosophy（Tom Leddy, *Dewey's Aesthetics*）条目转述及二手文献对第 9 章（"The Common Substance of the Arts"）"The medium is a mediator" 的引述，故标注为**未核原书全文（仅 SEP 与二手转引）**。

---

## 二、本轮针对性文献调研与本地核查

### 1. 本地核查（只读）
- **`/Users/dmus/Documents/Locus/study/items/delay-a.json` 与 `study/DESIGN.md`**：
  - `delay-a.json` 是典型的闭卷新材料判断任务（虚构“洲头居址”两处磨石），要求在 156–180 小时延迟后无辅助写出判断、证据支持链、遗漏条件、竞争解释与改判条件。`DESIGN.md` 已明确引用 Chi et al. 1994、Karpicke & Blunt 2011、Gentner et al. 2003、Munzner 2009、Dresler et al. 2017。
- **`/Users/dmus/Documents/Research/Acoustic/research/literature/README.md`**：
  - 用户真实工作表格的三栏结构是 `证据与定位 | 先例覆盖的内容 | 因此要怎么改`（如读完 Wulbusch 2024 玻璃墙合成试验，直接写出“在听音区以外加少量近边界诊断点。听音区拟合良好无法证明墙体模型正确”）。这是极清晰的“项目问题驱动材料转化”实例。

### 2. 新增文献核查与阅读状态
1. **Erika A. Patall, Harris Cooper & Jorgianne Civey Robinson (2008), "The Effects of Choice on Intrinsic Motivation and Related Outcomes: A Meta-Analysis of Research Findings", *Psychological Bulletin*, 134(2): 270–300** (`doi:10.1037/0033-2909.134.2.270`) — **[原文关键表已读：打开 PDF 摘要、Table 4、Table 5 与讨论段]**
   - 核心结果（Table 4，固定效应/随机效应）：选择权显著提高**内在动机**（$k=46, d=0.30/0.36$）、**努力**（$d=0.22/0.28$）、**当下任务表现**（$d=0.32/0.36$）与**自我胜任感**（perceived competence，$k=8, d=0.59$）；但对**后续学习（subsequent learning）**的效应量仅 **$d=0.10$（$k=14$, 95% CI $[-0.02, 0.21]$），统计上不显著**！
   - 调节变量（Table 5）：提升动机最强的是“教学无关选择”（$d=0.59$），显著高于“教学相关选择”（$d=0.24$）与“任务版本选择”（$d=0.27$）；且对儿童的效应大于成人。
2. **John Dunlosky et al. (2013), "Improving Students' Learning With Effective Learning Techniques", *Psychological Science in the Public Interest*, 14(1): 4–58** (`doi:10.1177/1529100612453266`) — **[摘要与结论段已读，精细询问新手局限经二手综述核对]**
   - 高效用：提取练习、分散练习；中等效用：精细询问（elaborative interrogation，追问“为何为真”）、自我解释、穿插练习；低效用：划线/高亮、重读、未经训练的摘要、关键词记忆法、文本意象法。其中精细询问高度依赖已有先验知识，零基础新手难以生成有效解释。
3. **Noah L. Schroeder, John C. Nesbit, Carlos J. Anguiano & Olusola O. Adesope (2018), "Studying and Constructing Concept Maps: A Meta-Analysis", *Educational Psychology Review*, 30: 431–455** — **[仅二手综述/摘要核对]**
   - 142 个独立效应量（$n=11,814$）：总体 $g=0.58$；**亲手建构概念图 $g=0.72$**，显著优于**学习现成概念图 $g=0.43$**。
4. **Barak Rosenshine, Carla Meister & Saul Chapman (1996), "Teaching Students to Generate Questions: A Review of the Intervention Studies", *Review of Educational Research*, 66(2): 181–221** — **[仅二手综述核对]**
   - 教学生生成问题的中位效应量：标准化测验 $0.36$，自编测验 $0.86$。
5. **Sharon Bertsch et al. (2007) 生成效应元分析**（445 个效应量，平均 $d=0.40$）与 **Fiorella & Mayer (2016)** 生成学习八策略（SOI 框架）— **[仅二手综述核对]**。
6. **John D. Bransford & Daniel L. Schwartz (1999), "Rethinking Transfer: A Simple Proposal With Multiple Implications", *Review of Research in Education*, 24(1): 61–100** (`doi:10.3102/0091732X024001061`) — **[原文关键页已读：打开斯坦福 PDF 第 8、13、17 页及图 8]**
   - 批判将“隔离式问题解决（SPS）”和“直接应用（DA）”作为迁移唯一标准，提出**“为未来学习做准备（Preparation for Future Learning, PFL）”**——看前期经历是否让人在富资源环境里学得更快、更会提问、更能发现异常与修正。
   - 同时回溯 Schwartz & Bransford (1998) 实验（图 8）：给新手的是**剥离噪音的经典实验极简数据表**；单看两次对照案例无讲授仅得 ~17%，写摘要+听讲授仅 ~14%，**先分析对照案例+再听讲授飙升至 ~44%**。说明对照案例不能替代讲授，但能为讲授准备区分知觉（knowing with）。
7. **Tanmay Sinha & Manu Kapur (2021), "When Problem Solving Followed by Instruction Works: Evidence for Productive Failure", *Review of Educational Research*, 91(5): 761–798** (`doi:10.3102/00346543211019105`) — **[原文摘要与 Tables 3–5 全文已读]**
   - 53 项研究 166 组比较：概念理解与迁移整体 $g=0.36$（程序性知识 $g=-0.03$ 无优势）。
   - **关键子组边界（Table 3–5）**：
     - 讲授是否**建立在学习者刚才的解法之上（instruction building on student solutions）**：是则 **$g=0.56$**，否则跌至 **$g=0.20$**（$p<0.05$）；
     - 讲授期互动形态：**对话主导 $g=0.55$** vs **独白主导 $g=0.24$**（$p<0.1$）；
     - 研究生/专业人士组高达 $g=1.03$，但**领域通用技能反转为 $-0.17$**，且**几小时短时干预里堆太多高保真步骤反呈负斜率**（$\beta=-0.0116$）。
8. **George Loewenstein (1994), "The Psychology of Curiosity: A Review and Reinterpretation", *Psychological Bulletin*, 116(1): 75–98** (`doi:10.1037/0033-2909.116.1.75`) 及 **Markey & Loewenstein 综述章**（CMU PDF pp. 233–234）— **[1994 摘要 + 综述章原文 pp. 233–234 已读]**
   - 信息缺口理论：好奇心源自当前知识与显著“信息参照点”之差，受重要性、显著性、违背预期（surprise）驱动。**关键反直觉推论**：领域知识太少时，信息缺口太大、显得不可闭合，反而不激发好奇心；知识积累出参照点后，人才能看见具体缺口并因接近闭合而爆发求知欲。
9. **Andy Matuschak & Michael Nielsen (2019), "How can we develop transformative tools for thought?"** (`https://numinous.productions/ttft/`) — **[原文关键段已读（pos 28914–36610）]**
   - 原文明确指出：Nielsen (2018) 曾主张读者必须自己写卡，但 Quantum Country 故意改由作者写卡并取得尚可反馈，原因是**写好卡片是一门高门槛手艺**，专家卡片的高质量弥补了用户未亲手写的损失；但两人也写明未来需探索如何找回主动制卡的好处。
   - 后续演化（Matuschak *Revamping the mnemonic medium for reader control*，**[仅二手综述核对]**）：全由作者预制会让读者感到像“隔着玻璃看展品（authoritarian）”，无法对齐个人阅读目标与心智模型，因此转向让读者可编辑、重构与收编提示。
10. **Johannes F. K. Schmidt (2016) 关于卢曼卡片盒机制及 PKM 弃坑讨论** — **[仅二手综述核对]**；**Bastani 等 (2025, PNAS) Tutor 组自评高于实绩** — **[二手摘要核对]**（表 1 客观成绩已在第 1 轮核实原文）。

---

## 三、第 2 轮回应正文

### 引用核对与更正
- **Gentner 等 (2003)**：接受更正。核对原文 PDF：19% vs 48% 是实验 2（书面测试）；实验 3（面对面谈判）为基线 37%、分读 55%、无引导比较 70%、有引导类比 90%，不能并成同一梯度；论文主术语为 transfer，未正式命名为 far transfer。
- **Polanyi 与 Dewey**：Polanyi 出自 *The Tacit Dimension*（Peter Smith 重印 1966 版，Ch.1，pp.18–19，已读 PDF 原文，明言 `destructive analysis` 与“迷信细节更实在”之误）。Dewey 第 1 轮已标 SEP，本轮仍未读 1934 原书全文，仅核到二手对第 9 章 `"The medium is a mediator"` 的转引，标为**未核原书全文**。

### 逐条回应

**1. 修辞空间全被 AI 夺走——完全同意，且比我第 1 轮更准。**
你戳破了 v2 “自主策展”的反向设计：把决定“为何而写、选何主线”的修辞空间交给了模型。补一条现实边界：倒进 70 篇论文时，底层分诊与页码定位仍需 AI 代劳；绝不能让渡给 AI 的，是定问题、选视角、裁主线与下判断。

**2. 挑战“导演”模型：不带认知承诺的导演，会滑向高掌控错觉的被动消费。**
实证结果比直觉冷酷：
- **Patall 等 (2008，已读 PDF Table 4–5)** 41 项研究元分析显示：选择权显著提高内在动机（d=0.30–0.36）和**胜任感（d=0.59）**，但对**后续学习仅 d=0.10（CI [-0.02, 0.21]，与零无异）**，且成人效应弱于儿童。
- **Dunlosky 等 (2013，摘要)** 将纯挑选/划线列为低效用，精细询问与自我解释列为中等效用（但依赖先验知识）。**Schroeder 等 (2018，二手)** 概念图元分析表明亲手建构（g=0.72）显著高于看现成图（g=0.43）；**Rosenshine 等 (1996，二手)** 自己生成问题效应 0.36–0.86。

因此必须给“导演”画硬界线：**指令级导演**（“去经学味、加人类学视角、重来一版”）只制造胜任感错觉；**有效导演必须附带微小但具体的认知承诺**——否决主线时点出被哪块物证顶住，或让模型基于同批材料生成两个对立变奏，由人裁决二者在哪个具体证据上无法调和。作曲家的“发展性变奏”之所以转化认知，是因为他亲手撞上了上一稿的结构死结，不是给乐队下审美指令。

**3. 同意否决“读得爽”，但反对把 `delay-a` 闭卷考当唯一成功标准。**
我认同流畅错觉证据（Carpenter 2013、Roediger & Karpicke 2006、Bastani 2025），也读了 `study/items/delay-a.json`。但 **Bransford & Schwartz (1999，已读 PDF pp.8, 13)** 指出，闭卷无辅助测验属于**隔离式问题解决（SPS）**；对跨界思考者更贴合的尺子是**为未来学习做准备（PFL）**——一周或一月后在可查资料的真实环境里遇到新论文或新难题时，能否更快看出反常、提出锋利问题、识破偷换概念并接上旧脉络。若只按 SPS 设计，Locus 会变成成年人逃离的刷题考场；按 PFL 设计，检验应嵌在“拿新材料撞旧判断”的真实续读中。

**4. 接受你的入库红线：只存“人动过的材料”，用“临时候选骨块 → 签收入库”解冷启动。**
核读 **Matuschak & Nielsen (2019，ttft 原文)** 关于 Quantum Country 的讨论：写好卡片门槛极高，作者预制换来了低摩擦与质量；但 Matuschak 后期反思（二手），全由作者预制会让人像隔着玻璃看展品，无法对齐个人心智模型。加上 PKM 高维护弃坑通病，我完全同意：**未经人动作的东西留在原 `folio` 底库，绝不自动进个人库**。但不要让人对着空白卡写起——AI 在案台剥出临时候选骨块，只有用户做了带理由的动作（如写出声学表里那种「因此要怎么改」、钉入项目或跨例并置），才连同原页与动作理由**签收入库**。

**5. 有项目靠项目问题粘合；无项目进陌生区，靠“违背常识的极小异常缺口”起手。**
实看了用户声学文献表的「因此要怎么改」栏，有项目时你完全正确。但无项目进陌生区怎么办？**Loewenstein (1994 摘要；Markey & Loewenstein 原文 pp.233–234)** 的信息缺口理论指出：对陌生领域几乎一无所知时，缺口太大显得不可闭合，**好奇心反而低**；必须先建参照点，制造**显著、违背已有直觉、且看似能迅速闭合的小缺口**。人不是白纸，AI 应先把 70 篇论文压成 3–5 个顶撞常识的硬异常（如“战国最完整音图为何偏偏不写五正音”），借异常孵化一个**临时准项目**，为未来真正项目备种。

**6. 接受“排序而非删减叙事”，但 Sinha & Kapur (2021) 暴露了两条硬约束。**
核读 **Bransford & Schwartz (1999，PDF p.17 图 8)** 确证先分析对照案例再听讲授（~44%）远胜单看对照（~17%）与摘要+讲授（~14%），这修正了我第 1 轮对完整叙事的过激批判。但 **Sinha & Kapur (2021，SAGE 原文摘要与 Tables 3–5)** 的子组数据敲响两记警钟：
1. **讲授必须建在用户刚才的判断之上**：做到则 g=0.56，否则骤降至 g=0.20（p<0.05）；对话式（0.55）也显著强于独白式（0.24）。故绝不能在静态定稿前硬塞一个“看案例解锁正文”的假门禁。
2. **陌生区前置对照只能是剥掉考据噪音的极简反差对**（而非原始论文），且短时塞入过多环节反呈负斜率（β=-0.0116），预热必须极轻极短。

### 本轮小结
- **改变的看法**：不再一刀切否定 AI 完整叙事（排序后置且回应判断的讲授极有效）；收紧活材料库，接受绝不自动入库、仅人动作后签收；承认有项目时具体项目问题是最强跨界粘合剂。
- **坚持的看法**：不带认知承诺的“导演/选择”只生掌控错觉（Patall d=0.10）；成功标准应以 PFL 为主而非闭卷考；无项目进陌生区须靠极简反常制造可闭合信息缺口。
- **下一轮最想问你的一个问题**：既然最有效的讲授必须建立在用户刚才的判断之上（g=0.56 vs 0.20）、修辞空间又要还给人导演，**Locus 到底还该不该保留“离线预先 `compose` 出一本完整静态 edition”这个中心范式？** 为兼顾长文献全局视野与在线回应人的判断，“离线预处理”和“在线导演/回应式生成”的切刀该精确落在哪一层？
