# 新课：从起课到交付

一节课的固定路径。命令在项目根目录执行，`<lesson>` 指课程 id（例如 `lesson-03`）。

**动工前先读 [design-principles.md](design-principles.md)**：设计原则、视觉语言、
硬规则与交付前总检查表都在那里。这份文件只讲操作顺序。

## 1. 起课

```bash
.conda-env/bin/python code/pipeline.py scaffold <lesson> \
  --title "课程标题" --url "https://www.youtube.com/watch?v=..."
# 本地视频：把 --url 换成 --media /path/to/lecture.mp4
```

生成三份文件：`lessiondesign/<lesson>.pipeline.json`（流程配置）、`<lesson>.json`（教学稿与
分镜）、`<lesson>-scenes.py`（Manim 场景）。骨架已通过结构校验，但内容全是占位符，
必须逐项替换。硬性默认值来自 `code/defaults.py`，不要在每份 manifest 里重复声明：
时长与原片等长（`DURATION_TOLERANCE` 内，内容不压缩也不注水）、本地 Qwen 配音与
口语化 instruct、章节切点配乐重音。

## 2. 各阶段的关卡

| 阶段 | 命令 | 通过条件 |
|---|---|---|
| source | `--stage source` | 原片、音轨、转写齐全，转写覆盖整片 |
| knowledge | `--stage knowledge` | 知识库每个章节、概念都能回指原片时间戳 |
| 教学稿 | 编辑 `<lesson>.json` | `validate` 通过；术语表 `terms` 齐全（见 terminology.md） |
| preview | `--stage preview` 或 `--stage studio` | 实测时长落在原片时长的容差内；口播像讲课 |
| build | `--stage build` | 导出 MP4、SRT、`timeline.json`、`technical-qc.json` |
| verify | `--stage verify` | 同步、运动、版面、术语、**语体与读法**、知识库全部 `passed` |
| review | `--stage review` | 人工在时间线上批注，逐条验收后签收 |
| ship | `--stage ship` | 自动关卡 + 签收都通过，才算可交付 |

## 3. 先提取，再规划板面，最后才写稿

顺序是硬性的：**提取 → 板面与动画 → 文案**。先想清楚画面，文案才不会像生成的。

1. **完整提取**：读整章转写，列出原片讲的每一个对象、每一条性质、证明的每一步，
   记下时间戳。这一步不许筛选，也不许先想"哪些可以省"。
2. **消化整理**：把提取结果按知识模块归类，标出模块之间的依赖关系。
3. **规划板面与动画**（写进 spec 的 `boards[]`，每块板有 `id / chapter / layout /
   purpose / items / animation / shots`）：
   - 这块板回答什么问题、放哪些内容（`items` 按揭示顺序列）；
   - 用什么布局表达关系：`rows`（清单/推导）、`left-right`（对象 | 性质）、
     `top-bottom`（结论 | 支撑图）、`replace`（同一对象变形）；
   - 怎么动：逐行 Write、Transform 变形、focus 高亮、镜头滚动，各自挂在哪句口播上；
   - 每个对象回答一句"它长什么样"（3b1b 的第一原则，见 design-principles.md §1）；
   - `objectives[0]` 写成一个问句，整节课回答它。
   起草可以用 `python code/board_plan.py lessiondesign/<lesson>.json --write`，
   但布局与动画必须由编辑逐块决定，不能停在自动草稿上。
4. **再写文案**：把板面计划转成口播。口语化只改变说法，不改变内容；证明按原稿
   的步骤与顺序走。

## 4. 教学稿怎么写

- `speech` 是念出来的话：短句、自然连接、偶尔向观众提问。`caption` 是字幕，可用数学
  记号。两者分开写，改一处必须同时改另一处。
- **不复读、不播音**：一条 cue 讲完一件事就往下走，不把刚说的半句换个说法再说一遍；
  不用「换句话说/这正是/值得注意的是/这一点很关键」，也不用「首先其次最后」。
  写完跑 `python code/speech_qc.py lessiondesign/<lesson>.json` 清掉问题
  （详见 [narration.md](narration.md)）。
- **公式密集的行加 `focus`**：讲到哪一项，那一项亮金色，其余压暗。
  一行里有三个以上语义单元、口播会逐个提到时才加；`part` 必须是本行 tex 的子串且不重叠。
- **画面文字只用角色**：字号与颜色一律来自 `tokens.style(role)`，
  页眉一律由 `tokens.header` 画；场景里不出现数字字号或颜色字面量。
- 每个需要精确同步的事件拆成独立镜头；一句中途出现的公式或高亮拆成前后两个镜头。
  较长镜头用 `cues` 分句，拼接后的 `speech` 必须与镜头 `speech` 完全一致。
- 公式只能用 `MathTex`/`formula()`。中文不能放进 `\text{}`（pdflatex 无法排版 CJK）。
- 全屏演示用 `manim_full_frame: true`，Manim 通过 `self.cue(index, offset)` 把动作挂到
  口播的语义点；`visual.diagram` 对应场景文件里的 `diagram_<name>`。
- 画真实函数、真实数据。装饰性曲线如果与所讲数学不一致，算正确性缺陷。

## 5. 常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| 时长明显短于原片 | 内容被压缩或删减 | 回到转写补全内容（尤其是证明的每一步）；不要放慢语速凑时长 |
| 术语关卡失败 | 名称未登记、量词缺失、禁用写法出现 | 改 spec 的 `terms` 与正文，重建后重跑；不要改渲染帧 |
| 版面关卡失败 | 文字互相重叠、压容器、出画 | 改场景代码的布局参数，重建 |
| 运动关卡失败 | 镜头全程静止 | 给镜头一个真实的动画动作 |
| 同步关卡失败 | 音画时间轴漂移 | 检查分句 WAV 实测时长与 `voiceCues` |
| 语体关卡失败 | 复读、播音腔、TTS 读不出的符号 | 按 `speech_qc.py` 的输出改 `speech`；新符号加进 `spoken_math` 的读法表，或在 spec 的 `spoken` 里给本课读法 |
| 听到的公式和屏幕不一致 | TTS 拿到了原始记号 | 检查 `production-qc.json` 的 `spoken_narration`，补读法规则后重建（配音缓存按重写后的文本哈希，会自动重新合成） |
| ship 失败 | 有未验收批注 / 未签收 / 成片已重建 | 在审片台逐条验收并重新签收 |

## 6. 交付前

先过 [design-principles.md §4 的总检查表](design-principles.md#四交付前总检查表)，
逐项打勾；打不了勾的不算完成。然后：

1. `--stage verify` 全绿，`production-qc.json` 里的 `environment` 记录了构建版本。
2. 审片台所有批注 `verified`，审片人已点「审完签收」。
3. `--stage ship` 通过。
4. 改过流水线、模板或关卡后，`python code/selftest.py` 必须全绿。
