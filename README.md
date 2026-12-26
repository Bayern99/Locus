# Locus

Locus 是一个不内置模型的研读内核。它从精读档案和没做过精读的分页 PDF 里取材，按页核对引文，把成稿连同证据快照存档。写作、审稿和改写由你自己的 agent 完成。

## 写一篇句句可查回原页的文章

```sh
python3 locus.py link <研究项目目录>      # 一次性挂载，写入本机 locus.local.json
python3 locus.py k-index                  # 列出精读档案和未精读的 PDF
python3 locus.py k-read <work> --page 3   # 取材
python3 locus.py k-verify 草稿.md --brief # 核对地址与逐字引文
python3 locus.py k-diff 底本.md 新稿.md   # 改写后列出可能改了意思的地方
python3 locus.py k-unslop 草稿.md         # 呈现前的文风门槛
python3 locus.py k-export 核证稿.md --out 阅读版.md
python3 locus.py k-run check 运行目录/      # 多阶段运行是否齐全、各阶段是否过了门槛
python3 locus.py k-save 核证稿.md --name 案例名
```

命令细节见 [.agents/skills/locus-kernel/SKILL.md](.agents/skills/locus-kernel/SKILL.md)。派多个子代理把一个题目做成外行可读的成品，按 [.agents/skills/locus-workflow/SKILL.md](.agents/skills/locus-workflow/SKILL.md) 走。

## 冻结的网页功能

双击「打开 Locus.command」或运行 `python3 locus.py launch --open`，可以打开图读（`/atlas`）、推理研读（`/inquiry`）、作品阅读（`/works`）、专题学习（`/`）和正式测试（`/study/`）。这些功能还能用，但不再扩展，也不再在这里写逐页用法。

v2 Studio（`/studio`、`compose`、`concept`、`probe`、`resonance`）已退役，代码和生成的成稿留在 Git 标签 `v2-final`。旧版存在浏览器里的个人记录，打开 `/export` 可以一次导出成 JSON。

专题的命令行维护（`topics`、`check`、`lookup`、`init`、`add`、`match`、`impact`、`review`、`build`）仍可用，参数见 `python3 locus.py <命令> --help`。

## 运行环境

命令 `python3 locus.py serve --port 8427` 在前台运行，可用 Ctrl-C 结束。`launch` 默认从 8427 开始寻找兼容的实例或空闲端口。首次使用时在后台启动，异常日志留在 `.cache/server.log`。旧服务若仍在运行，以下次启动显示的地址为准。浏览器记录按端口和浏览器个人资料保存。PDF 页图按原件指纹缓存于 `.cache/pages/`，可由 warm 重建。浏览器进度与正式作答包含个人输入，请用各自页面的下载按钮保留副本，并按测量规程交给主持人。

## 仓库边界与本机数据

Locus 私有远端为 `https://github.com/Bayern99/Locus.git`。仓库按如下边界区分共享引擎与本机私有/重型文件：

| 类别 | 包含内容 | 去向 |
| --- | --- | --- |
| 引擎、界面与文档 | `engine/`、`locus.py`、`palace.py`、`打开 Locus.command`、`locus.example.json`、`reader/`、`web/`、`docs/`、`AGENTS.md`、`.agents/skills/` | 纳入 Git 跟踪 |
| 内置示例与结构化成果 | `palace/readings/{luchai,explorable-interactive-media}/`、`atlas/`、`inquiries/`、`topics/` | 纳入 Git 跟踪 |
| 本机配置、个人记录与可重建缓存 | `locus.local.json`、`palace/personal/`（含 `k-save` 存档）、`.cache/`、v2 遗留的 `palace/works/`、`palace/concepts/`、`palace/corpus.json`、`topics/**/baselines/*.zip`、`topics/**/sources/` | 只在本机，不进 Git |
| 原始书刊与完整精读档案 | 版权 PDF/EPUB（如 `research/`）与全书 `deep-reading/` 档案 | 留在各自外部研究项目内，通过 `.locus.json` 与 `locus.local.json` 挂载 |
