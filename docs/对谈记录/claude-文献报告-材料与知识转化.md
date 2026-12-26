# 材料如何变成自己的知识：文献调研与 Locus 设计含义

标注：**[开]** 表示原文或全文已打开阅读，**[摘]** 表示只见到搜索摘要或片段。原始笔记在 `/tmp/material-lit/notes.md`。

## 1 知识陈述与知识转化

- **[开]** Bereiter, Burtis & Scardamalia 1988, *J. Memory & Language* 27:261–278（[PDF](https://eclass.uoa.gr/modules/document/file.php/PHS122/%CE%91%CF%81%CE%B8%CF%81%CE%B1/writing_composition/written_composition.pdf)）。p.263 指出：知识转化模型让内容生成服从两个问题空间。内容空间处理信念与逻辑一致，修辞空间处理作品要达成的目标。两边的目标会互相翻译成对方的问题：要“加强论证”就变成“找一个例子”，找例子的过程又可能改掉原信念，再回头改修辞目标。作者认为专家写作时报告的“意外与发现”就来自这种往返。
- 同文实验 1 用出声思维比较了 4、6、8 年级学生与成人：年长者构建的主旨更复杂，用时更长，六类问题求解动作能解释主旨的复杂度。实验 2 发现低年级学生写作时根本没有打算形成一个主旨。知识陈述时，内容只是按“脑中什么最显眼”的顺序取出。

**设计含义**：转化发生在“我要做成什么”这个修辞问题和材料之间的往返中。成品读本替读者解决了修辞问题，读者对这本书就只剩知识陈述。Locus 应把用户的意图（主旨、要做的作品、选用的镜头）作为一等对象，并让每个意图回推出一个内容问题：这个镜头需要哪些证据？哪些证据不合？

## 2 主动建构、生成效应与流畅错觉

- **[开]** Chi & Wylie 2014, *Educational Psychologist* 49(4)（[ERIC](https://files.eric.ed.gov/fulltext/EJ1044018.pdf)）。Menekse 等的四模式研究中，阅读、划线、解读图表、与同伴一起解读，学习成绩每升一级约高 8–10%。Gobert & Clement 1999 的结果是“由文本画图 > 写摘要 > 只读”。作者也写明了例外：对缺少相关图式的“涌现型”概念，ICAP 的预测可能不成立。
- **[摘]** Bertsch et al. 2007, *Memory & Cognition* 35:201–210（[Springer](https://link.springer.com/article/10.3758/BF03193441)）。汇总 86 项研究、445 个效应量，生成比阅读高 d≈0.40。
- **[开]** Chi et al. 1994, *Cognitive Science* 18:439–477（[PDF](https://education.asu.edu/sites/g/files/litvpz656/files/lcl/chideleeuwchiulavancher_2.pdf)）。14 名学生每读一行就被提示自我解释，对照组 10 人把文本读两遍。提示组进步更大，高解释者全部建立了正确的循环系统心智模型。
- **[开]** Roediger & Karpicke 2006, *Psychological Science* 17:249–255（[PDF](https://gwern.net/doc/psychology/spaced-repetition/2006-roediger.pdf)）。一周后，测试组回忆 56%，重读组 42%（d=0.83）。反复阅读组读了约 14.2 遍，对自己记得住最有信心（d≈0.54–0.61），延迟测验却最差。
- **[开]** Rozenblit & Keil 2002, *Cognitive Science* 26:521–562（[PDF](https://cogdevlab.yale.edu/sites/default/files/files/rozenblit%20&%20keil%20%202002.pdf)）。被要求写出逐步因果解释后，自评理解显著下降（η²=.54）。这种错觉在解释性知识上最强，在事实、程序、叙事上较弱。读完专家解释后，自评理解“大幅”回升，但这一步只是自评，没有测验。
- **[开]** Carpenter et al. 2013, *Psychonomic Bull. & Rev.* 20:1350–1356（[PDF](https://senate.illinois.edu/ep/ep130909article.pdf)）。讲者流畅时，学生预测自己学到更多（高估 .22，不流畅组 .03），实际回忆没有差别。
- **[开]** E. Bjork & R. Bjork 2011（[PDF](https://bjorklab.psych.ucla.edu/wp-content/uploads/sites/13/2016/04/EBjork_RBjork_2011.pdf)）：重读产生的熟悉感和知觉流畅会被误当作理解。
- **[开]** Bastani et al. 2025, *PNAS* 122(26)（[PDF](https://hamsabastani.github.io/education_llm.pdf)）。约 1000 名高中生参与。使用普通 GPT-4 时练习成绩 +48%，撤掉之后考试 −17%。带护栏的 GPT Tutor 组考试并未更好，学生却自认为显著更好。
- **[开]** Stadler, Bannert & Sailer 2024, *Computers in Human Behavior*（[PDF](https://epub.ub.uni-muenchen.de/125262/1/1-s2.0-S0747563224002541-main.pdf)）。91 名大学生，用 LLM 查资料的组认知负荷更低，最终论证质量也更差。
- 反证 **[摘]**：Xie et al. 2018 的元分析（25 篇文章，3135 人）发现，故意把字体做得难读对学习无效（[ERIC](https://eric.ed.gov/?id=EJ1186638)）。

**关键检验**：“打磨好的流畅文本制造理解错觉”有间接但一致的支持：Carpenter、Roediger、Bastani 的结果都显示判断上升而学习没有上升。Rozenblit & Keil 进一步指出，错觉在因果机制类解释上最强，而 Locus 的“拉远镜头”正好产出这类解释。没有研究直接测过“AI 编排的精美读本”。

**设计含义**：难度应来自生成和取舍，排版本身保持清楚。流畅的成品应排在读者自己的尝试之后，不应先给。

## 3 材料与手艺

- **[开]** Dewey 1934《Art as Experience》第 3 章（[marxists.org](https://www.marxists.org/reference/subject/philosophy/works/us/an-experience.htm)）。经验由“做”与“受”两相构成。艺术家按自己的兴趣做了选择、简化、删节、浓缩，观者也必须按自己的视角和兴趣把这些操作走一遍，否则只是“认出”而没有“知觉”。Dewey 写道，接受性并非被动。
- **[开]** C. Wright Mills 1959《On Intellectual Craftsmanship》（[PDF](https://adht.parsons.edu/designstudies/wp-content/uploads/2012/06/On-Intellectual-Craftsmanship.pdf)）。独立研究数年后，人们多半是按自己的主题读许多书的片段，所以笔记“并不公允地代表所读之书”，而是为自己的项目所用。维护档案本身就是智识生产。具体做法是：把原本不相干的文件夹倒出来混在一起重新分类，借此放松想象。另外两个技巧是对关键词保持游戏态度，以及去想所研究对象的极端和反面。
- **[开]** Schön 1992, *Knowledge-Based Systems*（[PDF](https://creativetech.mat.ucsb.edu/readings/Schon1992_Article_DesigningAsReflectiveConversat.pdf)）。设计是“看—画—看”的循环。草图会对设计者“回话”，所以本来是次要的东西可能变成主要的东西。
- **[开]** Ingold 2010, *Cambridge J. Economics* 34(1):91–102（[文本](https://aesthetic.computer/assets/papers/readings/text/Ingold-2009-Textility-of-making.txt)）。Ingold 反对“形式强加于材料”的质料形式论，主张“跟随材料”。他强调跟随是主动的，像猎人追踪那样持续调整方向。
- Sennett 2008：只核对了[目录](https://drupal.yalebooks.yale.edu/sites/default/files/files/TOC/sennett_craftsman.pdf)，第 4 章是“Material Consciousness”，第 8 章是“Resistance and Ambiguity”，正文未读。

**设计含义**：材料必须能被用户亲手取舍、裁剪和重排，而且会回话。系统替用户做完选择与浓缩，就拿走了 Dewey 所说的那些操作。

## 4 作曲家处理材料

- **[开]** Grove 词典“Grundgestalt”条目（[PDF](https://www.davidbardschwarz.com/pdf/grundgestalt.grove.pdf)）。Schoenberg 的“发展性变奏”是让基本动机的特征不断变化，既避免单调重复，又生出能满足新功能的动机形态。连过渡段和终止式都由此而来。
- **[开]** Stravinsky《Poetics of Music》第 3 讲（[PDF](https://monoskop.org/images/6/64/Stravinsky_Igor_Poetics_of_Music_in_the_Form_of_Six_Lessons.pdf)）。面对“一切皆可”，他感到恐惧，靠音阶的七个音这种有限而具体的材料才安定下来。他写道，只能在有抵抗的基础上建造，约束越多，越自由。
- **[开]** 波士顿大学 Beethoven Center（[页面](https://www.bu.edu/beethovencenter/i-sources-of-knowledge-of-beethovens-compositional-procedures/)）。草稿本里多是单行乐思，从短小的“概念草稿”到长的“连续性草稿”，研究者也在问他是否回头翻用旧草稿。Cooper 1990 与 Lockwood 的著作只见到简介 **[摘]**。

**一般机制**：先固定一小份有限的材料，在约束下做许多变换，再把各个版本保留下来、回看。

## 5 思维工具

- **[开]** Engelbart 1962（[网页](https://www.dougengelbart.org/pubs/augment-3906.html)）。他把能“自由而快速地修剪、扩展、插入、重排”符号当作增强的基础，并描述了早期反复变动的“暂定论证链”。
- **[开]** Matuschak & Nielsen 2019（[网页](https://numinous.productions/ttft/)）。Quantum Country 在文中嵌入 112 道题。复习 6 次后，平均每题“已证实保持”约 54 天，总复习约 95 分钟，阅读约 4 小时。Nielsen 原本主张卡片要自己做，因为做卡片本身就是理解。QC 违反了这一点，作者说初步反馈“尚可”，理由是普通用户做不出好卡片。他们也记录了用户只凭“Who…?”这个句式就复述答案的失败。
- **[开]** Matuschak 2019《Why books don't work》（[网页](https://andymatuschak.org/books/)）。书和讲座隐含“传输论”，把计划、执行、监控全部的元认知工作都留给读者。元认知是动态的，会随读者自己的理解变化。
- **[开]** Luhmann 1981《Communicating with Slip Boxes》（[英译](https://luhmann.surge.sh/communicating-with-slip-boxes)）。沟通的前提是双方能让对方意外。卡片用固定编号，不按主题分类，因为按主题分类会把人锁在几十年前定下的大纲里。卡片盒要几年才达到临界规模，在那之前只是取回所放内容的容器。著作不是从卡片盒里抄出来的。
- **[开]** Warburg《Mnemosyne》（[Cornell](https://warburg.library.cornell.edu/about)）。最后一版有 63 块黑布面板，他在漫长的增删组合中反复排布照片。全部 971 张图大多没有标题。

**设计含义**：系统应当是会让人意外的对话伙伴，而不是把结论交出来的作者。

## 6 让陌生领域变成自己的

- **[开]** Gentner, Loewenstein & Thompson 2003, *J. Educ. Psych.* 95:393–408（[PDF](https://groups.psych.northwestern.edu/gentner/papers/GentnerLoewensteinThompson03.pdf)）。比较两个案例的迁移效果明显好于分别学两个案例，比较支持越多，迁移越多。**[摘]** Gick & Holyoak 1983 的结果一致：描述两个类比物的相似之处时会顺带归纳出图式，图式质量能预测迁移。
- **[开]** Schwartz & Bransford 1998, *Cognition & Instruction* 16:475–522（[PDF](https://aaalab.stanford.edu/papers/time_for_telling.pdf)）。先分析对照案例再听讲座，一周后的预测成绩胜过三种对照：读别人写好的区别再听讲、写摘要再听讲、分析两遍案例但不听讲。作者的结论是，学生有了足够分化的知识之后，讲授才有用武之地。
- **[开]** Bransford & Schwartz 1999, *RRE* 24（[PDF](https://aaalab.stanford.edu/assets/papers/earlier/Rethinking_transfer_a_simple_proposal_with_multiple_implications.pdf)）。他们把迁移重新定义为“为未来学习做准备”，即借助资源学新东西的能力。
- **[摘]** Sinha & Kapur 2021, *RER*：53 项研究，先解题后讲授优于先讲后解，g=0.36。**[摘]** Barnett & Ceci 2002：远迁移的争论一个世纪进展有限。**[摘]** Posner et al. 1982：概念转变需要对旧观念不满，新观念要可理解、可信、有成果。

**设计含义**：对陌生领域的大量文献，要用对照让用户自己找出区别，然后再“告诉”。

## 7 个人项目作为组织者

- **[开]** Pichert & Anderson 1977, *J. Educ. Psych.* 69:309–315（[PDF](https://www.ideals.illinois.edu/items/17804/bitstreams/63883/data.pdf)）。一个观念相对于读者视角的重要性，决定了它会不会被学进去，以及一周后能不能回忆起来。
- **[开]** Dochy et al. 2003, *Learning & Instruction* 13:533–568（[PDF](https://cris.maastrichtuniversity.nl/ws/files/3467617/guid-fb802e99-8b0c-4d17-a155-e3918fd83c99-ASSET1.0.pdf)）。PBL 对技能有稳健的正效应，对知识有负向趋势但不稳健。PBL 学生学到的知识略少，记住得更多。
- **[开]** Papert & Harel 1991（[PDF](https://pirun.ku.ac.th/~btun/papert/sitcons.pdf)）。学习在构建一个“公共实体”时最顺利，无论是沙堡还是关于宇宙的理论。

**设计含义**：用户的问题和作品是阅读的过滤器，所以应该在读之前就把它们问出来。

## 综合：什么让材料变成自己的知识

| 机制 | 人必须做的 | 工具可以促成的 | 工具会妨碍的 | Locus 的具体后果 |
|---|---|---|---|---|
| ① 带着自己的问题读（Pichert；Mills；Dewey） | 先说出“我要用它做什么” | 把问题或作品作为入口，按它重新标出重要性 | 用一种通用的“重要性”替所有人选好 | `compose` 前先问用户的项目或问题。微证据的排序跟着问题走，可以随时换视角重排 |
| ② 自己取舍与框定（Dewey；ICAP；Chi 1994；Nielsen 自制卡片） | 选镜头，留证据，说明为何留下 | 给出候选和代价（例如“选了这个镜头就会丢掉哪些证据”） | 预先浓缩，替用户选出“关键证据” | 默认入口改为工作台，用户导演镜头和证据；成品读本降为可选的一种输出 |
| ③ 并置与比较（Gentner；Gick & Holyoak；Warburg） | 找出多个案例或解释的共同结构与差异 | 并排呈现，提示“共同点是什么” | 只给一个连贯答案 | “多种完整解释”并列时，先请用户写出它们的分歧点，之后才显示系统的对照 |
| ④ 重排与意外（Mills；Luhmann；Schön；Engelbart） | 拆开、混合、重新分组 | 片段用稳定 ID，保留排布历史，主动推出与用户框架冲突的片段 | 按主题自动归档；只推荐印证用户的内容 | 证据卡片固定编号、可自由排布，每次排布存成版本。Concept Travel 优先推“反例” |
| ⑤ 在有限材料上变奏（Stravinsky；Schoenberg；Beethoven） | 选一小组“动机”，反复变换 | 提供变换算子：拉远、反转、取极端、换作品对照 | 无限候选和无限生成 | 允许用户钉住少量核心证据（例如 5–7 条），镜头作为变换作用在它们上面 |
| ⑥ 先尝试，后被告知（Schwartz & Bransford；Kapur） | 先自己解释或排一遍 | 把成品解释放到尝试之后揭示 | 先给答案 | 系统的拉远解释放在“我先讲一遍”之后展开 |
| ⑦ 诚实校准（Roediger；Rozenblit；Carpenter；Bastani） | 不看原文复述机制 | 把用户复述与出处层对照，标出空缺 | 用流畅文本和“已读”进度制造掌握感 | 复述只用来标出与 `source`/`note` 的差距，不打分，也不把结果写成人测结论 |

## 张力：什么时候精良的解释文本是对的

- **新手需要连贯文本**。McNamara et al. 1996 **[摘]** 发现低知识读者受益于连贯文本，高知识读者反而受益于连贯性低、迫使他们补推的文本。Kirschner, Sweller & Clark 2006 **[开]**（[PDF](https://cbmt.franciscan.edu/wp-content/uploads/sites/32/2021/07/Kirschner-et-al.-2006.pdf)）指出，指导的优势要等学习者有足够先备知识、能“内部指导”时才消退。Kalyuga et al. 2003 **[开]**（[PDF](http://lexiconic.net/pedagogy/2003-Kalyuga_et_al.pdf)）称之为专长逆转：对新手有效的方法，对较有经验的人会失效甚至起反作用。ICAP 对缺少图式的概念也可能不成立。
- **讲授有它的时机**。Schwartz & Bransford 表明，好的讲解在学习者做过区分之后效果最好。QC 用作者写好的卡片也“尚可”，因为新手不会出题。
- **结论（推论）**：精良叙事在以下三种情况合适：(a) 刚进入陌生领域时作为定向地图；(b) 用户尝试之后作为“讲授时刻”；(c) 目标是浏览或享受而非使用。在以下三种情况它会阻碍转化：(a) 用户对材料已有背景（Locus 的输入本来就是用户自己的 deep-reading 档案，这让专长逆转更可能出现）；(b) 它替用户做了选择和框定；(c) 它被当作解释的替代品。设计上可以让预消化程度随作品和章节可调，并随使用逐步减少。

## 未核实或仅见摘要的说法

- Gick & Holyoak 1980/1983 的具体数字（1983 年的 PDF 是扫描件，只有摘要）；Slamecka & Graf 1978、Chi 1989、Kapur 2008/2016 原文未打开。
- Bertsch 2007 的 d=.40、Sinha & Kapur 2021 的 g=.36、McNamara 1996、Paik & Schraw 2013、Xie 2018 及 Weissgerber 2021 的批评：均只见摘要。
- Menekse 2013 的“每级约 8–10%”转引自 Chi & Wylie，原文未开。
- Posner 1982（PDF 为扫描件）、Barnett & Ceci 2002、Vosniadou（未检索）、Alter & Oppenheimer（未打开）。
- Sennett 的正文、Polanyi “we can know more than we can tell”（只见摘要）、Lévi-Strauss 的 bricolage（只见二手博客）、Ingold《Making》2013、Dewey 的“材料与媒介”区分（相关章节未读）。
- Beethoven：Cooper 1990 与 Lockwood 著作的内容未读；BU 页面的作者未确认。
- Warburg 面板“被拍摄过三次”只来自 Warburg Institute 页面摘要。
- Quantum Country 的“已证实保持”是系统内指标，没有对照组。
- 没有研究直接比较“AI 编排的成品读本”和“用户导演框架”。项目所有者的观察是 n=1，需要按 `study/` 的协议用真人测试。

## 附：与 Neon 第 1 轮立场的交叉核对
- Gentner et al. 2003 的数字已在原文核对：实验 2 中，比较组 48% 迁移，分别学习组 19%（χ²=11.85，N=128）。“90%”出自实验 3 的引导类比组（面对面谈判，18/20），同一实验中无引导的比较组为 70%。三个数字来自两个实验，不是同一条梯度。论文措辞是“迁移”，没有专门说“远迁移”。
- Bastani 2025 的 +48% / −17% 与本报告一致。
- 本报告未核实：Lee et al. 2025 CHI 的 β=−0.69；Dewey“原料 vs 媒介”的区分（本报告只读了第 3 章）；Polanyi pp.18–19 的“破坏性分析”；Meyer & Land 2005 的门槛概念。
