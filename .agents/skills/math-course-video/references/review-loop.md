# 人工复核工作台（每节课必走）

自动关卡查得出重叠、术语和量词，查不出"这一段讲得绕""这里的配乐盖过了人声"。
这类判断必须由人来做，而且要做在时间线上：一帧一帧地看，把意见钉在具体位置。
`code/review-studio/` 就是这条流水线上的人工环节。

## 启动

```bash
.conda-env/bin/python code/pipeline.py course lessiondesign/lesson-02.pipeline.json --stage review
# 或单独起：python code/review-studio/server.py 8765 lesson-02
```

工作台读三样东西，全部是普通文件，因此可以版本化、可以 diff：

| 文件 | 内容 |
|---|---|
| `newvideo/<lesson>/timeline.json` | 镜头、每句配音的帧号、字幕 |
| `newvideo/<lesson>/review.json` | 批注 + 审片人与 Agent 的对话 |
| `newvideo/<lesson>/review-frames/` | 批注时那一帧的 PNG（before / after） |

## 审片前：先读原片与教案

左侧栏「原片与教案」有两个视图，审片前先看，再开始挑毛病：

- **原片文案**：原片的整段转写，带时间码。点时间码，播放器跳到成片对应位置；
  播放时当前段落会高亮，可以边看边对照。
- **教案大纲**：这一课的章节划分、每块板的目的、要讲的公式与动画设计，
  以及覆盖它的镜头（点镜头名直接跳过去）。底下还有本课涉及的数学对象
  （名称、英文、记号、定义）。

这一步的作用是让审片判断"内容有没有讲全、顺序对不对、公式是不是原片那几个"，
而不只是"画面好不好看"。原片文案与教案也进导出的单文件审阅包和
MCP 的 `read_source`，所以 Agent 改稿前读的是同一份材料。

## 三种批注

- **frame 单帧批注**：暂停，按 `N`。自动抓取当前帧，意见永远带着它被写下的那一帧。
- **region 圈画区域**：按 `R` 拖框，或 `F` 自由圈画。坐标归一化到 0–1，
  存在 `note.region` 里，所以换分辨率也不会错位。适合"这块字压到线了"。
- **range 时间段**：`I` 入点、`O` 出点。适合"这一段节奏太赶"。

时间线下方的「文案与配音」逐句列出这一镜的**口播台词**（TTS 读的那句话）、**字幕**，以及
公式被改写后的 **TTS 读法**（与口播稿不同时才显示）。字幕是压缩过的书面语，一个镜头往往只有一句，
找某一句讲了什么要看口播台词这一行；公式念得对不对看 TTS 读法。

**改文案**走另一条路：时间线下面每一句字幕后面有「改这句」，打开的批注带
`textEdit{shotId, cueIndex, original, suggested}`。改文案必须改 spec 里的
`speech`（口播）和 `caption`（字幕），不要只改字幕。

## 状态机

`todo → fixed → verified`，也可以 `reopened`。`fixed` 表示"已经改了，等复核"。
成片重建后点「同步成片」：工作台用文件指纹发现成片变了，把同一条批注的帧
重新抓一遍，于是你看到的是同一帧的 before / after 对比，而不是重新找一遍位置。

批注记的是**成片里的绝对帧号**。镜头时长改了、前面插入了镜头（例如流水线现在给每节课
自动加的片头卡，让后面所有镜头后移 150 帧）之后，同一个帧号对上的已经不是原来的画面。
这时按批注的 `shotId` 把帧号改到新时间线里该镜头的对应位置（镜头内偏移不变，
`timeline.json` 给出每个镜头的 `startFrame`），再同步成片。Agent 改完片后顺手做这一步，
审片人就不用在成片里重新找位置。

## 签收

批注全部 `verified` 之后，审片人点「审完签收」。工作台在 `review.json` 写入

```json
"signoff": {"at": "2026-12-11T14:02:11", "reviewer": "reviewer",
            "video": {"mtime": 1765433000, "size": 48211034}, "frames": 15762}
```

`video` 是成片的文件指纹。成片重建后指纹变化，签收自动失效，必须重看——这是
`--stage ship` 检查的第一件事。签收只能由人在浏览器里完成，Agent 不能代签。

## 与 Agent 的接口

- **复制给 Agent**：Markdown + JSON，含帧号、时间段、区域坐标、逐句文案。
- **导出单文件审阅包**：`/api/export?id=<lesson>` 生成一个自包含 HTML，
  帧图以 base64 内嵌，发给别人也能打开（对应"单文件可读可改"的思路）。
- **MCP**：`code/review-studio/mcp_server.py` 提供
  `list_lessons / read_timeline / read_source / list_notes / add_note / update_note /
  read_conversation / say / read_cuesheet`。审片人在浏览器里说的话，Agent 通过
  `read_conversation` 读到；改稿前用 `read_source` 读原片转写与教案大纲；
  Agent 改完，用 `say` 回到同一个对话里。

## 复核清单

1. 每条 `P0` 都有明确的修改动作，而不是"这里不太好"。
2. 先读过「原片与教案」，确认这一课的章节划分、公式和证明步骤与原片对得上。
3. 听一遍公式密集的镜头：TTS 念出来的公式和屏幕上的是否一致
   （`production-qc.json` 的 `spoken_narration` 给出实际送进 TTS 的文本）。
4. 讲到公式某一项时，那一项是否亮起来（`focus`），观众能不能跟着找到。
5. 圈画区域批注的区域坐标能对上画面（缩略图里看一眼）。
6. 改文案批注同时改了口播与字幕，且术语仍然合规（`term_qc` 会再跑一遍）。
7. 对话里的要求都已经落到具体批注或回复里。
8. 重建后所有 `fixed` 批注都经过一次 before/after 目视确认，再标 `verified`。
9. 全部批注验收后签收；`--stage ship` 通过才交付。签收后若再改片，重走复核与签收。
