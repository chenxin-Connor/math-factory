# 课程视频制作

- 每课以用户提供的原视频为依据。沿用 [单课流水线配置](lessiondesign/lesson-01.pipeline.json)，采集原片、音轨和转写，先做带源时间戳的知识点对照，再编写教学稿与分镜。
- 制作课程动画时，先查阅 [公共动效库](motion-library/README.md)。通过 `code-animation-prompts` 技能按编号或关键词查风格，并在课程分镜中记下采用的编号和用途。
- 使用项目中的官方 `remotion-markup`、`remotion-studio` 和 `remotion-render` 技能制作、预览和导出。跨课复用的 Remotion 动效存放在 `code/remotion/motion/`，并登记到 Studio 的 `MotionLibrary` 文件夹和公共动效库索引。
- 用实际口播时间轴触发核心 Manim 动画，通过 Studio 逐镜预览。导出后验收成片的配音对齐、动画、数学符号和授课节奏，再交付用户终审。

## 流程固化（所有课程复用）

- 新课先用 `code/pipeline.py scaffold <lesson> --title "…" --url <链接>` 生成配置、教学稿骨架和 Manim 场景文件，再填教学内容。硬性默认值在 `code/defaults.py`：与原片等长（不压缩内容）、本地 Qwen 配音、口语化口播、章节切点配乐重音。
- 内容以原稿为准：先完整提取转写，再消化整理，最后才写口播；证明保留原稿的每一步与原顺序，不得简化。
- 交付门槛是 `code/pipeline.py course <manifest> --stage ship`：自动关卡全部通过，且审片人在审片台签收了这一版成片。有未验收批注、未签收或成片已重建都会失败。
- 改动流水线、模板或任何验收关卡后，运行 `code/selftest.py`，必须全绿。
- 数学术语严格性（标准名、英文名、记号、量词、禁用写法）由 `code/term_qc.py` 在每次 verify 时强制执行，规则见 `math-course-video` skill 的 `references/terminology.md`。
