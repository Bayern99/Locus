# Locus 上下文参考

只写代码和测试里看不出的约定。数据结构以代码为准。

## 两部分

- 零模型内核：`engine/kernel.py`（`k-index` `k-read` `k-verify` `k-save`）、`engine/kdiff.py`、`engine/kexport.py`、`engine/unslop.py`。只读档案和原件，只写 `palace/personal/saves/` 与 `.cache/kernel/`。
- 冻结的网页与专题：`engine/reader.py` 继承锁定的 `engine/service.py`，提供 `/`（陶寺与专题）、`/study/`、`/atlas`、`/inquiry`、`/works`、`/export`。会调用模型的只有 `engine/generation.py`，经 `develop --generate`、不带 `--prepare` 的 `propose`、图读和推理的生成接口触发。

## 挂载

`engine/config.py` 决定读哪些目录。优先级：命令行 `--project/--readings/--sources`，然后 `LOCUS_PROJECT/LOCUS_READINGS/LOCUS_SOURCES`（兼容 `PALACE_*`），然后当前目录的 `.locus.json` 与本机 `locus.local.json`。前一级一旦设置，后面的不再读，测试靠这一点隔离本机挂载。引擎从不自动扫描 `HOME` 的父目录（`bench/studio/test_locus_config.py` 守住）。`catalog.HOME` 在运行时读取，测试会替换它，不要在导入时缓存。

## 地址

- 精读档案：`work:ref`，`ref` 是 `folio` 的稳定编号。编号由来源、种类、位置和文本的摘要决定，在别处插入笔记不会改变它。档案任何变化都会改变全篇指纹。
- 未精读的 PDF：`s<文件 SHA-256 前 10 位>:p<PDF 页序>`。文件重新保存会换地址，旧地址失效，这是有意的。
- `checkpoint.json` 里 `schema_version` 为 1、格式为 markdown 且用途为 “Universal Memory Palace ingestion” 的档案，各节一律当作未读。

## 锁定与评测封存

- `study/lock.json` 锁定 36 份文件，`python3 study/manage.py verify` 核对。要开新一轮正式测试，先按 `study/PROTOCOL.md` 用 `study/manage.py freeze <release> --archive <旧副本>` 归档。
- `bench/round3/freeze.json` 封存了第三轮评测时的代码哈希，其中包括 `engine/transfer.py`。这个文件已不被任何代码引用，但删掉会让第三轮评测的复验失败，所以保留。
- `bench/round2/freeze.json` 的代码哈希早在本次瘦身前就已和现行代码不一致，没有测试读它。

## v2 Studio

已退役。代码、成稿（`palace/works/*/editions/`、`palace/concepts/`）和测试都在 Git 标签 `v2-final`。本机磁盘上的成稿保留，不再进 Git。浏览器旧记录用 `/export` 导出，存储键前缀由 `bench/studio/test_repo_rules.py` 守住。
