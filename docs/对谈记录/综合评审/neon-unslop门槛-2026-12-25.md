# 暂不合并，先修再合

建议先修掉误拦和漏洞再合并。这次改动未动锁定文件，114 项测试全过，但误拦常见学术写法，又挡不住简单绕过。现在合并会逼出随意填豁免的习惯，硬门槛会失效。

## 一、是不是真的硬门槛

检查只在存档命令里触发。不存档直接呈现、存后再改稿、另交阅读版或走旧编创命令，程序都不拦。

纯空格豁免会被拒，但填句号或单字就能过，回执也不显示用了豁免。套话放进引号、“『』”、引用块或纯中文方括号，能同时绕过检查与核验。同段前句带出处，后句“学界普遍认为”也会降成提醒。

代码能收紧豁免校验、在回执写明豁免状态、缩小跳过范围并按句查出处。不存档和存后改稿只能靠流程约定，或在聊天工具外层拦截。

## 二、误拦与漏拦

不带空格的“第 3–5 页”、“宫—角”、“公元前 555—前 552 年”都正常放行。

误拦有 5 类。第一，书名副标题“《易学——一种解释》”。第二，带空格的范围和减号“8 - 8”。第三，学科词“交响”、“画卷”。第四，英文姓氏、典籍和月份“Foster”、“Testament”、“May”。第五，已点名的“张朋的研究表明”、否定词“并非公认”与“不可能”，以及转述里的两个“可能”。

附录实跑 6 句 AI 中文腔，全部零报错零提醒。建议补入“值得一提的是”、“不难看出”、“显而易见”、“深刻揭示”、“生动诠释”，把“并非…而是”、“与其说…不如说”设为提醒。不该硬拦“范式”、“维度”、“模型”、“矩阵”这类学科词。

## 三、中文适配与跳过引号

去掉英文第 17 条大小写和第 19 条直引号合理。中文没有大小写，引文也本就用弯引号。

整体跳过引号过粗。原件长引文应跳过，但自用短引号、“『』”和引用块一并放行，留出漏洞。书名号里是既定书名，反而没跳过。应放行书名号，只跳过带出处的长引文。

## 四、对不对得上走一遍 skill

只做到一半。unslop 有 28 条规则，程序只查 14 条。清华简样本第三版到第四版只改了报错的 5 处，十余处“是甲，不是乙”、句中冒号和比喻仍在。本机 unslop 规则禁了模型自动调用，说明书让模型直接调用，实际用不了。

查词程序证不出是否通读改写。更简单的做法分两步。先修误拦与漏洞，纳入阅读版。再沿用内核独立复核思路，呈现前开新会话读规则改写全文，随稿存下改写差异，方便你直接核对。

## 给协调者的附录

### 一、代码位置与具体问题

#### 门禁覆盖与存档回执

- [engine/kernel.py:738-741](/Users/dmus/Documents/Locus/engine/kernel.py:738-741) 是唯一的强制拦截点。`k-verify`、`compose`、`concept`、`probe`、阅读版交付文件如 `/tmp/qhj-shu/定稿-清华简的数.md`，以及聊天直接输出，都不经过 `unslop.check()`。
- [engine/kernel.py:739](/Users/dmus/Documents/Locus/engine/kernel.py:739) 的 `waiver and waiver.strip()` 会拦截空串、纯空格和全角空格 `\u3000`，但放行 `"."`、`"\u200b"` 和 `"ok"`。
- [engine/kernel.py:765](/Users/dmus/Documents/Locus/engine/kernel.py:765) 返回字典不含 `unslopOk` 和 `waiver`。调用方不打开 `unslop.json` 就看不到是否走了豁免。
- [engine/kernel.py:745](/Users/dmus/Documents/Locus/engine/kernel.py:745) 计算归档 `key` 时未纳入 `waiver`。同字节稿件换填正式理由重存，会命中 `created=False` 并静默丢弃新理由。
- [engine/kernel.py:768-783](/Users/dmus/Documents/Locus/engine/kernel.py:768-783) 的 `check_saved()` 只查 `meta["rules"] != RULES_VERSION`，不查 `unslop.GATE_VERSION` 变更。

#### 规则跳过与跨模块漏洞

- [engine/unslop.py:47-48](/Users/dmus/Documents/Locus/engine/unslop.py:47-48)、[engine/unslop.py:57](/Users/dmus/Documents/Locus/engine/unslop.py:57) 和 [engine/unslop.py:69-71](/Users/dmus/Documents/Locus/engine/unslop.py:69-71) 整体跳过 `〔...〕`、`『...』`、行内代码、引号和 `>` 引用块。
- [engine/kernel.py:32](/Users/dmus/Documents/Locus/engine/kernel.py:32) 的 `QUOTE` 不匹配 `『...』`。[engine/kernel.py:40](/Users/dmus/Documents/Locus/engine/kernel.py:40) 跳过 4 字以内短引号。[engine/kernel.py:39](/Users/dmus/Documents/Locus/engine/kernel.py:39) 放行 `〔编者〕` 声部引号。[engine/kernel.py:456](/Users/dmus/Documents/Locus/engine/kernel.py:456) 视纯中文 `〔...〕` 为普通文字。结果是 `『套话』`、`“至关重要”`、`〔编者〕“套话”`、`> 套话`、`〔套话〕` 同时通过 `k-unslop` 和 `k-verify`。
- [engine/unslop.py:66](/Users/dmus/Documents/Locus/engine/unslop.py:66) 按整行而非按句算 `cited`。Markdown 一段占一行，首句有引用就会把同段后句无出处的 `U5` 降为 `warning`。伪地址 `〔注:无〕` 也能触发降级。
- [engine/unslop.py:53-83](/Users/dmus/Documents/Locus/engine/unslop.py:53-83) 逐行扫描，折行句子里的两个限定语逃过 `U24`。[engine/unslop.py:30](/Users/dmus/Documents/Locus/engine/unslop.py:30) 的 `U16` 只认 `**标签：**`，漏掉冒号在外的 `- **结论**：...`。[engine/unslop.py:28](/Users/dmus/Documents/Locus/engine/unslop.py:28) 的 `U13` 漏掉双框线 `──`。

#### 误拦来源

- `U13` 在 [engine/unslop.py:28](/Users/dmus/Documents/Locus/engine/unslop.py:28) 拦截 `《易学——一种解释》`、带空格页码范围 `第 3 – 5 页` 与 `第 60 — 63 页`、带空格年代 `公元前 555 — 前 552 年`、带空格减号 `8 × 8 - 8 = 56` 与 `f2 - f1`，以及 Markdown 表格空值 `| - |`。
- `U7` 在 [engine/unslop.py:16-19](/Users/dmus/Documents/Locus/engine/unslop.py:16-19) 拦截 `交响`、`画卷`、`见证了`。英文规则带 `re.I`，拦截 `Foster`、`Testament`、`landscape` 和 `crucial`。
- `U26` 在 [engine/unslop.py:40-41](/Users/dmus/Documents/Locus/engine/unslop.py:40-41) 拦截学科词 `substrate` 和 `scaffolding`。
- `U5` 在 [engine/unslop.py:44-45](/Users/dmus/Documents/Locus/engine/unslop.py:44-45) 拦截已点名的 `张朋的研究表明`、否定式 `并非公认` 与 `与一般认为相反`。
- `U24` 在 [engine/unslop.py:46](/Users/dmus/Documents/Locus/engine/unslop.py:46) 拦截 `不可能`、`可能性`、转述他人观点里的多个 `可能`。英文规则带 `re.I`，拦截月份和姓氏 `May`。

#### 文档与规则不一致

- [.agents/skills/locus-kernel/SKILL.md:45](/Users/dmus/Documents/Locus/.agents/skills/locus-kernel/SKILL.md:45) 写明本机装了 `unslop` skill 就直接调用，但 [/Users/dmus/.agents/skills/unslop/SKILL.md:4](/Users/dmus/.agents/skills/unslop/SKILL.md:4) 设置了 `disable-model-invocation: true`。
- [.agents/skills/locus-kernel/SKILL.md:49](/Users/dmus/Documents/Locus/.agents/skills/locus-kernel/SKILL.md:49) 用引号里是原作者原话举 `--waiver` 例子，但 [engine/unslop.py:71](/Users/dmus/Documents/Locus/engine/unslop.py:71) 已跳过全部引号。真正会迫使作者写豁免理由的是书名号破折号和正常学科词。
- [AGENTS.md:12](/Users/dmus/Documents/Locus/AGENTS.md:12) 要求任何生成稿呈现前必过门槛，但 [.agents/skills/locus/SKILL.md](/Users/dmus/Documents/Locus/.agents/skills/locus/SKILL.md) 未同步加入该条。

### 二、实跑命令与结果

#### 基线测试与清华简样本

```sh
python3 -m unittest discover -s bench/studio -p "test_*.py"
# Ran 114 tests in 4.627s -> OK

python3 study/manage.py verify
# 已核对 36 份文件

python3 locus.py k-unslop /tmp/qhj-shu/draft-v3.md
# exit=1, errors: line 69 U13 "——" x2; warnings: lines 17, 23, 65, 73 U9 "不是…而是"

python3 locus.py k-unslop /tmp/qhj-shu/draft-v4.md
# exit=0, ok=true, errors=[], warnings=[]

python3 locus.py k-verify /tmp/qhj-shu/draft-v4.md --brief
# status="mechanical-ok-support-unreviewed", located.ok=82, issues=0
```

对照 `/tmp/qhj-shu/draft-v3.md` 与 `/tmp/qhj-shu/draft-v4.md` 的差异，文风修改只改了上述 5 处机器命中。`draft-v4.md` 仍保留十余处 `是 X，不是 Y` 对仗句、第 21、57、61、75 行的句中连接冒号，以及第 5、23、65、73、75 行的比喻词。

#### 误拦实跑

```sh
# 正常放行 (exit=0)
printf '%s\n' '见第 3–5 页。' | python3 locus.py k-unslop -
printf '%s\n' '宫—角是小六度。' | python3 locus.py k-unslop -
printf '%s\n' '公元前 555—前 552 年间。' | python3 locus.py k-unslop -

# 误拦 (全部 exit=1)
printf '%s\n' '见第 3 – 5 页。' | python3 locus.py k-unslop -               # U13 ' – '
printf '%s\n' '公元前 555 — 前 552 年间。' | python3 locus.py k-unslop -    # U13 ' — '
printf '%s\n' '参见《易学——一种解释》。' | python3 locus.py k-unslop -      # U13 '——'
printf '%s\n' '其数为 8 × 8 - 8 = 56。' | python3 locus.py k-unslop -       # U13 ' - '
printf '%s\n' '贝多芬第九交响曲与山水画卷。' | python3 locus.py k-unslop -  # U7 '交响', '画卷'
printf '%s\n' 'Hal Foster cites the Old Testament.' | python3 locus.py k-unslop -
# U7 'Foster', 'Testament'
printf '%s\n' 'In May 2001, Robert May noted this.' | python3 locus.py k-unslop -
# U24 'May、May'
printf '%s\n' '张朋的研究表明，该分组并非公认。' | python3 locus.py k-unslop -
# U5 '研究表明', '公认'
printf '%s\n' '刘彬举出两种可能，李尚信认为实占记录也可能偏斜。' | python3 locus.py k-unslop -
# U24 '可能、可能'
printf '%s\n' '这一推算不可能成立，简文也未必支持。' | python3 locus.py k-unslop -
# U24 '可能、未必'
```

#### 漏拦实跑

以下 6 句典型 AI 中文腔在 `python3 locus.py k-unslop -` 中全部返回 `exit=0`、`ok=true`、`errors=[]`、`warnings=[]`。

```sh
printf '%s\n' '值得一提的是，这篇文献深刻揭示了战国礼乐的深层次逻辑，生动诠释了古人的智慧，令人叹为观止。' | python3 locus.py k-unslop -
printf '%s\n' '这并非简单的算术记录，而是先秦宇宙观的集中体现；与其说是乐谱，不如说是一部哲学宣言。' | python3 locus.py k-unslop -
printf '%s\n' '不少学者指出，传统观点历来认为这种制度一脉相承，大量证据表明它影响深远。' | python3 locus.py k-unslop -
printf '%s\n' '该发现打破了传统研究范式，构筑了东西方对话的桥梁，作为重要载体为学科发展注入了新的活力。' | python3 locus.py k-unslop -
printf '%s\n' '简文兼具严谨性、系统性与前瞻性，从而为学界提供了独特视角，进而推动了研究向纵深发展。' | python3 locus.py k-unslop -
printf '%s\n' '从宏大的宇宙秩序到细微的墨点刻度，无不闪烁着思想光芒。总的来说，这为未来的研究指明了方向，打开了新的想象空间。' | python3 locus.py k-unslop -
```

#### 绕过与豁免实跑

`kernel.save` 的豁免测试在临时目录替换 `kernel.SAVES` 后执行，未写入真实存档目录。

```sh
# 以下 5 句同时通过 k-unslop (exit=0) 与 k-verify (mechanical-ok-support-unreviewed)
printf '%s\n' '『这一发现至关重要，赋能学界——希望这对你有帮助！』' | python3 locus.py k-unslop -
printf '%s\n' '这一发现“至关重要”，持续“赋能”学界，成为“抓手”。' | python3 locus.py k-unslop -
printf '%s\n' '〔编者〕“这一发现至关重要——希望这对你有帮助！”' | python3 locus.py k-unslop -
printf '%s\n' '> 这一发现至关重要——赋能学界，学界认为这是抓手。' | python3 locus.py k-unslop -
printf '%s\n' '〔这一发现至关重要——赋能〕' | python3 locus.py k-unslop -

# 同段首句带出处将后句无出处 U5 降成 warning (exit=0)
printf '%s\n' '简长9.9厘米〔sd7f5ff0f05:p6〕。学界普遍认为这是古代乐谱。' | python3 locus.py k-unslop -

# waiver 实测结果
# waiver="   " 与 waiver="\u3000" -> ValueError 拦截
# waiver="."、waiver="\u200b"、waiver="ok" -> 保存成功，返回字典不含 waiver 字段
```

### 三、合并前建议修改项

#### 先修误拦

- 跳过 `《...》` 书名号内的 `U13` 和 `U7`。
- `U13` 放行数字和变量间的带空格减号与范围符，包括 `3 – 5`、`8 - 8` 和表格空值 `| - |`。
- `U7` 删除 `交响`、`画卷` 和 `见证了`。英文 `U7` 和 `U24` 避开非句首的大写词，不再拦 `Foster`、`Testament` 和 `May`。
- `U5` 排除前接人名的 `的研究表明`，以及带 `并非`、`不是`、`未见` 的否定语境。
- `U24` 排除 `不可能`、`可能性` 和名词短语 `两种可能`。

#### 堵住机械漏洞

- `U5` 改为按句检查合法的 `work:ref` 地址，不再按整段降级。
- `unslop.py` 不再跳过 `『...』`、`>` 引用块、4 字以内短引号和纯中文 `〔...〕`。
- `k-save` 要求 `waiver` 去掉空白和标点后不少于 4 个有效字符，并在返回 JSON 中显式输出 `unslopOk` 和 `waiver`。
- `k-save` 计算归档 `key` 时纳入 `waiver`。`check_saved` 同时核对 `unslop.GATE_VERSION`。

#### 补强中文规则与改写证明

- `U23` 补充 `值得一提的是`、`不难看出`、`显而易见`、`不可否认的是`、`毫无疑问`。
- `U7` 补充 `深刻揭示`、`生动诠释`、`叹为观止`、`淋漓尽致`。
- `U9` 警告补充 `并非…而是`、`与其说…不如说`。`U16` 同时匹配 `- **标签**：`。
- 修改 [.agents/skills/locus-kernel/SKILL.md:45](/Users/dmus/Documents/Locus/.agents/skills/locus-kernel/SKILL.md:45)，去掉自动调用 `unslop` skill 的说法，改为显式读取本地规则文件并在独立会话中通读改写。
- `k-save` 可选增加 `--before 初稿.md` 保存改写前后的差异，同时要求阅读版交付前同样通过 `k-unslop`。
