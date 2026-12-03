# Locus 上下文参考

本文档记录 Locus（`/Users/dmus/Documents/Locus`）的模块分层、配置解析、数据契约与变更边界，供修改代码或接入新项目前查阅。

## 1. 四层呈现与服务路由

本地 HTTP 服务入口为 [engine/reader.py](../engine/reader.py) 中的 `Reader`（继承 [engine/service.py](../engine/service.py) 的 `Handler`，默认端口 `8427`）。`/health` 返回 `app: "deep-reading-palace-v1"`（及 `product: "Locus"`）。

| 呈现层 | 访问路由 | 前端文件 | 后端核心模块 | 数据目录 |
| --- | --- | --- | --- | --- |
| 全篇工坊 `studio` | `/studio`、`/studio/reference`、`/works` | `reader/{edition,studio,work,scene,evidence,rehearse,routes,my-argument,experiment,frontispiece,lenses,notebook,overview}.*` | `engine/{folio,composition,wiki,monograph,notebook,lenses,research,illustration,argdown,discovery,work_reader}.py` | `palace/readings/`、`palace/works/<id>/`、`palace/personal/<id>/` |
| 图读与检验 `atlas` | `/atlas` | `reader/{atlas,plates,connections,recall,cast,roles,diagrams,reasons,reason-trial,personal-rule,logic}.*` | `engine/{atlas,diagrams,reasons,argdown,section_figures,parallel_reading}.py` | `atlas/*.json`、`atlas/{structure,lab,recall,lenses,reasons,diagrams,figures}/` |
| 推理研读 `inquiries` | `/inquiry` | `reader/{inquiry,journal}.*` | `engine/{inquiries,inquiry_seed,continuation}.py` | `inquiries/<id>/` |
| 地标专题与测试 `topics` | `/`、`/baseline`、`/study/` | `web/*`、`reader/{app,bridge}.*`、`study/*` | `engine/{service,releases,intake,synthesis,baseline,material,arguments,retrieval}.py` | `topics/<id>/`、`study/` |

- `Reader.ordinary()` 在渲染 `/` 时通过 `<script type="importmap">` 把 `/web/catalog.js` 映射到 `/reader/bridge.js`，并在返回 HTML 字符串中把标题与商标替换为 `Locus`，不修改磁盘上受锁保护的 [web/index.html](../web/index.html)。
- 通用接口统一通过 `/api/studio/*`、`/api/atlas*`、`/api/reason/*`、`/api/diagram/*`、`/api/inquiries*`、`/api/work*`、`/api/continue/*` 访问；写操作 `POST` 均校验本机 `Host`、`Origin` 与 `Content-Type: application/json`。

## 2. 配置解析与多项目接入

全部路径与环境变量解析集中在 [engine/config.py](../engine/config.py)，且 [engine/catalog.py](../engine/catalog.py) 在运行时动态读取 `catalog.HOME`（不能在导入期冻结 `HOME`，以免破坏测试中的 `mock.patch.object(catalog, "HOME", ...)`）。

### `reading_roots(home=None)` 优先级

始终把 `home / "palace" / "readings"` 排在第一位，其后按以下唯一生效分支追加并去重：

1. **CLI 运行时覆盖**（`config.configure(projects, readings, sources)`，对应 `--project`、`--readings`、`--sources`）：若设置了 `projects` 或 `readings`，只解析这些项目/目录，跳过环境变量与本地配置文件。
2. **显式环境变量**（`LOCUS_PROJECT` 或 `LOCUS_READINGS` / `PALACE_READINGS`）：按 `os.pathsep` 拆分解析；此分支**故意不读取** `locus.local.json`，保证测试隔离（例如 `PALACE_READINGS=...` 或空目录脱离测试）。
3. **当前工作目录与本机登记**：若 `cwd != home` 且存在 `cwd / ".locus.json"`，先读取其 `projects` / `readings`（仅声明项目而未写 `readings` 时默认取 `cwd / "deep-reading"`）；再读取 `home / "locus.local.json"`（模板见 [locus.example.json](../locus.example.json)）。

> 引擎绝不自动回退扫描 `home.parent / "deep-reading"`，防止误扫同级非精读目录。

### 项目清单 `.locus.json` 与原件查找

- 项目根目录的 `.locus.json` 可声明 `"readings"` 与 `"sources"`（相对项目根目录路径，字符串或数组）；缺省分别回退到 `<project>/deep-reading` 与 `<project>/research`。
- `locus.py link <project_dir>` 调用 `config.register_project()`，将绝对路径去重写入 `home / "locus.local.json"`；加 `--init-manifest` 可在项目缺失 `.locus.json` 时创建默认清单。
- `Archive.original()` 按以下顺序定位 `source.path_or_url`（忽略 `http(s)://` 链接）：
  - 绝对路径：存在则直接返回；否则在 `config.source_roots(self.root, HOME)` 中按文件名查找。
  - 相对路径：依次尝试 `archive.root.parent.parent / p`、`archive.root / p`，以及各 `sroot` 下的 `sroot / p` 与 `sroot / p.name`。
- `source_roots()` 依次汇总 CLI `--sources`/`--project`、`LOCUS_SOURCES`/`PALACE_SOURCES`、`LOCUS_PROJECT`、`archive.root.parent.parent`（`.locus.json` 与 `research/`）、非 `home` 的 `cwd / ".locus.json"` 以及 `home / "locus.local.json"`。

### 环境变量兼容表

| 新变量 | 兼容旧变量 | 作用域 | 说明 |
| --- | --- | --- | --- |
| `LOCUS_PROJECT` | — | `config.py` | 研究项目根目录（`os.pathsep` 分隔） |
| `LOCUS_READINGS` | `PALACE_READINGS` | `config.py` | 精读父目录列表（`os.pathsep` 分隔） |
| `LOCUS_SOURCES` | `PALACE_SOURCES` | `config.py` | 原件 PDF/EPUB 搜索目录 |
| `LOCUS_TOPICS` | `PALACE_TOPICS` | `releases.py` | 专题根目录，默认 `HOME / "topics"` |
| `LOCUS_MODEL` | `PALACE_MODEL` | `composition.py`、`locus.py` | 默认 `gpt-6.2-astra` |
| `LOCUS_EFFORT` | `PALACE_EFFORT` | `composition.py` | 默认 `high` |
| `LOCUS_WORKERS` | `PALACE_WORKERS` | `composition.py` | 默认 `1`，上限 `3` |

## 3. 数据契约

### 3.1 `checkpoint.json`（v1 与 v2）

- `schema_version` 允许 `"1"` 或 `"2"`。必需顶层结构包含 `source`（`source_id`、`title`、`creators`、`edition`、`format`、`path_or_url`；可选 `fingerprint_target`、`fingerprint_strength`、`locator_policy`）与 `reading_plan`（`section_order` 数组，含 `section_id`、`heading_path`、`source_span`、`status`、可选 `note_path`）。
- 兼容保护：`schema_version == "1"` 且 `format == "markdown"` 且 `purpose == "Universal Memory Palace ingestion"` 时，强制把所有节状态视为 `"unread"`，避免把未经研读的提取段落当作已读笔记。
- 已读判定集合 `READ = {"read", "targeted-read"}`。节笔记从 `sections/*.md` 按最长 `section_id` 前缀匹配，或按 `note_path`（必须位于 `archive.root` 内）覆盖。
- 分页文本 `source.md` 以 `<!-- pdf-page: N -->`（1 基物理页）切分；非 PDF 文本按行号区间（`L<start>–L<end>`）或唯一标题定位。
- 源文件核验状态 `sourceStatus`：
  - `"verified-original"`：存在本地原件且 SHA-256 匹配 `source_id`（`sha256:<64hex>`），非弱指纹；若 `fingerprint_target == "source.md"` 且强指纹，优先核对 `source.md` SHA-256。
  - `"unverified"`：本地有原件但无强 SHA-256 或标记为 `weak`。
  - `"text-only"`：无原件但存在 `source.md`。
  - `"notes-only"`：无原件也无 `source.md`，仅能引用精读笔记。
  - `"detached-exemplar"`：未挂载外部 `deep-reading` 档案时，由已发布的示范成稿回退生成只读视图。

### 3.2 `folio` 指纹与稳定引用编号

[engine/folio.py](../engine/folio.py) 将单部作品整理为结构化工作底本（`REVISION = 1`）：

- **引用 ID 稳定性**：`stem = kind[0] + digest([source_id, kind, identity, text])[:12]`，同一页同文本重复出现时追加 `-2`、`-3`。在无关段落前后插行不会改变既有未改动段落的 ID，只更新行号。
- **图版 ID**：`"f" + digest([source_id, page, box, caption])[:12]`。
- **全篇指纹**：`fingerprint = digest([REVISION, result])`，覆盖作品元数据、`sections`、`chapters`、`references`、`figures` 与 `curatedRelease`。
- **失效契约**：`composition.load()`、`request_context()` 与 `check_edition()` 校验版本内保存的 `fingerprint`（以及跨作品方法迁移来源的 `from.method.fingerprint`）。一旦档案或图读变动导致指纹不匹配，`stale` 置为 `True`，禁止继续沿用旧版段落或直接发起续问。

### 3.3 脱离示例模式（`detached-exemplar`）

当外部精读档案未挂载（例如全新克隆 `Locus` 而未 `link` 研究项目）时：

- 内置 `luchai` 与 `explorable-interactive-media` 位于 `palace/readings/`，完整支持 `compile`、`folio.build`、`compose` 与 `--check`。
- `memory` 与 `music` 拥有跟踪在 Git 中的 `palace/works/<id>/{editions,monograph.json,argdown}` 以及 `atlas/`、`inquiries/` 数据。缺失原始档案时：
  - `composition.load()` 与 `composition.book_for()`（被 `/api/studio/notebook`、`/api/studio/compare`、`composition.export()` 共用）捕获 `folio.build()` 的缺失报错并调用 `_detached_book(work, row)`，从已存成稿、`monograph.json`、`corpus.json` 与 `atlas/{lenses,figures}/` 合成 `sourceStatus: "detached-exemplar"`、`stale: False` 的只读底本（`export()` 在此模式下跳过 `check_edition()`）。
  - `wiki.load_work()` 在缺失 `wiki.json` 且无对应档案时调用 `_synthesize_detached_work(wid)`。
  - `/api/studio/monograph`（`monograph.open_monograph()`）在活档案缺失时回退读取 `palace/works/<id>/monograph.json`；精读精选作品列表由 `monograph.reference_works()` 扫描 `atlas/*.json` 发现。
  - 需要原档案/原件的重新编创、页图渲染与核对操作仍会提示挂载对应研究项目。

### 3.4 `study/lock.json` 保护清单与冻结规程

[study/lock.json](../study/lock.json) 锁定 `protocol: "taosi-study-v1"`（`teachingRelease: "afcb089ad5b2780301c7"`），由 `python3 study/manage.py verify` 核验以下 **36 份文件**的精确 SHA-256 及总 `digest`：

- `study/`: `PROTOCOL.md`、`DESIGN.md`、`index.html`、`app.js`、`style.css`、`manage.py`、`analyse.py`
- `study/private/`: `REVIEW.md`、`keys.json`
- `study/items/`: `c1.json`、`c2.json`、`c3.json`、`delay-a.json`、`delay-b.json`、`demo.json`、`field-a.json`、`field-b.json`、`fixed-a.json`、`fixed-b.json`、`lookup-a.json`、`lookup-b.json`、`recall-a.json`、`recall-b.json`
- `web/`: `catalog.js`、`index.html`、`palace.css`、`palace.js`、`progress.js`、`views.js`
- `engine/`: `service.py`、`baseline.html`
- `topics/taosi/`: `releases/afcb089ad5b2780301c7/topic.json`、`releases/afcb089ad5b2780301c7/manifest.json`、`baselines/afcb089ad5b2780301c7.json`、`baselines/3d5b51856bb1dd833dc77a9494cb229d2f7f9d7d95c8083598608c023e1da8e5.zip`、`baselines/d55fce521df5e71cbeaa9e83c7aac2b3519fc1d0f2ca2b01d53bda1561312de5.zip`

任何修改都会导致 `verify` 失败。若需开始新一轮试验，必须先在旧版数据收齐后调用 `python3 study/manage.py freeze <release> --archive <旧副本路径>` 留存可复验旧版。

### 3.5 浏览器 `localStorage` 与导出兼容键

品牌更名为 `Locus` 时刻意保留下列前端键与格式标识，禁止擅自改名：

| 入口 | 键名 / 格式前缀 | 所在文件 |
| --- | --- | --- |
| 地标学习与正式测试 | ``reading-palace/1/${JSON.stringify(context)}[/mode]``；导出格式 `reading-palace-records-v1` | `web/palace.js`、`web/progress.js` |
| 正式测试运行态 | `study/` 下的当前 run 与记录前缀 | `study/app.js` |
| 全篇工坊 `studio` | `edition:<key>`、`palace-reference:<id>:<release>`、`palace-studio-notes-<workId>` | `reader/edition.js`、`reader/studio.js` |
| 图读随机试读 | `palace/reason-trial/<protocol>`（含 `/current`） | `reader/reason-trial.js` |
| 推理研读 `inquiries` | `inquiry/<id>/` | `reader/journal.js` |

## 4. 仓库与数据边界

- **Git 跟踪**（私有远端 `https://github.com/Bayern99/Locus.git`）：`engine/`、`locus.py`、`palace.py`、`打开 Locus.command`、`locus.example.json`、`reader/`、`web/`、`docs/`、`AGENTS.md`、`.context/`、`.agents/skills/`、`palace/corpus.json`、`palace/readings/{luchai,explorable-interactive-media}/`、`palace/works/{luchai,explorable-interactive-media}/`、`palace/works/{memory,music}/{editions,monograph.json,argdown}`、`atlas/`、`inquiries/`、`topics/` 的 JSON 与核证文本、`study/` 规程与题本、`bench/` 脚本与评测报告。
- **`.gitignore` 本机保留**：`.cache/`、`locus.local.json`、`palace/personal/`、`palace/works/{memory,music}/wiki.json`（由 `compile` 重建）、`topics/**/baselines/*.zip`、`topics/**/sources/`、`topics/**/leaves/`、`topics/**/audit/sources/`、`bench/**/*.zip`、`study/runs/`、`*.lock`、`.lock`。
- **外部研究项目独占**：原始 PDF/EPUB（`research/`）与大型 `deep-reading/` 档案留在各自项目目录，通过 `.locus.json` 与 `locus.local.json` 挂载。
