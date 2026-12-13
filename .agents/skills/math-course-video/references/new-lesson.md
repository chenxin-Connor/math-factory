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

阶段命令统一是这个形式（在项目根目录执行，`<lesson>.pipeline.json` 是流程配置）：

```bash
export PATH="$PWD/.conda-env/bin:$PATH" MPLBACKEND=Agg    # latex、manim 都在环境里
.conda-env/bin/python code/pipeline.py course lessiondesign/<lesson>.pipeline.json --stage <阶段>
```

一节十几分钟的课全量构建约 10–15 分钟，放在后台跑：

```bash
setsid nohup .conda-env/bin/python code/pipeline.py course \
  lessiondesign/<lesson>.pipeline.json --stage build > /tmp/<lesson>-build.log 2>&1 < /dev/null &
```

上次构建被中断过会留下 `newvideo/<lesson>/.lock`，先删掉再启动。`--stage build` 和
`--stage verify` 都会跑全部关卡，关卡不过时构建直接报错，错误信息里是镜头号和原因。

| 阶段 | 命令 | 通过条件 |
|---|---|---|
| source | `--stage source` | 原片、音轨、转写齐全，转写覆盖整片 |
| knowledge | `--stage knowledge` | 知识库每个章节、概念都能回指原片时间戳 |
| 教学稿 | 编辑 `<lesson>.json`；`pipeline.py validate lessiondesign/<lesson>.json` | `validate` 通过；术语表 `terms` 齐全（见 terminology.md）；历史背景通过 `history_qc`（见第 3 节末尾） |`pipeline.py validate lessiondesign/<lesson>.json` | `validate` 通过；术语表 `terms` 齐全（见 terminology.md） |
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

### 历史背景：另起一步查证和撰写

历史背景在原片里没有，要另外查、另外写，放在第 4 步之前，因为它决定了片头之后的第一块板。

1. **查证**：围绕本课的问题，查清四件事——它因什么而被提出、最早由谁在哪一年解决、做法后来经过哪些人发展（命名、推广、严格化）、今天在哪些领域是常用工具。优先用原始文献、期刊页面、数学史综述；百科只用于核对年份，并和一份一手或学术来源一起引用。每一条说法都要能指到一份文献的链接。
2. **核对数学**：读一遍所引文献对定理的陈述，确认年份、人物归属和本课定理的关系。与本课定理相近而不同的著名定理（例如本课的「用 C^∞ 函数一致逼近」和「魏尔斯特拉斯多项式逼近」），在历史里会自然出现，必须写明两者的区别，并按 terminology.md 的做法只在这一章放行它。
3. **规划板面**：历史用一块板（`layout: left-right`，`boards[0]`，镜头 `p00-01`）。在镜头的 `visual.timeline` 里给每句口播各写一项：`label`（时间轴上的一行，年份加人名）、`stage`（图形，取 `code/manim/history.py` 的 `STAGES` 已有的一种，或在本课场景的 `history_stages` 里新画）、`formula`（这一句对应的 LaTeX）、`note`（至多三行说明）。
4. **写文案**：8 句左右，每句说一件事，年份一律写阿拉伯数字（台词、字幕、板面、文献题名都是「1950年」这种写法，不写「一九五零年」）；配音由 `spoken_math` 按位读成「一九五零年」，不要为了迁就 TTS 把台词写成汉字数字。每句在 cue 上标 `history: {year, sources}`，现状那一句 `year: null`。在 spec 顶层写 `history`（`chapter`、`note`、`sources[]`，每条有 `id / year / title / url`），在 `terms.entries` 里登记出现的术语、人名、奖项并给英文名，在 `knowledge.extra_chapters` 里登记这一章。
5. **过门禁**：`python code/history_qc.py lessiondesign/<lesson>.json`、`term_qc.py`、`speech_qc.py` 都要通过再构建。

## 4. 教学稿怎么写

- **片头与片尾**：在 spec 的 `cards` 里写三样文字，流水线自动把它们做成片头卡和片尾卡
  （各 5 秒，无口播，只有配乐；代码在 `code/manim/cards.py`）：
  - `cards.opening.question`：片头卡上的问题，就是 `objectives[0]` 那个问句；
  - `cards.closing.note`：片尾卡上的主线，一行一个阶段，写成字符串数组（1–3 行）；
  - `cards.series`：课题上方的小字（课程或系列名），没有就留空。
  课题取 spec 的 `title`。卡片上的文字同样过术语与语体关卡：用标准名称并带英文原名，
  不加横杠、序号等装饰。
- `speech` 是念出来的话：短句、自然连接、偶尔向观众提问。`caption` 是字幕，可用数学
  记号。两者分开写，改一处必须同时改另一处。
- **不复读、不播音**：一条 cue 讲完一件事就往下走，不把刚说的半句换个说法再说一遍；
  不用「换句话说/这正是/值得注意的是/这一点很关键」，也不用「首先其次最后」。
  写完跑 `python code/speech_qc.py lessiondesign/<lesson>.json` 清掉问题
  （详见 [narration.md](narration.md)）。
- **公式密集的行加 `focus`**：讲到哪一项，只有那一项亮金色，同行其余部分保持原样，不压暗。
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
| 历史背景关卡失败（`history_qc`） | 缺年份或文献、年份倒序、少于三个年份、位置不在最前、不在 1–3 分钟内 | 按 `problems[].rule` 改 spec：补 `history.sources` 和 cue 的 `history`；没有出处的说法删掉；写长了就合并节点 |
| 时长关卡提示历史背景过长或过短 | 历史背景不在 1–3 分钟（60–180 s）内 | 超过 3 分钟：删掉与问题的历史、发展、现状无关的枝节；不足 1 分钟：三件事里通常漏了一件，补上并附文献。不要靠压缩正文给历史章腾时间，也不要放慢语速凑时长 |
| 时长明显短于原片 | 内容被压缩或删减 | 回到转写补全内容（尤其是证明的每一步）；不要放慢语速凑时长 |
| 术语关卡失败 | 名称未登记、量词缺失、禁用写法出现 | 改 spec 的 `terms` 与正文，重建后重跑；不要改渲染帧 |
| 版面关卡失败 | 文字互相重叠、压容器、出画 | 改场景代码的布局参数，重建 |
| 运动关卡失败 | 镜头全程静止 | 给镜头一个真实的动画动作 |
| `Opening check failed … opens_blank` | 镜头切进来半秒后画面还是空的 | 配图先 `pin()` 再挂更新函数；空白页第一行用 `row_plan(…, empty=True)`；图示镜头的第一个动作走 `self.cue`（0.2 s 内开始）。改完用 `code/shot_frames.py` 抽该镜头开头的帧自己看一遍 |
| 构建一启动就退出，提示 `.lock` | 上一次构建被中断 | 删除 `newvideo/<lesson>/.lock` 后重新启动 |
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
5. 上传：`.conda-env/bin/python code/deploy_lesson.py <lesson>` 把 `lesson.mp4` 和
   `lesson.srt` 传到课程服务器，并逐个核对公网地址上的文件大小与本机一致。
   地址是 `https://xlab.xbotgo.cn/math-course/<lesson>/lesson.mp4`。只核对不上传加
   `--check`。连接信息来自 `~/.bashrc` 的 `SH_SERVER_HOST`、`SH_SERVER_PORT`、
   `SSH_SERVER_PRIVATE_PATH`，不要把它们写进文档或提交。
6. 提交：把 `code/`、`lessiondesign/` 里这一课的 spec 与场景文件、skill 文档的改动
   提交并推送，提交说明用中文。`newvideo/` 和 `originvideo/` 不进 git。

上传给审片人看，和「可以交付」是两件事：审片过程中随时可以上传新成片；正式交付以
`--stage ship` 通过为准。

## 7. 改一课（审片之后的修改循环）

1. **读批注**。审片人在工作台（`--stage review`）里把意见钉在帧、区域或时间段上；
   Agent 通过 MCP 的 `list_notes`、`read_conversation` 读批注和对话，改稿前先用
   `read_source` 读原片转写与教案大纲。
2. **找到该改的文件**。只改源头，不改渲染出来的帧。

   | 批注说的是 | 改哪里 |
   |---|---|
   | 文案、术语不准、播音腔 | spec 里的 `speech` 和 `caption` 同时改；公式念错改 `spoken` 或 `code/spoken_math.py` |
   | 文字或公式重叠、位置不对、颜色字号不统一 | 场景文件 `lesson-NN-scenes.py` 的布局，或 spec 的 `rows` / `layout` |
   | 标题、页眉 | 只经 `tokens.header`；页眉不跟台词变 |
   | 某一步太快或太慢 | 该镜头的 `pause_ms`、拆 cue，或场景里那个动作的时长 |
   | 台词讲的对象和画面在变的对象对不上 | spec 的 `visual`（`diagram`、`rows`、`figure`） |
   | 内容缺失、证明跳步 | 回到原片转写补镜头，核对 `source` 时间戳 |

3. **重建并自己先看**。`--stage build` 会跑全部关卡；再用 `code/shot_frames.py`
   抽出被批注的镜头，确认改动的效果：
   ```bash
   .conda-env/bin/python code/shot_frames.py <lesson> p04-01 p06-01
   .conda-env/bin/python code/shot_frames.py <lesson> p03-02 --offsets 0,30,60,120,240
   ```
   默认抽每个镜头开头 0、15、30、60 帧（前两秒）。镜头开头最容易出问题：配图没归位、
   空白页在等口播，都发生在这里。
4. **复核**。审片台点「同步成片」，逐条看 before / after，确认后标 `verified`。
5. **签收与交付**。批注全部 `verified` 后由审片人签收，`--stage ship` 通过，再上传。

改动范围决定重建花多久：

| 改了什么 | 重建范围 |
|---|---|
| 只改 `speech` / `caption` | 重新合成这一句的配音、重渲染这一个镜头，其余镜头用缓存。例外：这次改动若把某个章节的切点挪动了进度条上一像素以上，进度条各段长度随之改变，全部镜头重渲染 |
| 只改 spec 的 `cards`（片头的问题、片尾的主线） | 只重渲染两张卡片，其余镜头用缓存 |
| 改这一课的场景文件或 spec 的画面字段 | 这一课的全部 Manim 镜头重渲染 |
| 改 `code/manim/` 下的共享文件（tokens、scroll_board 等） | 所有课的镜头缓存都会失效 |
