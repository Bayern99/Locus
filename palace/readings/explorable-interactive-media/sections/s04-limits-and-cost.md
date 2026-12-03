# s04 — Empirical Limits & Authoring Cost

- Status: read
- Source span: Hohman et al. 2020 (Distill §5–6)
- Heading path: Communicating with Interactive Articles > Empirical Limits & Authoring Cost

## Section précis
作者坦诚指出交互式文章面临两大现实瓶颈：一是制作成本极高，需要同时精通领域知识、前端工程与视觉设计，导致高质量作品极为稀缺；二是无节制的交互反而可能分散注意力或成为「装饰性控件」，只有当交互直接服务于概念难点与反事实检验时，才真正优于静态文本。

## Claims
- 交互式文章的核心瓶颈之一是高昂的手工制作与维护成本，使其难以成为日常研究与阅读的通用工具 — stance: author; locator: Hohman et al. 2020, §5
- 并非所有交互都有益：缺少引导或与核心论证脱节的控件会增加认知负荷，读者往往会跳过复杂交互直接读结论 — stance: author; locator: Hohman et al. 2020, §5

## Concepts
- 制作成本瓶颈 (Authoring Bottleneck): 手工编写定制可视化与交互代码的高门槛，阻碍了交互式解释的普及; locator: Hohman et al. 2020, §5
- 装饰性交互风险 (Decorative Interactivity Risk): 交互操作未改变读者的心智模型或结论判断，仅增加界面复杂度; locator: Hohman et al. 2020, §5

## Evidence
- 多个数据新闻团队与学术出版实证观察表明，读者在缺乏明确问题驱动时很少主动点击隐藏控件，而针对单一核心困惑的轻量交互触发率最高; status: direct; bears on: 交互设计必须锚定真实理解瓶颈; limits: 不同学科读者群体（专家 vs. 初学者）对脚手架的需求差异显著; locator: Hohman et al. 2020, §5

## Methods
- 声明式编译生成 (Declarative Compilation): 用结构化知识表示与声明式可视化规格替代逐篇手写前端代码，将交互式解释的制作成本降低数量级; locator: Hohman et al. 2020, §5–6

## Relations
- 制作成本瓶颈 challenges 交互式文章的通用普及; locator: Hohman et al. 2020, §5
- 声明式编译生成 refines 制作成本瓶颈; locator: Hohman et al. 2020, §6

## Questions
- 当大语言模型与结构化精读流程结合时，如何既突破手工制作成本瓶颈，又通过严格的原件溯源与可计算检验守住准确性底线？; basis: Hohman et al. 2020, §5–6

## Quotations
- “While the technology to distribute our ideas has grown in leaps and bounds, the interfaces have remained largely the same.” — significance: 点出知识传播接口停滞的核心问题; locator: Hohman et al. 2020, §1
