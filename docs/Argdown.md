# Argdown 怎样把局部推理放回全局

Argdown 最值得继承的设计，是让**一条推论可以单独查看、质疑和复用**。它把命题、命题在不同地方的表述、完整论证、论证内部的推论分开。全图可以只呈现争点，进入局部时仍能看见某个问题究竟出在原材料、共同前提，还是连接它们的推理。对 memory-palace，这意味着把一条可回原书、可受质疑的推论作为复用单位。读者换问题时，可以用同一组材料追踪另一条推导，或比较它适用的范围。[^syntax]

## 从最初的设计到现在的实现

Christian Voigt 在 2014 年介绍的 Argdown，本来用于在线讨论。一个人的自由书写可以带上多条理由，缩进表达局部层次，标题供其他地方引用。同期的 DIO 原型还试过把局部正反理由放在可展开的容器里。箭头密集时，阅读顺序不明，屏幕也容易被图横向撑满。容器可先显示局部，聚焦一项后再显示该项的多条联系。论文把这些界面取舍列为尚需实证的假说。2018 年的发布说明进一步明确了纯文本可修改、比较版本，呈现可由独立流程完成的思路。[^origin] [^launch] [^grammar]

| 设计 | 源码怎样做 | 用到单部作品时的取舍 |
| --- | --- | --- |
| 同一命题可在多处出现 | 把一次表述和命题等价类分开。名称表示重构者认定等价，文本长得一样并不足以归并。原文位置、关系出现位置与推论出处各可定位。[^model] | 一条认识保留各次原文位置。合并前比对年代、地点、主语、条件和措辞强度。只部分相同的认识保留各自身份，并写明重合在哪里。 |
| 前提合起来才能支持结论 | 论证可用摘要起步，逐步展开到每步的前提和结论。`uses` 可指定参与某步的前提。推论对象带来源位置，也能单独成为质疑的目标。[^model] [^explode] | 把共同前提放在同一步里。两项都必需时，撤掉一项后该步失去这条理由。另一路独立理由仍可保留。区分「材料或前提有问题」「推论走得太远」和「另一项材料指向相反结论」。 |
| 局部能成为下一步的理由 | A 的主结论与 B 的前提被归到同一命题时，图可派生 A 对 B 的支持。严格模式还区分单向的论争支持或攻击，与命题间的蕴涵、反对和矛盾。质疑推论在模型里有专门目标，简图可投影到整个论证。[^derive] [^transform] [^map] | 跨章节的关键桥梁要显示两端分别在做什么，连线可展开到具体语句和中介前提。史料之间常是部分支持、范围限制或竞争解释，不能把弱支持升格为蕴涵。 |
| 一份论证有多种读法 | 解析、建模、选图与输出分开。默认保留重点，可移除孤立项。也能用配置展开多步论证，或按标题、标签重组。[^pipeline] [^selection] [^views] | 统一保存推论，形式随读者任务改变。例如围绕缺失前提用聚合图，比较预测与观察用表，时间是决定因素时用分期并排。视图应让人知道哪些依据折叠了，并可回到同一处原文。 |

## 两个例子改变了什么

**同一个「反对」可以改变完全不同的事。** 在教程的国家审查辩论中，言论自由是否绝对，会改变一条反对审查的前提。影视暴力与行为的争论，针对的是另一条赞成审查所使用的因果前提。即便一个因果判断站住，规范性前提和例外仍需各自解释。案例的默认图把经验因果上的质疑画向整个影视暴力论证。展开后才看得出原来隐去的共同前提，以及反向因果解释自己所需的假定。读者因而能问「这条质疑打掉了哪一步，还有哪条理由可以独立使用？」这里只分析案例如何组织论证，未核定其中的实证与规范判断。[^censor] [^tutorial]

**能解释同一观察的理论，还要过区分检验。** Gregor Betz 对赛麦尔维斯研究所做的教学重构，把流行影响、检查创伤和尸体物质污染三个假说放在同一组观察前。第一与第二病区存在差异，三种假说各加不同的辅助条件就都能推出差异。时空分布缺少预期的波动，以及消毒下的变化，才提供进一步比较的机会。代码还暴露了一个值得保留的核查题。消毒论证最后的明写前提只推出「第一病区少一些人患病」，却直接接到「两病区发病比例相同」这条观察。要推到相等，还缺比较基数与效应量。这是对重构文本的核查，并不判定历史研究的结果。对作品研读，比较表应能展开到中介条件，并分别显示解释成功的范围、仍缺的证据、什么新材料能区分两种读法。[^semmelweis] [^washing] [^kitmap]

## 哪些部分可以交给模型

可以让模型根据现有节笔记和原页重建一条候选路径，再换一个解释检读相同原文，找一处读法会分歧的观察，并据此决定最适合的表示形式。关键是把补写的隐含前提、作者所说的话和读者自己的新解释分开记录。如果只做术语对应或段落连线，模型可以制造很多看似丰富的联系，却没有增加可以查证的理解。一个有效的跨章连接应该至少改变一条判断的适用范围、给出一个能区分读法的观察，或揭开前面没看到的共同前提。

Argdown 的局部规则只从已标关系与命题用法派生连线。文档明确指出，即使严格模式也会容许显式关系与派生关系不相容。图能生成、引文能定位、推论有证据、读者学会迁移，是四项不同的检查。Betz 与 Richardson 后续的 DeepA2 研究同样把推理自身成立与忠实解释原文分开衡量，也试过根据初步解释回读原文、再修订解释。其单条生成路径在合成材料上有效率约七成，表中合并结果按每题取最好的路径。那些结果可以指导本项目怎么设检查，无法推算真实长篇或读者的收益。[^consistency] [^deepa2]

## 本次对源码的核验

固定提交为 [`f658888841e83fe1088ec55f83da74861eabb618`](https://github.com/argdown/argdown/commit/f658888841e83fe1088ec55f83da74861eabb618)。在临时检出中用 Node 24.22.3 运行 `corepack yarn workspace @argdown/core test`，完成类型检查，176 项测试通过。它的测试覆盖限定前提后的展开、结论和另一论证前提的连接、攻击前提与质疑推论。此处记录的是核心单元测试，运行范围未包含其他工作区与人工版式评估。[^explode-test] [^map-test]

用同一源码执行两例的 `parse-input → build-model → build-map`。展开时设 `model.explodeArguments: true`，并用 `statementSelectionMode: "all"`、`excludeDisconnected: false`、`ignoreIsInMap: true` 减少筛除。四次均无词法与语法错误。表中的规模差别只是同一论证如何被投影的实例，未测阅读速度。

| 同一案例 | 默认节点 / 边 | 展开节点 / 边 |
| --- | ---: | ---: |
| 国家审查 | 9 / 8 | 38 / 37 |
| 赛麦尔维斯 | 16 / 27 | 36 / 47 |

另用上游的 Graphviz 导出流程检查了四幅 SVG。同宽呈现时，审查案例展开后文字的缩放值约为默认图的 49%，赛麦尔维斯案例约为 43%。后者虽然完整展开了前提，找同一条观察与几个假说的关系却要来回追线。这个软件观察支持让读者只展开当前判断所需的推论。需要比较假说时，可以让它们在同一观察下就地并排。

[^origin]: [Christian Voigt，COMMA 2014，原始设想，第 1 页](https://comma2014.arg-tech.org/res/pdfs/62-voigt.pdf#page=1)。[第 2 页，Stacked Masonry 与实证限度](https://comma2014.arg-tech.org/res/pdfs/62-voigt.pdf#page=2)。
[^launch]: [Voigt，2018 年的发布与设计回顾](https://www.argunet.org/2018/10/26/new-beginning-introducing-argdown/)。
[^grammar]: [2014 年初版的语法及缩进建树](https://github.com/argdown/argdown/blob/658ba65283c2a7df5d3225daca2eba817f314aff/argdown.jison#L1-L58)。
[^syntax]: [官方语法](https://argdown.org/syntax/)。
[^model]: [模型中的命题角色与等价类](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/model/model.ts#L265-L352)。[独立推论与关系的位置](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/model/model.ts#L414-L475)。
[^explode]: [展开一步推论时如何读取前提表](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/plugins/ExplodeArgumentsPlugin.ts#L94-L184)。
[^derive]: [派生关系的适用范围及实现](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/deriveImplicitRelations.ts#L13-L39)。
[^transform]: [重构后，论证端点如何归到主结论和末步推论](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/plugins/ModelPlugin.ts#L148-L249)。
[^map]: [图如何折叠端点和派生支持线](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/plugins/MapPlugin.ts#L273-L350)。[基于同一命题的连线](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/plugins/MapPlugin.ts#L410-L478)。
[^pipeline]: [默认处理流程与导出](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/argdown.ts#L29-L60)。
[^selection]: [默认选入图中的命题](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/src/plugins/StatementSelectionPlugin.ts#L21-L75)。
[^views]: [官方推论树做法](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-docs/docs/guide/creating-oldschool-argument-maps-and-inference-trees.md#L8-L22)。[分组与再分组](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-docs/docs/guide/creating-group-nodes.md#L158-L209)。
[^censor]: [国家审查案例源码](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/examples/state-censorship.argdown#L27-L157)。
[^tutorial]: [官方教程中的原始辩论摘录、初稿和展开](https://argdown.org/guide/a-first-example)。
[^semmelweis]: [赛麦尔维斯案例的三个假说及观察](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/examples/semmelweis_betz.argdown#L15-L167)。[污染假说如何解释四条观察](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/examples/semmelweis_betz.argdown#L213-L293)。
[^washing]: [原例的比例相同](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/examples/semmelweis_betz.argdown#L48-L55)。[原例的患病人数减少](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/examples/semmelweis_betz.argdown#L264-L278)。
[^kitmap]: [KIT DebateLab 展示的案例全图](https://debatelab.philosophie.kit.edu/downloads/semmelweis_rub_map.pdf#page=1)。
[^consistency]: [官方语法文档关于一致性的警示](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-docs/docs/syntax/index.md#L1356-L1384)。
[^deepa2]: [Betz 与 Richardson，DeepA2，2022，§3.1、§3.2、§3.4、§5 及表 1](https://aclanthology.org/2022.starsem-1.2/)。
[^explode-test]: [多步推论与 `uses` 的测试](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/test/ExplodeArgumentsPlugin.spec.ts#L35-L113)。
[^map-test]: [共享命题、反驳前提、质疑推论如何成边的测试](https://github.com/argdown/argdown/blob/f658888841e83fe1088ec55f83da74861eabb618/packages/argdown-core/test/MapPlugin.spec.ts#L99-L234)。
