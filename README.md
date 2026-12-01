# 精读之后 · 个人记忆宫殿

**双击同目录的「打开学习.command」即可进入陶寺专题。** 也可在本工作区运行：

```sh
python3 memory-palace/palace.py launch --open
```

服务地址为 [学习入口](http://127.0.0.1:8427/)，只在本机提供内容。沿“登记台、棺足、食案、宾席”走一次，先写下自己的推断，再打开书页。下次可以直接从原位置继续。[纯文字学习](http://127.0.0.1:8427/?mode=text) · [原书与旧笔记](http://127.0.0.1:8427/baseline) · [正式测试](http://127.0.0.1:8427/study/)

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
python3 palace.py launch
```

## 用新书建立一个专题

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
