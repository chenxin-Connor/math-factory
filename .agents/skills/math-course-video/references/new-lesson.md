# 新课：从起课到交付

一节课的固定路径。命令在项目根目录执行，`<lesson>` 指课程 id（例如 `lesson-03`）。

## 1. 起课

```bash
.conda-env/bin/python code/pipeline.py scaffold <lesson> \
  --title "课程标题" --url "https://www.youtube.com/watch?v=..."
# 本地视频：把 --url 换成 --media /path/to/lecture.mp4
```

生成三份文件：`lessiondesign/<lesson>.pipeline.json`（流程配置）、`<lesson>.json`（教学稿与
分镜）、`<lesson>-scenes.py`（Manim 场景）。骨架已通过结构校验，但内容全是占位符，
必须逐项替换。硬性默认值来自 `code/defaults.py`，不要在每份 manifest 里重复声明：
时长 8–10 分钟、本地 Qwen 配音与口语化 instruct、章节切点配乐重音。

## 2. 各阶段的关卡

| 阶段 | 命令 | 通过条件 |
|---|---|---|
| source | `--stage source` | 原片、音轨、转写齐全，转写覆盖整片 |
| knowledge | `--stage knowledge` | 知识库每个章节、概念都能回指原片时间戳 |
| 教学稿 | 编辑 `<lesson>.json` | `validate` 通过；术语表 `terms` 齐全（见 terminology.md） |
| preview | `--stage preview` 或 `--stage studio` | 实测时长落在 `duration_seconds` 内；口播像讲课 |
| build | `--stage build` | 导出 MP4、SRT、`timeline.json`、`technical-qc.json` |
| verify | `--stage verify` | 同步、运动、版面、术语、知识库全部 `passed` |
| review | `--stage review` | 人工在时间线上批注，逐条验收后签收 |
| ship | `--stage ship` | 自动关卡 + 签收都通过，才算可交付 |

## 3. 教学稿怎么写

- `speech` 是念出来的话：短句、自然连接、偶尔向观众提问。`caption` 是字幕，可用数学
  记号。两者分开写，改一处必须同时改另一处。
- 每个需要精确同步的事件拆成独立镜头；一句中途出现的公式或高亮拆成前后两个镜头。
  较长镜头用 `cues` 分句，拼接后的 `speech` 必须与镜头 `speech` 完全一致。
- 公式只能用 `MathTex`/`formula()`。中文不能放进 `\text{}`（pdflatex 无法排版 CJK）。
- 全屏演示用 `manim_full_frame: true`，Manim 通过 `self.cue(index, offset)` 把动作挂到
  口播的语义点；`visual.diagram` 对应场景文件里的 `diagram_<name>`。
- 画真实函数、真实数据。装饰性曲线如果与所讲数学不一致，算正确性缺陷。

## 4. 常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| 时长 6 分钟 | 缺讲解节拍 | 补例子、补"为什么需要这个假设"、补小结卡；不要放慢语速 |
| 术语关卡失败 | 名称未登记、量词缺失、禁用写法出现 | 改 spec 的 `terms` 与正文，重建后重跑；不要改渲染帧 |
| 版面关卡失败 | 文字互相重叠、压容器、出画 | 改场景代码的布局参数，重建 |
| 运动关卡失败 | 镜头全程静止 | 给镜头一个真实的动画动作 |
| 同步关卡失败 | 音画时间轴漂移 | 检查分句 WAV 实测时长与 `voiceCues` |
| ship 失败 | 有未验收批注 / 未签收 / 成片已重建 | 在审片台逐条验收并重新签收 |

## 5. 交付前

1. `--stage verify` 全绿，`production-qc.json` 里的 `environment` 记录了构建版本。
2. 审片台所有批注 `verified`，审片人已点「审完签收」。
3. `--stage ship` 通过。
4. 改过流水线、模板或关卡后，`python code/selftest.py` 必须全绿。
