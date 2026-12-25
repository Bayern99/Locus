# Locus · 视觉研读

**双击「打开 Locus.command」进入视觉研读剧场（`/studio`）。** 在剧场大厅可直接「交给它一部作品」或「带着一个 Concept 出发」，也可在「馆藏与概念」切换作品与跨书研读。已经编创的读法默认以「沉浸阅读」打开，随时可切到「编辑工坊」查看淘汰档案、实渲自检与版本对照，离线也能查材料、改动推法和记录自己的想法。

## 从一个细节重读整部作品

这个工具要为每部作品找到一种读者能亲自运用的思考方式。读者可以顺着一条完整的主线理解作品，也可以从一件器物、一句诗或一项不同意见出发，看看原先的主线遗漏了什么。模型承担选材、比较、回书研究和视觉创作。研读是否有价值，要看人能否辨认重要的关系，用自己的话重新展开全篇，并提出有依据的新见解。

首页「另一种全篇读法」可直接读。四份现有成稿各有一篇[依据既有材料编排的异读](atlas/lenses/)，附正文、出处、图上可切换的比较、分歧与续问。点「我的看法」可以把自己的话和当时的图示条件一起保存。主读法中遇到相同材料或原页，也可以直接转到异读的相应段落。

| 作品 | 换一个角度读全篇 |
|---|---|
| 中国早期的社会记忆与国家形成 | 让同类红陶杯分别回到集会遗存与墓葬器组，再看王孙满怎样借鼎讲述过去。 |
| 早期中国和日本的音乐与政治权威 | 保持开奏次序，改变假想排演中的选人权和定序权，再看墓图和奏筝俑各能辨认谁。 |
| 鹿柴 | 让光的落处与人语的方位分别显现，比较原诗的留白和另加方位词的假想改写。 |
| 交互式解释与抽象阶梯 | 比较沿一条轨迹移动和换到邻近设定。材料仅有精读笔记。 |

「作品底稿」汇集本作精读中的问题、核对记、通读线索、关键推法、竞争解释和历次修订。可查找、按来源或类型浏览、回到原处，或查看一个问题在后来读法中的进展。「对照读法」先在本机对齐两个版本的取材、图文与步骤，有针对这两版保存的研究判断时一并展示。相同标题或引文只帮助定位。是否表达同一判断，还要比较说话者、条件、语气和论证作用。

在原文、图版、底稿、合读、异读或个人记录里，可选择「从这里重读全篇」。临时暂停一条推法会立即改变本图和相关个人推论的理由状态。要读到这些条件下重新组织的正文和图，请在重读窗口明确发送。结果存为单独的个人全篇读法，原说、原图与旧条件仍可回看。

打开成稿、查看底稿、对照版本、操作图示和保存看法都在本机完成。提交新问题或编创新版会调用模型，长书可能使用较多额度。新档案尚无成稿时，先从本作已有的综合、章节精读和图版读起。

## 接入外部研究项目与新作品

Locus 引擎本身位于 `/Users/dmus/Documents/Locus`，只随仓库保留轻量化内置作品（`luchai`、`explorable-interactive-media`）与已编译/核读示范产物；原始 PDF/EPUB 和大型 `deep-reading/` 档案留在各自的研究项目中按需挂载。

- **接入既有研究项目（如 `wu-tingming-story-research`）**：项目根目录用 `.locus.json` 声明 `"readings"` 与 `"sources"` 的相对路径（未声明时默认查找 `<项目>/deep-reading` 与 `<项目>/research`）。执行一次登记，把项目写入本机 `locus.local.json`（格式见 [locus.example.json](locus.example.json)，本机文件已列入 `.gitignore`）：
  ```sh
  python3 locus.py link "/Users/dmus/Transverse Sound Lab/wu-tingming-story-research"
  python3 locus.py projects
  python3 locus.py scan
  ```
- **接入新研究项目或单篇材料**：若新项目尚无 `.locus.json`，可运行 `python3 locus.py link <项目目录> --init-manifest` 初始化清单并登记；也可以不写入 `locus.local.json`，而在单次命令中用 `--project <项目目录>`、`--readings <目录>`、`--sources <目录>` 或环境变量 `LOCUS_PROJECT`、`LOCUS_READINGS`、`LOCUS_SOURCES`（兼容旧名 `PALACE_READINGS`）临时指定。想直接导入单篇 Markdown 或纯文本，可运行：
  ```sh
  python3 locus.py ingest path/to/text.md --title '作品标题' --creator '作者'
  ```
- **未挂载外部档案时的运行方式**：内置 `luchai` 与 `explorable-interactive-media` 自带完整档案，可独立编译、核查与编创。当外部精读档案未挂载时，已发布的示范作品（`memory`、`music`）会自动以只读的脱离示例模式（`detached-exemplar`）打开，仍可浏览全篇读法、精选图读、异读与 Argdown，但不能在缺少原档案与原件的情况下重新核对生成或执行新页裁剪。

## 给一部作品编创视觉研读

内置作品的精读档案位于本目录的 `palace/readings/`；外部研究项目的精读档案通过 `locus.py link <项目目录>` 接入，或用 `--project`、`--readings` 与环境变量 `LOCUS_READINGS`（兼容旧名 `PALACE_READINGS`）指定。打开 `/studio` 剧场大厅即可「交给它一部作品」自主编创、或「带着一个 Concept 出发」编创跨书概念剧场，也可查看「因新书而值得重开」的跨书呼应线索。在本目录也可运行以下命令（`palace.py` 保留为兼容入口）：

```sh
python3 locus.py models
python3 locus.py compile
python3 locus.py compose music
python3 locus.py concept "礼仪声景" --works memory --works music
python3 locus.py resonance
python3 locus.py launch --open
```

`compile` 在本机建立索引并执行零模型局部跨书呼应初筛（`palace/resonance.json`），兼容 v1 和 v2 档案。单独导入 Markdown 文本的状态是待精读。旧图读的原句、图版和已核读推演继续保存在各自作品下。`/studio/reference` 可看原有五幕精选；`/atlas`、`/works`、`/inquiry`、专题和正式试读也可单独访问。

`compose` 默认使用本机 **Pi Agent 双层路由** 运行 v2 六阶段自主编创（加 `--legacy` 可回退 v1 经典流程；`codex` 仅在显式指定 `--backend codex` 或 `LOCUS_BACKEND=codex` 时使用）。它先通读精读档案并进入只读档案探索与反例证伪，自主决定单一主读法或双线竞争读法（`rival_pair`），随后为本作定制配色、字体版式、入场宏观地形（`constellation` / `dual_axis` / `strata` / `void_stage` / `custom_sandbox`）与各节可交互图台（8 类声明式图台或严格受限沙盒 iframe），调用无头 Chrome 做实渲截图自检（缺失 Chrome 时回退几何检查），最后由独立无工具会话完成终审。同版已有完整成稿时，普通 `compose` 可直接复用。

### 作品理解如何积累

1. **只读策展与淘汰档案**：[自主编辑引擎](engine/editorial.py) 从 `fast` 层分批通读起步，再在只读挂载档案中对照 `source.md`、节笔记与图版核查多个切入角度，保留支持与反例、淘汰理由、检索轨迹（`editorialDossier`）及势均力敌的第二条竞争读法（`rivalReadings` / `rivalDivergence`）；[底稿索引](engine/notebook.py) 同步汇聚精读、图读与历次读法线索。
2. **专属视觉构思与实渲自检**：[视觉构思](engine/visual_conception.py) 与 [视觉自检](engine/visual_audit.py) 根据作品内在张力挑选拓扑与图台样式，限制沙盒权限并禁用外链，实际渲染多状态截图检验遮挡与层级，未通过校验的候选不会发布。
3. **跨书 Concept 穿梭与归返重读**：[概念剧场引擎](engine/concepts.py) 从全馆筛选真正相关的作品（`selectionDossier`），追踪概念在各书之间的锚定、拆分、收窄、碰撞与划界，并强制回到第一部作品原句核对初读与再读变化（`returnTrip`）；[跨书呼应](engine/resonance.py) 在新书入库后识别并深度核查值得重开既有读法的位置。
4. **剧场双模式与六层出处边界**：`/studio` 默认进入「沉浸阅读」，以极细静默线条维持六层出处（原文、精读、作者、编读、读者、假想）并提供 1 键「透视六层出处」X-ray、近焦溯源抽屉与语义缩放条；随时可切换「编辑工坊」检视选题淘汰档案、实渲自检截图、新旧读法（含 v2 对 v1 及 `atlas/lenses/`）并置对照、推理演练与 Pi 模型控制台。带 `AI 示意插图 · 非史料依据` 标记的辅助图版与互动图示本身均不具有史料效力。

### 继续探索与两速插问

阅读中选句或点击「从这里插问」，可直接在两个速度间选择：
- **快：就地追查这一处**（`POST /api/studio/probe` 或 `python3 locus.py probe <ident> --question '...'`）：立刻调取局部原文与笔记核实，必要时只读检索同书上下文，把追查卡片贴在段落旁（保存至 `palace/personal/` 与浏览器），不打断阅读。
- **深：带着这个问题重编全篇**（`--whole`）：保留当前旧版，从新问题或暂缓条件出发重新编排整部作品或概念剧场，并在顶部呈现实质改动与仍成立基础（`revisionDiff`）。

```sh
python3 locus.py compose music --question '听众总数与观演分工各要哪些证据？'
python3 locus.py compose memory --whole --question '从石家河的一只红陶杯回看问鼎，谁的过去进入了王朝史？'
python3 locus.py probe luchai --part 1 --question '“空山”在这里主要指视觉无人还是听觉边界？'
python3 locus.py concept "礼仪声景" --works memory --works music --check
python3 locus.py resonance --work music --deep
python3 locus.py compose music --check
python3 locus.py argdown music --part 1
python3 locus.py argdown music --arg zither
```

单独用 `--question` 做一至两步续读。加 `--whole` 编创个人全篇，`--edition` 指定起点，`--against` 指定同书另一读法。也可用 `--ref`、`--figure` 或 `--entry` 指定本档案的材料、图版或底稿条目。界面会带入选中的条件。另编公共全篇用 `--variant`，完成后会更新本作的默认读法。

### 保存、重试与核查

全篇读法在 `palace/works/<id>/editions/` 内按版本保存；跨书概念剧场保存在 `palace/concepts/<slug>/`（个人分支与就地追查记录 `probes.json` 保存在本机 `palace/personal/`，不纳入 Git）。读者原答、操作状态、阅读足迹（`edition:trail`）和续问入口保存在当前浏览器中，可从「我的思路」导出。`.cache/studio/` 与 `.cache/concepts/` 可能含未公开的提问、原文与实渲截图。

公共底稿只读公开版本。打开个人读法时，底稿可包含这份读法及明确承接或比较的个人版本。请妥善保存链接。资料指纹改变时，旧读法标为待重核，不能直接沿用其中的段落。浏览器按地址和端口保存记录，所有既有 `localStorage` 兼容键（`edition:*`、`reading-palace/1/...` 等）与 `study/lock.json` 锁定的 36 份正式测试文件均保持不变。

默认运行时为 `pi` 双层模型：`deep` 层默认 `magpie/kimi-code-cn/k3.1-pro`（`high`），`fast` 层默认 `magpie/opendesign/deepseek-v4.1-flash`（`high`，备选 `workbuddy/deepseek-v4.1-flash`）。可用 `--backend (pi|packets|codex)`、`--model`、`--fast-model`、`--thinking` 或环境变量 `LOCUS_BACKEND`、`LOCUS_MODEL`、`LOCUS_FAST_MODEL`、`LOCUS_EFFORT`、`LOCUS_FAST_EFFORT`、`LOCUS_CHROME` 修改（`PALACE_MODEL`/`PALACE_EFFORT` 在 `--backend codex` 时继续兼容）。可用 `LOCUS_WORKERS`（兼容 `PALACE_WORKERS`）将同阶段并发数调到 2 或 3。长作品调用较慢时可先看预览或在当前步骤结束后暂停，重试同一请求会复用已通过检查的步骤。

`python3 locus.py compose <id> --packets`（或 `--backend packets` / `concept <name> --packets`）不发送网络请求，按同一流程列出缺少的 `task.json`；完成作答保存 `answer.json` 后重复原命令即可继续。再用 `--check` 核查引用、图台与论证。

## 检验一个解释

在视觉研读中点「检验解释」。试着拿掉一项材料，或承认材料可靠但暂停一种推法，看看全篇的哪些判断还保有别的理由。

| 从这里读 | 亲手试一次 |
|---|---|
| [殷墟与周原](http://127.0.0.1:8427/atlas?id=memory&view=reason&key=oracle) | 点击「暂停推法」。微史可能接触旧录的理由断了。再点周人知旧事，看为什么入周的商裔史官这条路还在。 |
| [史墙盘上的家族史](http://127.0.0.1:8427/atlas?id=memory&view=reason&key=inscription) | 接着追问这件盘铭实际用了哪条旧辞。比对共同人名、同一事件和后来的政治解释各需要什么证据。 |
| [《禹贡》的西部贡道](http://127.0.0.1:8427/atlas?id=memory&view=reason&key=routes) | 在图 8.8 上选盆地边缘的空白，对看图 4.22。宝墩参与往来，和宝墩人承认晋南为受贡中心，是两个问题。 |
| [两场奏筝](http://127.0.0.1:8427/atlas?id=music&view=reason&key=zither) | 拖动奏者人数。再加入「一侧数到 13 名听众」，看哪些人数被排除。人数是假设的，再到「原句对读」看论文究竟说了哪种量在增大。 |

推论图上的圆点代表从前提到判断的一步。一个「＋」前的几项须合用。几个圆点指向同一个判断时，每一路都应能单独支持这句判断。同一项被多处使用时，从它分出多条线。点击判断可看最少保留、撤除或还原哪些条件。质疑一个判断，会沿用到它的路线传下去。状态只说明这份解释中还有哪些理由可用。每份推演都可以回到原句和精读。

在右栏点「用这些前提推一步」，用书中材料和中间判断提出自己的结论，选择一到两条理由，写下改判条件。试着改变图上条件，观察自己的两条理由。点「我的判断」可恢复历次记录，也可导出。用「原句对读」可把两句带回原有的全篇图。

**新问题也可以从一节开始。** 两部作品的正文节笔记和原页提供「用本节检验解释」入口。选择一节、输入假说或从某一步续问，均可指定最多六个必读页。只有主动发送才会调用本机 Codex。系统利用已有精读目录选页，读同版原文，另开会话核查推理，再生成关键词对读和两种具有相同可见结果的假想情境。选好页即可提前查原文。初稿已保存而复核未完成时，可用原页接续。模型稿始终标为待核读，右上角可查选页、修订意见和版本。精确地图标记与听奏比演算是单独核编的。

核读例子在 [atlas/reasons](atlas/reasons/)，随 `python3 locus.py atlas-check` 检验。生成记录和可能含读者提问的初稿写入本机 `.cache/reasons/`，个人作答和生成入口保存在当前浏览器。服务需运行在本机，生成需能使用已登录的 Codex。新旧读法的试点采用同一组 15 页，若想首次接触即参加[随机试读](http://127.0.0.1:8427/atlas?id=memory&view=reason-trial)，请先进入试读。

[Argdown 原始设计和代码研究](docs/Argdown.md) · [实际结果、原稿和复测方法](bench/round6/结果.md) · [真人试读规程](bench/round6/人测.md)

## 深入一部作品

[从李旻书中一节或自己的问题生成图读](http://127.0.0.1:8427/atlas?id=memory&view=diagram)。可选 92 个正文精读单元，也可直接提问、指定要看的原页。作品阅读的节笔记和正文页也有“从本节生成图读”。选节后不用填问题。可先打开[高地知识的来路](http://127.0.0.1:8427/atlas?id=memory&view=diagram&key=highlands)、[石家河的红陶杯](http://127.0.0.1:8427/atlas?id=memory&view=diagram&key=gathering)、[殷墟卜辞与商王权](http://127.0.0.1:8427/atlas?id=memory&view=diagram&key=oracle)。

在“追踪论证”中点一项，看它与其他项的联系和相应原句。用“只看……”试着缩小证据范围，再把材料放回来。“重读全书”将两章的引文并排，并可把自己的判断带回全篇图。想比较自己的读法，在开始前勾选“先按原版试读”。图读前后回答同一新例，之后对照两次原答与改判条件。

打开已核读的例子可以离线阅读。主动选择“发送给 Codex 生成图读”，会先发送本书已有的逐页提要和问题，再发送所选的原页文字、图注与全篇语境。选节时整节进入，还会选其他章节的有关页。模型根据原文设计各列、判断、连线及可撤除的材料。原件提供图像和裁切范围。程序检查版次、引文位置和图内关系，模型生成的推论仍待核读。可以指定最多六个原页或在节点上点“从这里再问”补充材料。

新图读写入本机 `.cache/diagrams/`，入口记录和个人作答存于当前浏览器。保存图读链接也可重新打开。项目 agent 逐页核读的例子、按原图编绘的地名及双轴标注在 [atlas/diagrams](atlas/diagrams/)。原图目录在 [atlas/figures](atlas/figures/)。新稿引用同版同页地图时也能查看这些中文标注。[本轮检验和生成记录](bench/round5/结果.md)

在[音乐与政治权威](http://127.0.0.1:8427/atlas?id=music)中，切换问题看同一批器物怎样重新分组。点“放回全篇”，比较墓主与铃的位置和奏者与筝的位置。进[松帆七铎](http://127.0.0.1:8427/atlas?id=music&view=lab)可分别追铎身、铃舌与套合关系，替换有争议的器号后重算。

在[社会记忆与国家形成](http://127.0.0.1:8427/atlas?id=memory)中，沿着鼎、玉器和地景，分头看人们做了什么，又怎样讲述过去。[追踪冀州和洛阳](http://127.0.0.1:8427/atlas?id=memory&view=lab)可遮住答案，试着把三个文本里的角色重建出来。

点击图版能看带位置框的局部，点击图旁的文字能对读具体材料、解释和限度。“全篇论证”里的弧线连起选定的两处原文。点击章节可查它在全篇中的作用和相应精读，点 PDF 页码可定位原句。标题采用中文简称，完整书目见作品阅读。

用“我的连线”选择两处引句，也可点“从正文另选”，在原文文字中划取自己的句子。填入新判断和改判条件，保存后它就出现在全篇图上。操作记录按作品和版本保存在当前浏览器，可以导出。点“发送给 Codex”才会把问题、两处原页的文字和作品语境交给模型。模型候选需自行核对。

“合卷自测”支持直接作答或先计时阅读。换作品菜单中可选相同内容的文字读法。评析在提交原答后展示。个人自评与独立评阅有不同用途。[检验设计](bench/round4/检验设计.md) · [实际结果和限制](bench/round4/结果.md)

### 给作品制作或修订图读

从本目录运行 `python3 locus.py atlas-check` 检查全部图读，也可指定 `music` 或 `memory`。在本机 agent 中使用 `$locus`（兼容别名 `reading-palace`），先读精读档案里的论证脉络、综合和疑点，再对照正文、表和图。先找对本作结论影响最大的差别，选能显示这种差别的布局。具体数据结构见 [atlas](atlas/)。

| 文件 | 研读者或 agent 编写的内容 |
|---|---|
| `atlas/<id>.json` | 绑定档案名和原件 sourceId。score 固定案例，按不同问题改变三组分类。layers 固定两类材料，沿语境并排比较。每个节点写材料、作者的解释、限度和逐页引句。每条线写单看、合读、竞争解释和待做的检验。 |
| `atlas/structure/<id>.json` | 依原作正文目录写出章节的作用和章节间的重要联系。每条联系有两处引句、各自的作用、合读推论及追问。 |
| `atlas/lab/<id>.json`、`atlas/recall/<id>.json` | 可选择加入适合内容的图上推演或四题自测。新推演形式可参考 `reader/cast.js` 和 `reader/roles.js`，并在 `engine/atlas.py` 中添加相应资料检查。 |

`p` 是从 1 起算的 PDF 物理页，`q` 是该页提取文字里可唯一定位的连续引句。图框 `box` 按左上角为原点，依次写横、纵、宽、高的比例。第一层框相对于原页，局部框相对于第一层。程序核查原件、目录、引句、已读范围和坐标。逐图检查框选、图注和推论后再交给读者。下次加载即使用修改后的文件。版次、正文、图读或核对注变化时，旧连线在个人记录中标为待重核。图读当前适用于有可核 PDF 原件、分页文字和章节精读的作品。

## 从专题继续推理

[推理研读](http://127.0.0.1:8427/inquiry)从三个实际问题出发。读过推导，可对读任意两处材料，查看共同前提，改变一个条件或暂时拿掉依据。点击页码能进入[作品阅读](http://127.0.0.1:8427/works)，在全篇、章节、节笔记与原文间往返。

| 从哪里开始 | 值得亲自试的一步 |
|---|---|
| [一座墓能告诉我们几个人合奏吗](http://127.0.0.1:8427/inquiry?id=ensemble) | 保持演奏人数不变，改变随葬方式。再用加茂岩仓铜铎检验配对判断。 |
| [周代礼乐继承了陶寺的什么](http://127.0.0.1:8427/inquiry?id=tradition) | 暂时去掉一座墓，核对反复出现的配法。试用同一方法考察持玉者的身份。 |
| [M3002 怎样才算一套](http://127.0.0.1:8427/inquiry?id=setting-check) | 去掉 53 号陶鼓，分别按件数和器类重算有足端记录的比例。 |

“我的判断”保存个人质疑、候选与历次核查。写明检查过程，勾选实际核过的页，新读法就会出现在相应步骤和原页旁。记录在本机浏览器中，可导出。只有选择“发送给 Codex”才会把这次提问、所选原文和精读语境交给模型。新研究问题可以从命令行 `develop` 准备，[操作和实际生成记录](docs/主动研读.md)说明核证和修订办法。[本轮效果与局限](bench/round3/结果.md)列出两组匿名原答、落空的预测和实验条件。

[陶寺四站](http://127.0.0.1:8427/) · [纯文字学习](http://127.0.0.1:8427/?mode=text) · [原书与旧笔记](http://127.0.0.1:8427/baseline) · [正式测试](http://127.0.0.1:8427/study/)

## 用工具生成解释、核证和更新

点击“切换专题”即可在普通学习中使用新的论证视图。试着解释个人发声与多人合奏的关系，或比较同一件陶鼓的两种高度。展开依据后，可沿着每条支持或限制回到原页，查看前一版判断，以及新材料具体改变了哪一步。[二里头的铃声与礼仪参与](http://127.0.0.1:8427/?topic=held-bells#bell) · [M3002 两种高度的依据](http://127.0.0.1:8427/?topic=taosi-setting#size) · [模拟撤回一页后的判断](http://127.0.0.1:8427/?topic=taosi-setting&release=1b99ba0460ba5f4497cf#size)

新专题可用 `propose` 选页、生成候选解释及出处，经核证后用 `accept` 发布。由旧专题的一站继续追查时用 `focus`。沿用熟悉地标修订、保护已核改的读法、撤回原页和保留对照分支的操作见 [统合与修订](docs/统合与修订.md)。新旧策略的判断、遗漏、机时和学习页验证见 [第二轮工具检验](bench/round2/结果.md) 与 [逐项前后对读](bench/round2/前后对读.html)。

## 阅读与核对

- [已发布的专题草稿源](topics/taosi/topic.json) 保留每个地标的解释、竞争解释、改判条件和证据编号。[逐项核证](topics/taosi/audit.md) 说明实际看过的页图、图号、转引和修改缘由。每次发布的完整内容另存于 [版本目录](topics/taosi/releases/)。
- [技能、原始工作流与参考实现](docs/接入与依据.md) 记录本机的输入和模型。[学习方法与原始研究](study/DESIGN.md) 把设计对应到学员要做的判断。[事先确定的测试规程](study/PROTOCOL.md) 供主持人和评阅者使用，有意参加盲测的读者可直接从测试入口开始。
- [校准与实测报告](bench/结果.md) 记录实际可测的结果、耗时、遗漏和仍缺的数据。[工程计时办法](bench/measurement-plan.md) 定义取样、正确性和质量门槛。

## 在当前 agent 里使用

工作区与全局技能已关联 `$locus`（兼容别名 `reading-palace`）。在当前工作区可以直接说“用 $locus 打开陶寺，带我从棺足练习”，或“用 $locus 把这份刚完成的 deep-reading 加入现有专题，检查哪些判断需要改”。已开启的会话若没有刷新技能列表，告知 agent 读取 [.agents/skills/locus/SKILL.md](.agents/skills/locus/SKILL.md) 即可；仓库约定与架构细节另见 [AGENTS.md](AGENTS.md) 与 [.context/CONTEXT.md](.context/CONTEXT.md)。

以下命令从 Locus 根目录运行（`palace.py` 保留为兼容入口）。学习服务需要 Python 3.9+（推荐 3.11+），页图使用本机已有的 Poppler 命令 `pdftoppm`。普通学习和发布均可在本机完成。核证者访问外部文献时可能需要网络。

```sh
python3 locus.py projects
python3 locus.py scan
python3 locus.py topics
python3 locus.py check taosi
python3 locus.py history taosi
python3 locus.py lookup taosi 'M3002 的陶鼓碎片能放在墓主脚外吗？'
python3 locus.py lookup taosi foot --limit 1
python3 locus.py launch
```

`lookup` 复用学习界面的词语检索，从冻结的发布版一次返回候选地标、解释、条件、改判材料、原页和共同来源。专用查询命令使用已有的 Node.js 22.12+，本机版本为 24.22.3。可直接告诉 agent “用 $locus 的 lookup 查这道题”。命中是候选，需核对出处与问题是否对应。没有足够线索时，工具返回 no_match。

## 手工编写专题与维护旧版表格

一个问题可以从一本书开始，也可在同一个命令后接多份精读档案的目录名。例示命令会新建草稿：

```sh
python3 locus.py init ritual-sound --title '礼仪中的声音' --question '不同地点的声音怎样组织参与者？' music-political-authority-early-china-japan
python3 locus.py add ritual-sound social-memory-state-formation
python3 locus.py match ritual-sound social-memory-state-formation --term 陶寺 --term M3015
```

默认读取本目录 `palace/readings/` 以及本机 `locus.local.json` 已登记项目的精读档案。档案在别处时，可用 `--project` / `--readings`，或设环境变量 `LOCUS_PROJECT`、`LOCUS_READINGS` 与 `LOCUS_TOPICS`（兼容旧名 `PALACE_READINGS`、`PALACE_TOPICS`，多目录以冒号分隔）。网页根据已发布专题的实际数目和地标生成导航。正式实验的陶寺题本只适用于其锁定版本；新专题可以复用测量程序并另行定题。

`init` 保留完整来源身份并生成 `topics/<id>/topic.json`。请当前 agent 从节笔记寻找联系，回原书和上游记录核证。阅读路径用 `places`，证据用 `evidence`，实际审读日志用 `auditFiles`。草稿可中断。再次运行 `add` 不会重复登记同一本书。`match` 用术语和已读笔记找候选；只有经查看的证据才能进入论证。

| 对象 | 主要字段及含义 |
| --- | --- |
| 来源 sources | 唯一 id、title、creator、edition；本机精读用 archive（目录名）。外部研究用 url 和 reading 标实际核证范围。专题内已有可保留的原版文件可用 file 和 sha256。只有一张抽取页时，pageFiles 将原物理页号映射到本地单页 PDF，学习者可离线查看。 |
| 依据 evidence | id、source、pages（从 1 开始的物理页）、printed、locator、kind、observation、check、dependsOn。每条写清原始记录或作者推断。相同底图经多书传播时沿 dependsOn 连回上游。无分页的文本用 `pages: []` 和 `sections: ["实际节标识"]` 加精确段落/标题定位。对会暴露实验保留材料的原页，可在 studyExcludePages 标出。 |
| 地标 places | 稳定的 id、landmark、title、question、prediction，逐段 explanation、条件 conditions、alternative、update、recall 和所用 evidence 编号。地标数及证据类别由主题决定。 |
| 版本 | revision、changes（date、summary、affected）、auditFiles（专题内相对文件名）。每次说明哪项理解因何种材料改变，或核查后判断为何仍成立。 |

## 加入材料与续接

```sh
python3 locus.py add 专题ID 新档案目录名
python3 locus.py match 专题ID 新档案目录名 --term '检索词'
python3 locus.py impact 专题ID
python3 locus.py review 专题ID 新档案目录名 --place 地标ID --note '写明原页定位，以及新材料改变或限定了哪一步'
python3 locus.py check 专题ID
python3 locus.py build 专题ID --reviewer '此次实际核证者' --reason '说明本次核查与变化'
python3 locus.py warm 专题ID
```

如果新书与专题没有足够联系，`review` 可省略 `--place`，在理由中记录检查范围。首次创建的来源直接写入草稿。后加入的整份档案另有 `intake.json` 保存待办、处理意见和相关位置。新论文、测量记录或已读报告也可直接补进 sources，再连接 evidence。执行 build 前增加 revision，在 changes 末尾追加记录，列全 impact 指出的受影响地标。证据与页图经由原件指纹绑定；指纹不匹配时恢复匹配版本或另建来源，逐条核查后再更新。

发布写入 `topics/<id>/releases/<内容指纹>/`，回读后更换 `current`。保留旧包与审读记录。学习服务下一次请求即读取新版，稳定链接继续有效。正式实验用 `python3 locus.py freeze-baseline 专题ID` 将两书当时的全文和笔记保存为带指纹的本地资料包，主持人再按规程冻结题本和学习界面。封存包跟随发布指纹读取。同一份原书 PDF 仍从本地原件按 SHA-256 核对。技术上的字段和指纹检查不能代替领域判断。使用新主题做正式评测时另行固定目标、材料、盲评锚点及计时，不从一次自动化运行推算人的收益。

## 运行环境

命令 `python3 locus.py serve --port 8427` 在前台运行，可用 Ctrl-C 结束。`launch` 默认从 8427 开始寻找兼容的实例或空闲端口。首次使用时在后台启动，异常日志留在 `.cache/server.log`。旧服务若仍在运行，以下次启动显示的地址为准。浏览器记录按端口和浏览器个人资料保存。PDF 页图按原件指纹缓存于 `.cache/pages/`，可由 warm 重建。浏览器进度与正式作答包含个人输入，请用各自页面的下载按钮保留副本，并按测量规程交给主持人。

## 仓库边界与本机数据

Locus 私有远端为 `https://github.com/Bayern99/Locus.git`。仓库按如下边界区分共享引擎与本机私有/重型文件：

| 类别 | 包含内容 | 去向 |
| --- | --- | --- |
| 引擎、界面与文档 | `engine/`、`locus.py`、`palace.py`、`打开 Locus.command`、`locus.example.json`、`reader/`、`web/`、`docs/`、`AGENTS.md`、`.context/CONTEXT.md`、`.agents/skills/locus/`（及 `reading-palace` 别名） | 纳入 Git 跟踪 |
| 内置示例与结构化成果 | `palace/corpus.json`、`palace/readings/{luchai,explorable-interactive-media}/`、`palace/works/{luchai,explorable-interactive-media}/`、`palace/works/{memory,music}/{editions,monograph.json,argdown}`、`palace/concepts/`、`palace/resonance*.json`、`atlas/`、`inquiries/`、`topics/` 下的 JSON 与核证笔记、`study/` 协议与题本、`bench/` 脚本与评测报告 | 纳入 Git 跟踪 |
| 本机配置、个人记录与可重建缓存 | `locus.local.json`、`palace/personal/`（含 `probes.json` 与个人概念分支）、`.cache/`（含 `pages/`、`studio/`、`concepts/`、`resonance/` 与实渲截图）、`palace/works/{memory,music}/wiki.json`（由 `compile` 重建）、`topics/**/baselines/*.zip`、`topics/**/sources/`、`topics/**/leaves/`、`topics/**/audit/sources/`、`bench/**/*.zip`、`study/runs/` | 已列入 `.gitignore`，仅留本机 |
| 原始书刊与完整精读档案 | 版权 PDF/EPUB（如 `research/`）与全书 `deep-reading/` 档案 | 留在各自外部研究项目内，通过 `.locus.json` 与 `locus.local.json` 挂载 |
