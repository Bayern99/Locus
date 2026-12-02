# 精读之后 · 个人记忆宫殿

**双击同目录的「打开学习.command」进入推理研读。** 也可从父目录运行以下命令。

```sh
python3 memory-palace/palace.py launch --open
```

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

工作区已关联 `$reading-palace`。在当前工作区可以直接说“用 reading-palace 打开陶寺，带我从棺足练习”，或“用 reading-palace 把这份刚完成的 deep-reading 加入现有专题，检查哪些判断需要改”。已开启的会话若没有刷新技能列表，告知 agent 读取 `memory-palace/.agents/skills/reading-palace/SKILL.md` 即可。

以下命令从 `memory-palace/` 运行。学习服务需要 Python 3.9+（推荐 3.11+），页图使用本机已有的 Poppler 命令 `pdftoppm`。普通学习和发布均可在本机完成。核证者访问外部文献时可能需要网络。

```sh
python3 palace.py scan
python3 palace.py topics
python3 palace.py check taosi
python3 palace.py history taosi
python3 palace.py lookup taosi 'M3002 的陶鼓碎片能放在墓主脚外吗？'
python3 palace.py lookup taosi foot --limit 1
python3 palace.py launch
```

`lookup` 复用学习界面的词语检索，从冻结的发布版一次返回候选地标、解释、条件、改判材料、原页和共同来源。专用查询命令使用已有的 Node.js 22.12+，本机版本为 24.22.3。可直接告诉 agent “用 reading-palace 的 lookup 查这道题”。命中是候选，需核对出处与问题是否对应。没有足够线索时，工具返回 no_match。

## 手工编写专题与维护旧版表格

一个问题可以从一本书开始，也可在同一个命令后接多份精读档案的目录名。例示命令会新建草稿：

```sh
python3 palace.py init ritual-sound --title '礼仪中的声音' --question '不同地点的声音怎样组织参与者？' music-political-authority-early-china-japan
python3 palace.py add ritual-sound social-memory-state-formation
python3 palace.py match ritual-sound social-memory-state-formation --term 陶寺 --term M3015
```

默认扫描同一工作区的 `deep-reading/子目录/checkpoint.json`。档案在别处时，可设 `PALACE_READINGS` 为一处或多处精读父目录（本机以冒号分隔）。设置 `PALACE_TOPICS` 可以指定另一处专题目录。网页根据已发布专题的实际数目和地标生成导航。正式实验的陶寺题本只适用于其锁定版本；新专题可以复用测量程序并另行定题。

`init` 保留完整来源身份并生成 `topics/<id>/topic.json`。请当前 agent 从节笔记寻找联系，回原书和上游记录核证。阅读路径用 `places`，证据用 `evidence`，实际审读日志用 `auditFiles`。草稿可中断。再次运行 `add` 不会重复登记同一本书。`match` 用术语和已读笔记找候选；只有经查看的证据才能进入论证。

| 对象 | 主要字段及含义 |
| --- | --- |
| 来源 sources | 唯一 id、title、creator、edition；本机精读用 archive（目录名）。外部研究用 url 和 reading 标实际核证范围。专题内已有可保留的原版文件可用 file 和 sha256。只有一张抽取页时，pageFiles 将原物理页号映射到本地单页 PDF，学习者可离线查看。 |
| 依据 evidence | id、source、pages（从 1 开始的物理页）、printed、locator、kind、observation、check、dependsOn。每条写清原始记录或作者推断。相同底图经多书传播时沿 dependsOn 连回上游。无分页的文本用 `pages: []` 和 `sections: ["实际节标识"]` 加精确段落/标题定位。对会暴露实验保留材料的原页，可在 studyExcludePages 标出。 |
| 地标 places | 稳定的 id、landmark、title、question、prediction，逐段 explanation、条件 conditions、alternative、update、recall 和所用 evidence 编号。地标数及证据类别由主题决定。 |
| 版本 | revision、changes（date、summary、affected）、auditFiles（专题内相对文件名）。每次说明哪项理解因何种材料改变，或核查后判断为何仍成立。 |

## 加入材料与续接

```sh
python3 palace.py add 专题ID 新档案目录名
python3 palace.py match 专题ID 新档案目录名 --term '检索词'
python3 palace.py impact 专题ID
python3 palace.py review 专题ID 新档案目录名 --place 地标ID --note '写明原页定位，以及新材料改变或限定了哪一步'
python3 palace.py check 专题ID
python3 palace.py build 专题ID --reviewer '此次实际核证者' --reason '说明本次核查与变化'
python3 palace.py warm 专题ID
```

如果新书与专题没有足够联系，`review` 可省略 `--place`，在理由中记录检查范围。首次创建的来源直接写入草稿。后加入的整份档案另有 `intake.json` 保存待办、处理意见和相关位置。新论文、测量记录或已读报告也可直接补进 sources，再连接 evidence。执行 build 前增加 revision，在 changes 末尾追加记录，列全 impact 指出的受影响地标。证据与页图经由原件指纹绑定；指纹不匹配时恢复匹配版本或另建来源，逐条核查后再更新。

发布写入 `topics/<id>/releases/<内容指纹>/`，回读后更换 `current`。保留旧包与审读记录。学习服务下一次请求即读取新版，稳定链接继续有效。正式实验用 `python3 palace.py freeze-baseline 专题ID` 将两书当时的全文和笔记保存为带指纹的本地资料包，主持人再按规程冻结题本和学习界面。封存包跟随发布指纹读取。同一份原书 PDF 仍从本地原件按 SHA-256 核对。技术上的字段和指纹检查不能代替领域判断。使用新主题做正式评测时另行固定目标、材料、盲评锚点及计时，不从一次自动化运行推算人的收益。

## 运行环境

命令 `python3 palace.py serve --port 8427` 在前台运行，可用 Ctrl-C 结束。`launch` 会复用这个工具在该端口上的实例，首次使用时在后台启动；异常日志留在 `.cache/server.log`。PDF 页图按原件指纹缓存于 `.cache/pages/`，可由 warm 重建。浏览器进度与正式作答包含个人输入，请用各自页面的下载按钮保留副本，并按测量规程交给主持人。
