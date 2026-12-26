# unslop 改写记录

## 门槛结果

- `python3 locus.py k-verify /tmp/qhj-shu/v8/narrative/narrative-verify-u.md --brief`：`located.failed` 为 0，`issues` 为 0。`verbatim.checked` 为 2，`verbatim.ok` 为 2。状态为 `mechanical-ok-support-unreviewed`，第三层支持关系未复核。
- `python3 locus.py k-unslop /tmp/qhj-shu/v8/narrative/narrative-verify-u.md`：`ok` 为 `true`，`errors` 为 0，`warnings` 为 0。

两条命令均在 `/Users/dmus/Documents/Locus` 下运行。

## 比对脚本结果

脚本路径：`/tmp/qhj-shu/v8/narrative/compare_narrative.py`。

脚本逐段比对 92 个段落的地址标记、外部括注、阿拉伯数字和引号内文字，并比对全文的标题、图占位行、代码块。结果为 `ok: true`，`differences` 为空。`## 外部文献` 一节逐字一致，无需说明的受保护内容差异为 0。

## 篇幅变化

- 全文字符数含空白：原稿 15875，改写稿 15820，减少 55，降幅 0.35%。
- 正文字符数不含空白：原稿 12231，改写稿 12176，减少 55。
- 改动 54 个段落。正文句末标点由 370 处增至 388 处，净增 18 处。

## 主要改动类型

以下数量是大致统计，各类有重叠：

- 拆开长句、调整统计段的句子顺序，约 25 处。
- 删除填充词、强度词和笼统表述，约 25 处。
- 把比喻、拟人和警句式结尾改成字面陈述，约 20 处。
- 统一称谓，补明动作主体，约 10 处。
- 在统计段补入一句比例算法的平常解释，未新增数字。
