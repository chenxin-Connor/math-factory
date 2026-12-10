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

测试入口使用自带的数圆点短课，默认输出到 `newvideo/_smoke`。用 `--voice` 和 `--rate` 调整 macOS 配音。用 `--browser` 传入浏览器可执行文件。重跑时相同的配音和 Manim 片段可从输出目录的 `.assets` 复用。

## 单课制作

每节课从用户提供的原视频开始。用 [第一课第二版的配置](lessiondesign/lesson-01.pipeline.json) 作模板。配置里的相对路径以配置文件所在目录为准。

| 配置 | 用途 |
| --- | --- |
| `reference.archive` | 本课的原片素材目录，用于复用已有的原片、音轨和转写 |
| `reference.url` / `reference.media` | 新建原片素材目录时，填 YouTube 链接或本地视频路径，二选一 |
| `reference.transcript` | 可选的已校对转写。未提供转写时，从原音轨调用本地 Faster Whisper。其他模型可用 `reference.asr_model` 指定 |
| `spec` / `output` | 教学与分镜 JSON、成片目录。保留旧版时使用新的成片目录 |
| `knowledge_base` | Obsidian vault 输出目录；保存原片证据、知识点地图、重构教案和分镜草稿 |
| `duration_seconds` | 本课时长范围，单位秒。第一课设为 `[360, 480]` |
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
