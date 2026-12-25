# `atharva557/teach-me-everything` 反向勘察报告

## 1. 它到底是什么（区分代码与 README）

- **定位与架构（代码）**：零后端 Agent Skill＋静态单文件 HTML 教材编译器，无自带模型调用。宿主 Agent 按 `SKILL.md` 与 `references/*.md` 写 `book.json`、`topics/NN-id.json` 和可选 `widgets/*.js`；`scripts/build.py`（556 行）做静态校验（`validate()`，L150–413）并按需内联 KaTeX（`has_math()`，L416–427）与裁剪离线字体（`font_tags()`，L448–469），注入 `assets/template.html`（1756 行 SPA）产出 1–1.5 MB 单页 HTML；可选 `scripts/check_book.py`（269 行）用 Playwright 跑双视口实渲与对比度检查。
- **核心提示词（Skill 源码）**：开工强制问卷（`SKILL.md:10` `"Ask first, build second."`）；内容与引擎分离（`SKILL.md:14` `"content + engine, never hand-written HTML"`）；目的定语气（`references/intake.md:104` `"Never assume an exam."`）；STEM 实算（`SKILL.md:94` `"Compute every number in code"`）；来源自律与免责（`SKILL.md:46` `"Never invent a source, page number or quote."`、`SKILL.md:149` 要求 `meta.disclaimer`）。
- **“教”的设计（代码）**：标准教材＋刷题范式。三档静态原地改写（Simple/Detailed/ELI5，`template.html:885–890`）；每章至少 3 道折叠例题（`"Try it yourself first"`，`template.html:1344`）；含洗牌防背字母的测验（`SHUF_FIXED`/`SHUF_LETTER`，`template.html:682–692`）与可抄真题卷型、支持倒扣分的限时考试（`viewTest`/`scoreTest`，`template.html:1448–1523`）；7 格 Leitner 闪卡（`BOXDAYS=[0,1,2,4,8,16,32]`，`template.html:1374–1396`）。掌握度仅为 `localStorage` 勾选完成、题库对错与分章柱状图（`template.html:707–713,1429`），**无预测、无反驳、无迁移检验**。
- **来源与幻觉（README vs 代码）**：`README.md:20` 宣称 `"Cited sources for every fact that needs one"`，但 `build.py:224–239` **只查 `[^id]` 是否在 `book.sources` 注册**，不核页码、不核引句、不分层级、无原页回溯；示例书 `examples/algorithms-basics/book.json:41–74` 5 条来源中 3 条是维基百科。
- **文献支持**：支持自带材料或主题搜网（`meta.basedOn: "material"|"topic"`，`content-schema.md:43`），但无本地文献库寻址与原页锚定，本质仍是 Agent 读附件后代写成教材。
- **许可与活跃度**：MIT 协议（`LICENSE:1`，捆绑 MIT KaTeX 与 SIL OFL 字体）；经 GitHub Atom 源核实共 10 次提交、单人作者 `atharva557`，2026-12-15 至 12-24 9 天迭代 4 版（公开网页索引约 136 stars / 22 forks，API 匿名限流未直取）。

## 2. 可借鉴的洞见

在**研读方法、出处诚实与“提升一个层级”上，它没有可借鉴之处**。仅三处工程手艺值得改造复用：
1. **按需内联的单文件离线打包（`build.py:416–470`）**：无公式不打 KaTeX、按用到字符集裁剪字体。Locus 导出可分享的里程碑卷本或样张时可借鉴（改用系统 CJK 字体防包体膨胀）。
2. **`check_book.py` 零模型 UI 硬检（L51,62–84,129）**：断网拦截外链、遍历 DOM 合成真实背景算 WCAG 对比度、查手机端 SVG 缩放后小于 11px 的字。可直接补进 Locus 的 `visual_audit`。
3. **两处限定于技术/声学域的做法**：`stepper` 的“逻辑录制器＋通用回放器”解耦（`template.html:1079–1136`）适合声学/工序展台；`SKILL.md:94` 数值必跑 Python 实算，适合落进 Locus 的硬算子（量纲与量级）契约。

## 3. 必须排的雷

- **直撞用户 6 条核心关切**：强制每章 3 例题（`build.py:355` 报错）、闪卡、测验、速览页，碎片化与应试感极重——连历史/文学都被 `subjects.md:57–67` 压成得分点作文模板；重度机械打分与进度条；AI 吞下材料输出顺滑 ELI5 教材却无真实溯源、仅靠免责条兜底，是制造流畅错觉的典型；`SKILL.md:10` 开局连问 5–6 题，违背 D14 不烦人；完全没有反宣传、反中心与高维视角。
- **借鉴易踩的坑**：切勿引入三档静态改写（稀释主张）、切勿退回“只查 id 注册”的形式核验、切勿把精力耗在 8 套换肤上。
- **安全与隐私风险**：成品 HTML 本身零外网请求且朗读限本地语音（`test_build.py:138–143`、`template.html:1642`）；但 `template.html:1009` 用 `new Function` 执行公式、`build.py:503` 将自定义 JS 无沙盒裸插页面（`README.md:111` 自认被安全扫描拦下），远弱于 Locus 的 CSP 沙盒；`scripts/publish_pages.sh:35` 创建 `--public` 公开库，`github-pages.md:33` 引导提公共 PR，误用于私有档案或版权文献即泄露。

## 4. 对照我们自己

- **暴露 Locus 的盲点**：一是工程交付轻量化与“离线单文件＋自动化可读性/对比度检查”的纪律性；二是在声学/工程场景尚未把“算子数值必须先跑代码验证”写成硬规矩。
- **反向印证我们的决定**：看它把人文学科塞进“得分点模版＋维基引用”，反证 D12/D13 拒做教辅百科、死守原页指纹与撤证差异完全正确；看它开局连环问卷，反证 D14 重大事项才问人；看它 9 天打磨窄闭环，也呼应 #4 第二轮修订“停扩方法论、先做小案例实证”。

## 5. 与下一步小案例实证的关系

**不适合作为第三个对照臂**。它的优化目标是“已知知识的教材化＋刷题”，同预算下会把大量 token 耗在 ELI5、例题、MCQ 和闪卡上，测不出 Locus 与普通 Agent 在陌生前沿文献里的真实差距（多出机制、改变判断、不误导、省冗余）。唯一可借的试验思路：在“普通 Agent vs Locus”对照中，让 Locus 也以轻 Skill＋零模型校验脚本跑在**同一宿主 Agent**下控制变量，并在声学案例里双方统一加“数值跑 Python 实算”规则。

**一句话结论**：在理念与研读方法上与 Locus 分道扬镳，不值得长期跟踪产品演进；只需把 `check_book.py` 的无头对比度/离线硬检与 `build.py` 按需内联打包两块工程手艺取走即可，其余略过。
