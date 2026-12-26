# 任务：按语义核对修正叙事稿

读 `/tmp/locus-run/acoustic-1/62-语义核对.md` 第二、三节，以及 `/tmp/locus-run/acoustic-1/40-底本.md`（事实以底本为准）。直接改 `/tmp/locus-run/acoustic-1/60-叙事.md`（修前已备份）。

- 只改核对员退回的句子和第三节要求补入的内容。其余句子不动，口吻不变。
- 不同意某条退回意见，可以不改，但在 `/tmp/locus-run/acoustic-1/62-修正记录.md` 写明理由和依据的底本行号或原页。
- 改完同步更新文末 `## 段落对应`。
- 写法约定不变：正文无声部标签；一个地址一页；自己算的数不挂别人出处；论文出处只挂在论文支持的那句后面。

门槛（在 `/Users/dmus/Documents/Locus` 下）：`k-verify` 定位失败 0、issues 0；`k-unslop` ok 为 true。

只写 `60-叙事.md` 和 `62-修正记录.md`。不联网，不运行 `k-save`。
