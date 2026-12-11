# 数学视频课程制作流水线

以一节课为单位，把参考素材、教学规格、制作代码和成片分开保存。

| 目录 | 内容 |
| --- | --- |
| `originvideo/<lesson-id>/` | 下载或导入的源媒体、提取音轨、字幕与来源记录 |
| `obsidian/<lesson-id>/` | 从原片音频、转写和关键帧生成的 Obsidian 知识库与证据索引 |
| `asr/` | Faster Whisper 转写脚本与本地 `asr/models/large-v3/` 权重 |
| `lessiondesign/` | [教学稿与分镜规格](lessiondesign/README.md) |
| `motion-library/` | [公共动效库](motion-library/README.md)，含风格参考、离线挑选器和 Studio 组件索引 |
| `code/` | 命令行入口、TTS 对齐、Manim 和 Remotion 渲染 |
| `newvideo/<lesson-id>/` | 成片、字幕、共享时间轴与验收记录 |

## 安装与测试

在新克隆的仓库中，运行 `git submodule update --init` 获取固定版本的公共动效库。原视频、模型权重、Obsidian 证据和成片由各工作区单独保存。

在项目根目录执行。系统依赖为 macOS 的 `say`、Python 3.11、Node.js、FFmpeg、FFprobe、pkg-config、Cairo、Pango。下载 YouTube 时还需要 yt-dlp。渲染默认使用 Remotion 的浏览器。

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r code/requirements.txt
npm ci --prefix code/remotion
.venv/bin/python code/pipeline.py smoke
```

Linux 可以用 `bash scripts/bootstrap_env.sh` 创建项目专用的 Python 3.12 Conda 环境。脚本会把核心依赖安装到 `.conda-env`，随后执行 `source .conda-env/bin/activate`，再运行 `bash scripts/install_qwen.sh` 安装本地中文 ASR/TTS 后端。两个脚本都会禁用 user site，避免混入系统 Python 包。Qwen 脚本会在环境没有 Torch 时安装 CUDA 12.8 版本，已有 Torch 时保留现有版本。

### Linux 字体与下载器

Manim 场景默认使用 macOS 的 `PingFang SC` 和 `STIX Two Math`。在 Linux 上，场景会自动回退到 `Noto Sans CJK SC` 和 `DejaVu Sans`；缺少前者时中文会变成方框，缺少后者时 `ℤ`、`ℝ` 这类符号会被拆成错误的字形。用 `fc-list :lang=zh family` 和 `fc-match "DejaVu Sans"` 确认字体已安装。

下载 YouTube 源片需要 `yt-dlp` 能调用 JavaScript 运行时来解挑战。把 Deno 装到环境的 `bin` 目录即可：

```sh
DENO_INSTALL="$PWD/.conda-env" sh /path/to/deno/install.sh
yt-dlp --cookies-from-browser chrome --remote-components ejs:github --list-formats <url>
```

`--cookies-from-browser` 用于读取本机浏览器登录态；`--remote-components ejs:github` 让 yt-dlp 下载 challenge 求解脚本，缺它时只能拿到 360p 以下的受限格式。

### 本地中文 ASR 与 TTS

效果优先时，课程配置可以使用 Qwen3-ASR-1.7B、Qwen3-ForcedAligner-0.6B 和 Qwen3-TTS-12Hz-1.7B-CustomVoice。它们支持中文和数学讲解场景，模型按首次运行自动从 Hugging Face 下载。16GB RTX 3080 使用 `float16`，ASR 与 TTS 在不同阶段串行占用 GPU。安装时执行 `bash scripts/install_qwen.sh`。脚本处理 Qwen3-ASR 与 Qwen3-TTS 对 Transformers 补丁版本的不同锁定。

需要中文本地 ASR 与 TTS 时，可以在 manifest 中设置以下字段：

```json
"reference": {
  "archive": "../originvideo/lesson-01",
  "asr_backend": "qwen3",
  "asr_model": "Qwen/Qwen3-ASR-1.7B",
  "asr_forced_aligner": "Qwen/Qwen3-ForcedAligner-0.6B",
  "asr_device": "cuda:0"
},
"render": {
  "tts": {
    "backend": "qwen3",
    "model": "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
    "speaker": "dylan",
    "language": "Chinese",
    "device": "cuda:0"
  }
}
```

原有的 Faster Whisper 和 macOS `say` 后端仍然可用。ASR 命令可用 `--backend qwen3` 切换，TTS 由 manifest 的 `render.tts.backend` 选择。

Qwen3-TTS 普通话音色可用 `uncle_fu`、`dylan`、`eric`、`vivian` 和 `serena`。课程默认使用 `dylan`，适合成熟男性讲解并带北京口音。`eric` 带四川口音。

英文搬运课使用 Faster-Whisper 的 `large-v3`，并指定 `asr_language: "en"`。北欧英语素材可设置 `asr_profile: "nordic-english"`，流水线会加入丹麦、挪威、瑞典、芬兰和冰岛口音提示，并保留数学术语。16GB RTX 3080 使用 GPU 推理时设置 `asr_device: "cuda"` 和 `asr_compute_type: "float16"`。需要更强的领域词汇提示时，可增加 `asr_initial_prompt`。

```json
"reference": {
  "archive": "../originvideo/lesson-en",
  "asr_backend": "faster-whisper",
  "asr_model": "large-v3",
  "asr_language": "en",
  "asr_profile": "nordic-english",
  "asr_device": "cuda",
  "asr_compute_type": "float16",
  "asr_initial_prompt": "Mathematics lecture. Preserve mathematical names and symbols."
}
```

测试入口使用自带的数圆点短课，默认输出到 `newvideo/_smoke`。用 `--voice` 和 `--rate` 调整 macOS 配音。用 `--browser` 传入浏览器可执行文件。重跑时相同的配音和 Manim 片段可从输出目录的 `.assets` 复用。

## 单课制作

新课程用起课模板生成骨架，再填教学内容：

```sh
.conda-env/bin/python code/pipeline.py scaffold lesson-03 --title "课程标题" --url "https://www.youtube.com/watch?v=..."
```

每节课从用户提供的原视频开始。用 [第一课第二版的配置](lessiondesign/lesson-01.pipeline.json) 作模板。配置里的相对路径以配置文件所在目录为准。

| 配置 | 用途 |
| --- | --- |
| `reference.archive` | 本课的原片素材目录，用于复用已有的原片、音轨和转写 |
| `reference.url` / `reference.media` | 新建原片素材目录时，填 YouTube 链接或本地视频路径，二选一 |
| `reference.transcript` | 可选的已校对转写。未提供转写时，从原音轨调用本地 Faster Whisper。其他模型可用 `reference.asr_model` 指定 |
| `spec` / `output` | 教学与分镜 JSON、成片目录。保留旧版时使用新的成片目录 |
| `knowledge_base` | Obsidian vault 输出目录；保存原片证据、知识点地图、重构教案和分镜草稿 |
| `duration_seconds` | 可选。省略时按原片时长计算容差（`DURATION_TOLERANCE`，默认 0.9–1.15 倍），保证内容不压缩也不注水；显式填写则以其为准 |
| `render` | 配音音色、语速、渲染并发和是否采用画板导出。预览与出片读同一配置 |

```sh
.venv/bin/python code/pipeline.py course lessiondesign/lesson-01.pipeline.json --stage source
```

源片归档完成后，先生成 Obsidian 知识库。这个阶段会从原片抽取单声道音频片段、章节起始/中段/结束关键帧，解析带时间戳转写，并写出可回指证据的知识点地图、概念页、原片教学拆解、重构教案和分镜草稿：

```sh
.venv/bin/python code/pipeline.py course lessiondesign/lesson-01.pipeline.json --stage knowledge
```

打开 `obsidian/<课程名>/00-课程索引.md` 开始编辑。编辑者先在 `04-重构教案.md` 和 `05-分镜草稿.md` 中确认概念顺序、台词、动画动作与原片证据，再把最终内容写回 `lessiondesign/<lesson>.json`。没有现成教案时也可以先运行 `knowledge`；流水线会按整片建立一个待拆分章节，等待编辑者补充章节区间后再重新生成。

打开生成的 `reference.json`，对照原片、转写和可用的来源字幕，列出原片时间段、知识点、新稿时间段及改写决定。按 [教学与分镜规格](lessiondesign/README.md) 编写新稿，保留要覆盖的知识点、约定和例题，在分镜里记录动画动作与对应讲解。核心演示可用全屏 Manim；片头、过渡和字幕用 Remotion。声音以分句 WAV 实测时长定位，字幕可采用与口播读法不同的数学记号。

```sh
# 在 Studio 审片。使用 --port 选择端口
.venv/bin/python code/pipeline.py course lessiondesign/lesson-01.pipeline.json --stage studio
# 需要只准备预览时间轴时，用 --stage preview

# 导出 MP4、SRT、预览时间轴及验收记录
.venv/bin/python code/pipeline.py course lessiondesign/lesson-01.pipeline.json

# 验收既有成片。加 --readback 可对成片音轨跑一次 ASR
.venv/bin/python code/pipeline.py course lessiondesign/lesson-01.pipeline.json --stage verify
```

如需以本机 Chrome 代替 Remotion 自带浏览器，在导出命令加 `--browser '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'`。单独操作还可以用 `pipeline.py ingest`、`preview`、`studio`、`build`。

## 在 Remotion Studio 审片

本项目在 `.agents/skills/` 安装了 Remotion 官方技能。编辑动画时用 `remotion-markup`，预览时用 `remotion-studio`，出片时用 `remotion-render`。

`preview` 准备配音、Manim 片段和预览时间轴。`studio` 打开 `Lesson` 合成，可拖动播放头检查念到术语时的画面和字幕。JSON 教学稿改动后，在另一个终端重跑 `preview`，Studio 会重新加载预览时间轴。用相同的音色和语速参数执行 `preview` 与 `build`。已有测试成片时，可以直接用 `studio newvideo/_smoke` 预览。

技术验收检查分辨率、帧数、整片解码、SRT 与时间轴一致性，以及导出音轨的分句时间是否与 TTS 对应。`production-qc.json` 还记录在最终画面中检测到运动的全屏 Manim 镜头。启用 `--readback` 时，另外输出 `readback/spoken.json` 等转写文件。知识点覆盖、符号读音、动画节奏和配乐听感交由审片人按 `review.md` 验收。

## 制作工作流（固化版）

一节课从起课模板开始，按七个阶段推进，每个阶段都有可验收的产物。全流程的硬性默认值集中在 [`code/defaults.py`](code/defaults.py)：与原片等长、本地 Qwen 配音与口语化 instruct、章节切点配乐重音。所有命令在项目根目录执行，激活环境后用 `.conda-env/bin/python`（macOS 为 `.venv/bin/python`）。

```mermaid
flowchart LR
    A[原片归档] --> B[知识库]
    B --> C[教学稿与分镜]
    C --> D[Studio 预览]
    D --> E[导出与验收]
    E --> F[审片台人工复核]
    F -.批注与对话.-> C
```

| 阶段 | 命令 | 产物与验收点 |
| --- | --- | --- |
| 0 起课 | `scaffold <id> --title "…" --url <链接>` | `lessiondesign/<id>.pipeline.json`、`<id>.json`、`<id>-scenes.py`：已通过结构校验的骨架，含标准视觉语言与 `cue()` 同步写法 |
| 1 源片 | `course <manifest> --stage source` | `originvideo/<id>/`：源片、音轨、转写、来源记录。确认时长与转写覆盖整片 |
| 2 知识库 | `course <manifest> --stage knowledge` | `obsidian/<课程>/`：8 章、概念页、章节音频与关键帧、知识点地图、重构教案、分镜草稿。逐条确认能回指原片时间戳 |
| 3 教学稿 | 编辑 `lessiondesign/<lesson>.json` | 每个镜头写 `speech`（实际读法）、`caption`（可用数学记号）、`headline`（画面标题）和动画动作。核心演示用 `manim_full_frame`，片头片尾用 Remotion |
| 4 预览 | `course <manifest> --stage studio` | 打开 Remotion Studio，拖播放头逐镜检查口播对齐、符号写法、动画时机。改完 JSON 重跑 `preview` 即可热加载 |
| 5 导出 | `course <manifest> --stage build` | 成片、SRT、`timeline.json`、`technical-qc.json`、`production-qc.json`。验收见下 |
| 6 复核 | `course <manifest> --stage review` | 打开审片台：在时间线上圈区域、写批注、改文案，与 Agent 对话。批注存 `review.json`，重建后自动抓同帧做 before/after。全部批注验收后由审片人点「审完签收」，签收绑定这一版成片的文件指纹 |
| 7 交付 | `course <manifest> --stage ship` | 全部自动关卡 + 人工签收都通过才算可交付；未签收、有未验收批注、或成片已重建，都会失败并说明原因 |

### 时长与口播（每节课的硬要求）

- **时长与原片等长**：省略 `duration_seconds` 时按原片时长取 0.9–1.15 倍作为区间，构建超范围直接失败。时长明显短于原片说明内容被压缩——回到转写把内容（尤其是证明的每一步）补全，不要放慢语速凑时长。
- **内容以原稿为准，完整提取后再写稿**：先完整提取转写中的每个对象、每条性质、证明的每一步，再消化整理，最后才转成口播。证明保留原稿的每一步与原顺序，口语化只改说法，不删内容。
- **口播要像人在讲课**：短句、自然的连接词、偶尔向观众提一个问题；不要书面从句、不要"首先/其次/因此"的排比、不要播音腔。`speech`（读出来的话）与 `caption`（字幕、可写记号）分开写，两者都要过术语关卡——口语化不等于不严谨。
- **文案修改必须同时改口播与字幕**，只改字幕会让音画不同步。

### 审片台（人工复核工作台）

`--stage review` 启动本地工作台（`code/review-studio/`，只依赖标准库）：

- 左栏是**批注 / 对话 / 素材池**；中间是画面与多轨时间线（画面、字幕、配音、配乐），配乐轨上标出章节切点。
- 批注有三种位置：**单帧**（`N`）、**圈画区域**（`R` 框选 / `F` 自由圈画，坐标归一化）、**时间段**（`I` / `O`）。时间线下方每句字幕带「改这句」，生成 `textEdit` 批注。
- 状态机 `todo → fixed → verified`（可 `reopened`）。重建后「同步成片」按文件指纹发现成片变化，把同一条批注的帧重新抓取，给出 before/after 对比。
- 交接：**复制给 Agent**（Markdown + JSON，含帧号与区域坐标）、**导出单文件审阅包**（自包含 HTML，帧图内嵌，可离线打开）。
- **签收**：全部批注 `verified` 后，审片人点「审完签收」，`review.json` 写入绑定成片指纹的 `signoff`。成片重建后签收自动失效，必须重看。`--stage ship` 把这条人工关卡变成机器可查的门槛。
- **MCP**：`code/review-studio/mcp_server.py` 暴露 `list_lessons / read_timeline / list_notes / add_note / update_note / read_conversation / say / read_cuesheet / review_status`，Agent 直接读同一份 `review.json`；签收只能由人在浏览器里完成。

### 背景配乐

bed 由本地模型生成（`lessiondesign/<lesson>-bgm.wav`，整片循环，约 -26 LUFS，首尾淡入淡出），切点重音由代码叠加：`pipeline.timeline()` 在混音前调用 `music.apply_cue_accents()`，在每个**章节起始帧**垫一个低频重音加少量高频泛音，所以画面切换时音乐同步落点。`render.music_cues: false` 可关闭。章节与切点表由 `curl -s "http://127.0.0.1:8765/api/cuesheet?id=<lesson>"` 导出，也是转场音效与参考片节奏分析的输入。详见 skill 的 `references/music.md`。

### 时间轴与配音对齐

配音按分句生成 WAV，用**实测时长**定位，不用估算。每个镜头的 `voiceCues` 记录子句相对帧位置；`manim_full_frame` 镜头额外拿到 `cue_timing`，Manim 用 `self.cue(index, offset)` 把动画动作挂到口播的语义点上。导出后 `narration_check` 用 20ms 包络相关度（±40ms 搜索窗）验证成片音轨与 WAV 一致，低于 0.50 直接失败。

### 自动验收与交付门槛

导出后 `verify` 阶段依次运行，任一失败则不出 `production-qc.json`。`production-qc.json` 还记录构建环境（Python / Manim / ffmpeg / Remotion 版本与 git 提交）和人工复核状态，便于复现和交接：

1. **技术验收**（`inspect_video`）：分辨率、帧数、整片可解码、SRT 与时间轴一致。
2. **声音与运动**（`course_qc`）：89 条旁白包络相关度；30 个全屏 Manim 镜头在成片中是否检测到运动。
3. **版面验收**（`layout_qc`）：把每个 Manim 镜头的 `construct()` 跑到最终状态（动画直接跳到 alpha=1，不渲染帧），在场景图上算文字包围盒，报告三类问题——文字互相重叠、文字压到描边容器、文字出画。这是从 [SGA](https://arxiv.org/html/2607.18116v2) 学到的做法：符号域里的确定性检查比看截图可靠，也不会漏掉中间帧才出现的问题。
4. **原稿覆盖**（`source_coverage`）：每个镜头标注它覆盖的原片时间戳，关卡检查整章没有超过 120 秒的空白。声明 `fidelity: "full"` 的课程有空白即失败，保证证明按原稿走完、没有跳步。
5. **术语验收**（`term_qc`）：每节课的 `terms` 术语表是必填项，缺表即判失败。逐条检查概念是否登记了中文名、英文名与记号，名称是否登记为标准名或别名，记号有没有把 ℝⁿ 的范数写成 `|x|`，定理有没有写全量词，以及易混定理（例如把本课的光滑逼近说成魏尔斯特拉斯多项式逼近）有没有被误用。这一条是唯一能拦住"数学上错了但画面看不出来"的关卡。

### 流水线自检

改动流水线、模板或任何验收关卡后，运行秒级自检（不渲染）：

```sh
.conda-env/bin/python code/selftest.py
```

它检查默认值、每份 spec 的结构校验、已有成片的术语与版面关卡、审片签收状态机（未签 / 有未验收批注 / 签收过期三种阻断，以及签收通过），以及起课模板能否生成合法课程。这是流水线自身的回归测试。

### 数学术语的严格性

术语、记号、量词三样东西在缩略图里都看不出来，但对数学课是硬伤。每节课的 spec 必须带 `terms`（标准中文名 + 英文名 + 别名 + 禁用写法），概念必须标 `kind`（触发量词检查）和 `space`（触发范数检查）。完整规则、术语表格式与复核流程见 `math-course-video` skill 的 [references/terminology.md](/home/ethan/.codex/skills/math-course-video/references/terminology.md)。复核顺序固定为：术语 → 记号一致性 → 定理量词 → LaTeX 使用 → 版面 → 运动，改完必须重建让关卡重跑，不允许只改渲染结果。

### 字幕：只出外挂文件（既定约定）

成片不烧录口播字幕，`lesson.srt` 单独导出。交付时 MP4 与 SRT 一起给；平台上传用 SRT，
本地播放器（VLC 等）会自动加载同名 SRT 并用它自己的字号渲染——这是播放器行为，不是成片问题。
关闭字幕即回到无口播文字的纯净画面。若将来要改，先在 `render` 里加显式开关，
不要逐课手工改渲染结果。

### 画面组织：模块间翻页，模块内滚动

一个知识模块占一块板：相关事实、证明步骤在同一画面上逐条出现，写满后镜头下移继续
（`code/manim/scroll_board.py` 的 `ScrollBoard`，镜头之间用 `carry_rows` 续接），
换板只发生在章节或对象改变时。字幕里每个数学术语第一次出现时带英文原名，
例如「标准磨光子（standard mollifier）」，由术语关卡强制检查。

### 视觉规范

- **画布** 1280×720 / 30fps。安全边距左右 64px、上下 44px。
- **配色** 深墨蓝底 `#0b1626`，主文字 `#f2f6fb`，次要 `#9fb3c8`，强调薄荷绿 `#5ee6c0`，警示珊瑚 `#ff9b86`，第三色琥珀 `#ffc978`。Remotion 与 Manim 共用同一组色值（`code/remotion/motion/TitleReveal.tsx` 导出，`lesson-01-v2-scenes.py` 顶部常量）。
- **字体** 中文 `PingFang SC` → Linux 回退 `Noto Sans CJK SC`；数学 `STIX Two Math` → 回退 `DejaVu Sans`。缺字体时 `ℤ`、`ℝ` 会被拆成错误字形，用 `fc-match` 确认。
- **版式** 标题在左上，章节名小字在上、标题在下，下方一条短薄荷绿强调线；右上角是章节进度条。正文区用极淡点阵做空间参照，避免纯黑的空旷感。
- **符号** 数学符号是主角：片头卡把 `∈`/`∉` 放大到 132px 作为视觉锚点，旁边配小字语义标注。公式统一用等宽感更强的数学字体，字号 52–94。

### 背景音乐

用本地 MusicGen 生成，不调外部 API。

```sh
# 生成（约 47 秒出 70 秒素材，RTX 3080 上小模型约 2GB 显存）
/home/ethan/miniconda3/envs/musicgen/bin/python scripts/generate_bgm.py

# 后处理成无缝循环底噪（切稳定段 + 2 秒交叉淡化 + 降到 -26 LUFS）
.conda-env/bin/python scripts/loop_bgm.py
```

MusicGen 长时长会衰减（70 秒素材里 26–47 秒几乎静音），所以取开头的稳定段做循环，而不是整段铺。循环版预先压到约 −26 LUFS，`Music` 组件再以 0.12 音量叠加并做首尾淡入淡出，有效响度落在旁白下方约 20dB。

课程配置里用 `music` 指向音频文件（相对 `spec` 所在目录），流水线会把它复制进 `.assets/`：

```json
"music": "lesson-01-bgm.wav"
```

保留 `"music": "original-ambient"` 则走内置的合成氛围垫乐。

### Linux 环境要点

- 字体与 Deno 见上文「Linux 字体与下载器」。
- MusicGen 在独立 Conda 环境 `/home/ethan/miniconda3/envs/musicgen`（torch 2.1.0），与项目环境（torch 2.9.1）不兼容，不要装进 `.conda-env`。
- MusicGen 生成长任务用 `setsid nohup ... &` 脱离会话，否则会随终端关闭被杀。

### 数学公式必须用 LaTeX 排版

Manim 有两套文字系统，用途不同，不要混用：

| 用法 | 组件 | 说明 |
| --- | --- | --- |
| 中文叙述、标题、注释 | `Text`（Pango） | 只排字符，不排公式 |
| 公式、分数、上下标、大型运算符 | `MathTex` | 真的调用 LaTeX，产出矢量路径 |

`MathTex` 的链路是 `latex → dvi → dvisvgm → SVG → Manim 矢量路径`，所以分数线会堆叠、括号会随内容变高、`\|x\|` 会排成真正的范数符号。用 `Text` 写 `e^{...}` 只会得到字符拼接的效果。

本机的 TeX 装在用户目录，不需要 sudo：

```sh
# 一次性安装（约 52MB，含 latex / dvisvgm）
curl -sL -o /tmp/TinyTeX.tar.xz \
  https://github.com/rstudio/tinytex-releases/releases/download/v2026.12.04/TinyTeX-1-linux-x86_64-v2026.12.04.tar.xz
tar -xf /tmp/TinyTeX.tar.xz -C "$HOME"
export PATH="$HOME/.TinyTeX/bin/x86_64-linux:$PATH"
tlmgr install standalone preview babel-english amsmath amsfonts dsfont dvisvgm

# 让流水线不依赖 shell 的 PATH
for b in latex pdflatex dvisvgm kpsewhich; do
  ln -sf "$HOME/.TinyTeX/bin/x86_64-linux/$b" .conda-env/bin/$b
done
```

`code/pipeline.py` 的 `run()` 会把当前解释器的 `bin` 目录放到 PATH 最前，所以无论是否激活环境，Manim 都能找到 LaTeX。写公式时注意：`\text{}` 里不要放中文（pdflatex 排不了 CJK），中文用 `Text` 单独排版。

### 借鉴的视频生产方法

- [SGA: Plug & Play Geometric Verification for Educational Video Synthesis](https://arxiv.org/html/2607.18116v2)：对 LLM 生成的 Manim 代码做部分执行，抽取符号场景图，算包围盒与对象间距，确定性检出空间冲突后只针对冲突做定向修正。其 MVQS 指标在版面问题上优于 VLM 评审。本项目的 `layout_qc` 就是这个思路的最小实现。
- [LLM2Manim](https://arxiv.org/abs/2604.05266)：人在环中的 STEM 动画流水线，教学意图先于代码。
- 代码驱动范式（[综述](https://raw.githubusercontent.com/mlresearch/v306/main/assets/chen26bx/chen26bx.pdf)）：把教学查询映射为可执行 Manim 代码，可复现、可精确控制，优于像素空间扩散。
