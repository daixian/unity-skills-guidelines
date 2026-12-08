---
name: unity-skills-guidelines
description: 通过官方 Unity CLI 选择编辑器、编译项目、运行临时 C#、读取 Console、执行 Unity Test Framework 测试及截取 Game 或 Scene 视图。组合场景操作和物体拍摄使用 Xuexue Toolkit。
---

# Unity 项目自动化规范

从 Unity 项目根目录运行以下命令。用 `unity --format json pipeline editors` 列出编辑器，或用 `python .agents/skills/unity-skills-guidelines/scripts/unity_connect.py --json` 确认当前项目的实例。指定目标时，官方 CLI 用 `--project-path .`，同一项目有多个实例时再加 `--pid <PID>`。本 Skill 的 Python 脚本用 `--target <PID>`。

## Play 模式收尾

使用 Unity 编辑器的任务结束前，检查目标编辑器的 Play 状态。若仍处于 Play 模式，默认停止播放并返回 Edit 模式。需要保留运行现场给用户查看时，暂停播放并确认已暂停。任务交付时，编辑器必须处于 Edit 模式或已暂停的 Play 模式。

## 能力路由

- 一条现成 CLI 能完成的操作直接调用。组合场景查询、摆放物体或修改组件时，用临时 C# 调用 Unity API 和 [$xuexue-toolkit](../xuexue-toolkit/SKILL.md) 的工具。
- 新增编辑器场景测试统一使用临时 C#。Edit 模式的一次性检查用下文的官方 C# 命令。Play 模式需要步骤、断言和截图时，用 `run_csharp_test.py` 提交 `.cs.txt` 并读取最终报告。已有 Lua 场景用例通过 `xuexue-toolkit.run` 复跑。[场景测试 Skill](../xuexue-toolkit/tools/SceneTests/SKILL.md)
- 获取 Editor Console 用 `unity --format json command console.get --project-path .`。查询编译状态和错误计数用 `console.status`。
- 批量调整组件属性或层级后，核对目标对象，再按需要保存场景。保留资产 GUID、对象锚点和已有修改。
- Graphon 业务命令和组件 ContextMenu 使用 [$graphon-workflow](../graphon-workflow/SKILL.md)。

## 临时 Editor C#

短语句用官方 `script eval`。需要辅助类型或多个方法时，将普通 C# 源文件写入当前工程的 `Temp/AgentScripts/`，用 `script run` 的默认 `ephemeral` 模式执行命名静态入口。例如，第二条命令调用 `PlaceProps.cs` 中的 `PlaceProps.Run`：

```powershell
unity --format json command script eval --code "return UnityEngine.Application.unityVersion;" --project-path .
unity --format json command script run --file Temp/AgentScripts/PlaceProps.cs --entry PlaceProps.Run --project-path .
```

`--file` 相对目标项目根目录解析。修改临时文件后直接重跑即可；只检查编译时加 `--dry-run true`。实际执行会在当前域中加载程序集，适合在一次调用内完成一组操作。需要随场景保存的组件类型应放在正式项目程序集。

当前项目的 Unity Pipeline 1.0.0 在 `script run` 的编译诊断中用零基 `line` 和 `column`。查看编辑器里的对应位置时各加 1，也可以按 `source` 核对原行。

## 资产文件操作

移动、改名和回收整个文件夹使用 [$xuexue-toolkit-asset-operations](../xuexue-toolkit/tools/AssetOperations/SKILL.md)。

## 场景画面抓取

- Game 视图使用官方 CLI `unity command capture game_view --project-path .`。
- Scene 视图使用官方 CLI `unity command capture scene_view --project-path .`。
- 拍摄指定物体、六视图或指定机位使用 [$xuexue-toolkit-scene-capture](../xuexue-toolkit/tools/SceneCapture/SKILL.md)。
- Windows 上的外部游戏窗口使用 [$windows-game-window-capture](../windows-game-window-capture/SKILL.md)。

## 编译和 Unity Test Runner

项目 C# 脚本编译统一使用 `unity_compile.py`，脚本会等待编译完成并返回 Console 错误信息。

```powershell
python .agents/skills/unity-skills-guidelines/scripts/unity_compile.py --json
```

`unity_test.py` 运行 Unity Test Framework 的 C# 测试（NUnit）。用 `--mode EditMode` 或 `--mode PlayMode` 选择测试平台，配合 `--filter` 指定测试名称；`--discover` 只列出匹配的用例，`--all` 选择该模式的全部用例。

```powershell
python .agents/skills/unity-skills-guidelines/scripts/unity_test.py --mode EditMode --filter Xuexue.Database.Tests
```

测试脚本通过官方 `test.run` 在已打开的编辑器中启动 Unity Test Runner，用 `test.status` 取结果。脚本等待超时后，先用 `unity command test status --project-path .` 查询原任务，再决定是否重新提交。
