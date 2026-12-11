# 教学稿与分镜

新课程先起骨架，再填内容：

```sh
.conda-env/bin/python code/pipeline.py scaffold lesson-03 --title "课程标题" --url "https://…"
```

每节课用一份 JSON 编排。参考 [测试课规格](../code/fixtures/lesson.json)，把拟好的课存为本目录下的 `<lesson-id>.json`。

课程制作先经过 Obsidian 知识库。`course --stage knowledge` 会把原片转写、章节音频和起始/中段/结束关键帧写入 `obsidian/<lesson-id>/`，并生成知识点地图、原片教学拆解、重构教案和分镜草稿。编辑教案时，给每个概念、章节和镜头保留原片时间区间；镜头的台词、字幕和动画动作应能回指知识库中的证据。知识库的视觉方向也应登记公共动效库编号，例如本课使用 `M1 白板手绘讲解`。

1. 阅读素材包里的转写和原字幕，按需回看原片。提取概念、例题、原片时间戳与待核对点，写入 `source_takeaways`。校对数学记号及其读法。
2. 确定受众 `audience`、前置知识 `prerequisites` 和可验证的学习目标 `objectives`。
3. 选择自己的解释、例子和练习。把教学顺序写入 `teaching_sequence`，把检验题和答案写入 `checks`。
4. 把每个需要精确同步的事件拆成独立镜头。写好 `speech`（实际读法）、`caption`（可用数学符号）和 `headline`（画面信息）。`pause_ms` 是口播之后继续留屏的时间。片段的画面与音频同帧起播。需要在一句中途出现的公式或高亮，拆成前后两个片段。
5. `renderer` 为 `remotion` 时生成标题/讲解卡片。为 `manim` 时可传 `visual.count` 使用内置圆点场景，也可提供同一目录下的 Python 文件 `manim_module` 与类名 `manim_scene`。自定义场景通过 `LESSON_SHOT` 读取该镜头的 JSON，其中 `frames` 是镜头帧数，帧率由 Manim 配置提供。

较长的镜头可用 `cues` 将口播细分成子句，每段都提供 `speech` 和 `caption`，依次拼接的口播应与镜头的 `speech` 一致。子句按各自 WAV 的时长生成字幕。

[集合论第一课](lesson-01.md)是课程规格示例。它使用 `course_board` 声明章节与画板内容，可用 `build … --rate 185 --plate-export` 输出。该方式将 Remotion 的讲解卡与字幕按子句渲染为定格画板，再以原帧率合入 Manim 片段和配音。

核心动画可在镜头中设置 `manim_full_frame: true`。Manim 将占满画幅，Remotion 叠加字幕。Manim 的 `LESSON_SHOT` 会额外提供 `cue_timing`，各子句的 `from` 和 `frames` 均以镜头局部帧表示，可用于触发绘制、移动、替换或高亮。[第一课第二版](lesson-01-v2.json)展示了这个用法。

教学设计是编辑工作。Codex 或其他编辑者按以上步骤写出规格，流水线负责结构校验和可重复执行的制作环节。
