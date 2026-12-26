# Locus

和你的 Agent 一起读书。沿着一个问题往下读，找出作者在哪一页给出了理由，后来又加了什么条件。Locus 记下读到哪里、还有哪些疑问，方便下次接着读。

## 笔记里这句话，作者说过吗？

[精读笔记](tests/fixtures/domains/fx-humanities/sections/ch01-s01.md#L7) 这样写。

> 作者认为礼器形制的选择不是自然演化的结果。

再看[原文第 5 行](tests/fixtures/domains/fx-humanities/source.md#L5)。

> 礼器形制的选择是一种政治与文化选择。

作者谈到政治和文化的作用。笔记又替作者排除了一种解释。要确认作者是否排除了自然演化，还得找他讨论演化的段落。

Locus 把原文和笔记分开，保留每句引文的出处。你可以先读完一篇文章，再回到有疑问的那一页。

## 自己试一次

仓库里有一篇虚构的短文，可以直接试读。准备好 Git 和 Python 3.9 或更高版本，在终端运行下面的命令。

```sh
git clone https://github.com/Bayern99/Locus.git
cd Locus
```

用 Codex 打开 Locus 目录，在新会话里输入下面这段话。其他 Agent 如果没有列出 `locus`，请它先读[项目里的入口文件](.agents/skills/locus/SKILL.md)，再问同一个问题。

> $locus 在 tests/fixtures/domains 的 fx-humanities 里查 "礼器"。笔记说礼器形制的选择排除了自然演化。找出作者的原句和行号，解释笔记多推了哪一步。

也可以直接在终端试读。

```sh
python3 locus.py --readings tests/fixtures/domains k-read fx-humanities --query 礼器
```

结果里有三条笔记和两处原文。找到标为 `source` 的第 5 行，对照标为 `note` 的第一条笔记。两处都在讲礼器，只有笔记提到了自然演化。

## 读自己的书

先装好 Poppler，再把 PDF 放在研究项目的 `research/` 里。用研究项目的目录替换下面的示例路径。Locus 会把路径记在本机。

```sh
python3 locus.py link "/path/to/my-project"
python3 locus.py k-index
```

看到书名后，告诉 Agent 你想读懂什么。

> $locus 第一章怎样解释礼器形制的变化？读到后面，如果作者改了说法，把前后两段放在一起，标明页码。今天读到第二章末，记下还没解决的问题。

每个版本有一份连续的精读笔记，保存在研究项目的 `deep-reading/` 里。下次可以请 Agent 带着上次的问题读第三章。

## 给别人读

准备好 Pandoc 后，试着请 Agent 把这次讨论写成一篇文章。

> $locus 把这次读到的分歧写给没读过这本书的人。先把分歧讲清楚，把关键的图放在相关段落旁边。导出一份可以离线打开的 HTML。

读者打开 `index.html` 就能看图、查注、读详文，再回到刚才那句话。用 Magpie Artifacts 试读时，可以在原句旁评论。请 Agent 按评论修订，另存一版，方便对照。

| 要做的事 | 需要什么 |
| --- | --- |
| 试读内置样例 | Python 3.9 或更高版本 |
| 读 PDF 文字或看原页 | Poppler 提供的 `pdftotext` 和 `pdftoppm` |
| 导出 HTML | Pandoc |
| 在原句旁评论和复查修订 | 接入 Magpie Artifacts 的 Agent |

## 命令和存档

Agent 负责读书、写作和审稿。Locus 在本机取原文、核对引文、保存成稿与证据。逐字核对能发现引错的字句。原文是否支持文章的结论，要由读者和审稿人判断。

- [精读与续读](.agents/skills/locus/references/reading.md)
- [取材、核验、导出和存档](.agents/skills/locus/references/kernel.md)
- [分工写作与复核](.agents/skills/locus/references/workflow.md)

原书、精读档案和导出的阅读版留在研究项目里。Locus 目录中的 `locus.local.json` 记录挂载路径，`palace/personal/saves/` 保存归档的稿件和证据快照。换电脑或删除 Locus 前，请备份这两处。可以随时重建 `.cache/` 里的页图和索引。

用 `python3 locus.py projects` 查看挂载位置。用 `python3 locus.py --version` 查版本。改动见 [更新记录](CHANGELOG.md)。

<details>
<summary>复验成稿和运行测试</summary>

`k-run check` 默认检查已有阶段。验收图文版时指定 `--require edition`。验收完整写作流程时指定 `--require workflow`。旧版差异记录缺少两稿指纹时，用当前底本和叙事稿重跑 `k-diff`。按 `reviewLines` 对照原页复查数字。

```sh
python3 locus.py k-run check 运行目录 --require edition
python3 locus.py k-run check 运行目录 --require workflow
python3 -m unittest discover -s tests -p "test_*.py"
```

想检查本机 Magpie 里已经处理的元素评论，先选定预期新增的文字，再对照相邻两版。下面的命令只读作品和评论。用 `--width` 指定评论时的窗口宽度。

```sh
python3 tests/eval_magpie.py 作品ID 评论线程ID 旧版目录 新版目录 --expect '预先选定的新增文字'
```

</details>
