# 项目公共动效库

## 选风格

[打开离线挑选器](sources/code-animation-prompts/skills/code-animation-prompts/assets/library/风格挑选.html) · [浏览全部编号](sources/code-animation-prompts/docs/STYLES.md) · [上游许可与来源](sources/code-animation-prompts/LICENSE.md)

`sources/code-animation-prompts/` 保留了完整上游快照，包括 341 个风格提示词、196 张静帧、3 个原始示例视频、HTML、工具和许可。固定版本为 [2e6396a](https://github.com/XiaoyeCodes/code-animation-prompts/tree/2e6396abb45c2d183e91bc5a6583597411860217)。项目技能 `$code-animation-prompts` 指向同一份素材。

在教学稿或分镜的画面说明里记下风格编号和用途。例如 `M1 白板手绘讲解 · 定义盖章后再出现例子`。已有组件可以直接导入，选中的风格提示词则用来指导 Remotion 或 Manim 实现。使用上游素材时保留原始署名和适用许可。

```sh
.venv/bin/python .agents/skills/code-animation-prompts/scripts/styles.py search 水墨
.venv/bin/python .agents/skills/code-animation-prompts/scripts/styles.py show M1
```

## 复用组件

在 Remotion Studio 左侧的 `MotionLibrary` 文件夹预览项目组件。

| 组件 | 用途 |
| --- | --- |
| [TitleReveal](../code/remotion/motion/TitleReveal.tsx) | 标题淡入。传入 `text`，可用 `fadeSeconds` 调整时长。课程里的 Remotion 标题卡正在使用它。 |

新增跨课复用的 Remotion 动效放在 `code/remotion/motion/`，为它在 Studio 注册一个短预览，并在这里记录用途与参数。
