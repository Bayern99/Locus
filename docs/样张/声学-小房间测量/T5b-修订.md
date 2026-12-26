# 任务：按复核意见修订底本

你是修订员。读 `/tmp/locus-run/acoustic-1/50-复核.md`（全部三节）和 `/tmp/locus-run/acoustic-1/40-底本.md`。需要核原页时，在 `/Users/dmus/Documents/Locus` 下用 `python3 locus.py k-read <地址> --page N`（图用 `--image`）。

- 逐条处理第三节的 12 条阻塞项。只改被点到的行和必须连带改的句子，其余不动。
- 第二节里标“部分支持”“不支持”“页码不对”的句子也一并处理。
- 某条意见你认为不对，可以不改，但要在日志里写明理由和依据页。
- 写法约定不变：一个地址一页；自算标〔编者〕并写出算式；外部对照只约束推理。不做文字润色。

直接改 `/tmp/locus-run/acoustic-1/40-底本.md`（修前版本已备份为 `40-底本.pre-review.md`）。另写 `/tmp/locus-run/acoustic-1/50-修订记录.md`：每条阻塞项怎么改的，哪条没改、为什么。

门槛：`python3 locus.py k-verify /tmp/locus-run/acoustic-1/40-底本.md --brief` 定位失败为 0，issues 为 0。

不联网，不运行 `k-save`，不改其他文件。
