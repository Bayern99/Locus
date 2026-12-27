# Locus

简体中文 | [English](README.en.md)

Locus 是一款本地研读工具。它按书籍或论文的版本保存精读笔记和阅读进度，方便读者跨章节追踪一个问题，回到原页核对引文。

项目自带一个 `locus` Skill，供 Agent 精读、续读和写作。命令行工具支持按页检索 PDF、核对引文、保存证据，以及导出带尾注的 Markdown 和离线图文 HTML。

## 运行环境

Locus 需要 **Python 3.9 或更高版本**。检索已有的精读档案、核对其中的引文、导出 Markdown 和存档只用 Python 标准库。

| 功能 | 额外依赖 |
| --- | --- |
| 提取 PDF 文字、核对 PDF 原页引文 | [Poppler](https://formulae.brew.sh/formula/poppler) 的 `pdftotext` |
| 将 PDF 原页渲染为 PNG | Poppler 的 `pdftoppm` |
| 导出和复验离线 HTML | [Pandoc](https://formulae.brew.sh/formula/pandoc)，需支持 `--sandbox` |
| 在文章原句旁评论、回复和修订 | 接入 Magpie Artifacts 的 Agent |

### macOS

Mac 上已有的 `python3` 满足版本要求即可。我们在 Mac Studio 上用 [Apple 开发工具提供的 Python](https://docs.python.org/3/using/mac.html) 3.9.6 验证了精读档案检索、引文核对、Markdown 导出和存档。

```sh
python3 --version
```

如果找不到 `python3` 或版本低于 3.9，可使用 [Python 官方 macOS 安装包](https://www.python.org/downloads/macos/)。使用 Homebrew 的用户可按需安装 PDF 和 HTML 工具。

```sh
brew install poppler
brew install pandoc
```

## 安装

用 Git 下载完整仓库后，在仓库根目录运行 `locus.py`。

```sh
git clone https://github.com/Bayern99/Locus.git
cd Locus
python3 locus.py --version
```

用 Codex 打开仓库目录，在新会话中输入 `$locus` 和研读任务。若其他 Agent 没有自动发现项目 Skill，可让它读取 [SKILL.md](.agents/skills/locus/SKILL.md)。入口文件依赖仓库中的 `locus.py`、`engine/` 和随附的参考文档。

## 接入研究项目

每个研究项目默认用 `research/` 存放 PDF，用 `deep-reading/` 存放精读档案。将下面的路径换成项目根目录。只有 PDF 时，建好 `research/` 即可。

```sh
python3 locus.py link "/path/to/my-project"
python3 locus.py projects
python3 locus.py k-index
```

`link` 将项目路径保存在本机，重复运行只保留一条记录。`projects` 列出已接入的目录。`k-index` 列出作品及其编号 `slug`。若原书或档案放在其他目录，可参照[配置示例](locus.example.json)，在 `locus.local.json` 的 `sources` 和 `readings` 中分别指定路径。

一份精读档案包含连续的笔记 `notes.md`、核过的原文转写 `source.md` 和阅读进度 `checkpoint.json`。用 `k-index` 列出的档案编号替换 `BOOK_ID`，查看上次记录的续读节号 `next` 和待查问题 `rollingState`。详见[精读与续读](.agents/skills/locus/references/reading.md)。

```sh
python3 locus.py k-read BOOK_ID
python3 locus.py k-read BOOK_ID --query 关键词
python3 locus.py k-read BOOK_ID --ref REF
```

将搜索结果中完整的 `ref` 值粘贴到 `REF` 处，即可回到对应段落。PDF 搜索也可以这样回到原页。

## PDF 提取与核对

对有文字层的 PDF，Locus 默认用 `pdftotext` 提取文字。以下命令中的 `PDF_ID` 代表 `k-index` 返回的 PDF 原件编号。`--page` 按文件中的物理页序计数，封面也占一页。`--printed` 按推算的印刷页码定位。

```sh
python3 locus.py k-read PDF_ID --query 关键词
python3 locus.py k-read PDF_ID --page 8 --image
python3 locus.py k-read PDF_ID --page 8 --raw
```

双栏文字混在一起时，可用 `--raw` 按 PDF 内部的内容顺序提取。`--image` 返回原页图片的本地路径，可用来核对栏序、脚注和图表。

对于扫描件和含有复杂表格或大量公式的论文，推荐用 [MinerU](https://github.com/opendatalab/MinerU) 在本地识别文字和版面。MinerU 需独立运行。[官方安装指南](https://opendatalab.github.io/MinerU/zh/quick_start/) 建议为它创建 Python 3.12 虚拟环境。

将识别结果纳入精读档案时，按 PDF 物理页整理，逐页对照原图核查表格、公式和引文。把核过的文字写入 `source.md`，每页开头用单独一行标明页序，例如 `<!-- pdf-page: 8 -->`。引用这份转写时使用精读档案返回的 `ref`。直接用 PDF 编号核验时，Locus 仍会读取原件的文字层。

## 核验、导出与存档

检索精读档案时，`k-read` 用 `source` 标识原文，`note` 标识笔记。核证稿用 Markdown 编写，在引文后标注原文的 `ref`。下面的标记指向一份 PDF 的第 8 页。

```text
〔s1a2b3c4d5e:p8〕
```

`k-verify` 检查出处是否存在，并将引号内的文字与所引材料核对。转述中的数字与出处不符时，系统会提示，但仍允许存档。原文能否支持文章的结论，还需结合上下文判断。

以下示例用 `RUN` 表示研究项目中的稿件目录。

```sh
python3 locus.py k-verify RUN/70-核证版.md --brief
python3 locus.py k-unslop RUN/70-核证版.md
python3 locus.py k-export RUN/70-核证版.md --out RUN/71-阅读版.md --html RUN/index.html
python3 locus.py k-run check RUN --require edition
python3 locus.py k-save RUN/70-核证版.md --name paper
```

没有 Pandoc 时，省略 `--html RUN/index.html`，用 `python3 locus.py k-run check RUN` 检查已有稿件和尾注映射。加上 `--require edition` 则需要完整的图文版。离线 HTML 将图片和尾注放在同一个文件中，读者可以放大图片、查看出处，再回到原句。

`k-save` 把成稿和证据快照保存在 Locus 目录的 `palace/personal/saves/`。迁移或删除仓库前，请备份该目录和记录项目路径的 `locus.local.json`。原书、精读档案和导出的阅读版仍保存在研究项目里。`.cache/` 中的索引和页图可以重建。

[命令与核验](.agents/skills/locus/references/kernel.md) · [写作与复核](.agents/skills/locus/references/workflow.md) · [更新记录](CHANGELOG.md)

## 测试

```sh
python3 -m unittest discover -s tests -p "test_*.py"
```

缺少 Poppler 或 Pandoc 时，测试会跳过依赖它们的用例。完整测试需要同时安装两者。

<details>
<summary>多阶段写作与 Magpie 评论复验</summary>

`k-run check` 默认检查已有阶段。验收完整写作流程时使用 `--require workflow`。旧版差异记录缺少两稿指纹时，用当前底本和叙事稿重跑 `k-diff`。按 `reviewLines` 对照原页复查数字。

```sh
python3 locus.py k-run check RUN --require workflow
```

复验 Magpie 中已解决的元素评论需要本机能运行 `magpie mcp artifacts`。脚本只读作品和评论，对照相邻两版，检查原位置是否出现预期新增的文字。用 `--width` 指定评论时的窗口宽度。

```sh
python3 tests/eval_magpie.py 作品ID 评论线程ID 旧版目录 新版目录 --expect '预先选定的新增文字'
```

</details>
