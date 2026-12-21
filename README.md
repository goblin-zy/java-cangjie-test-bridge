# Java → 仓颉测试迁移 · 新版 SA

将 Java 测试迁移到已有的仓颉业务实现。程序选择测试、收集证据、检查结构、装配和执行。模型负责跨语言约定、骨架、方法体及定点修复。

**只看结果**　打开 [实验索引](experiments/README.md)，无需安装或登录。03 的两次主试跑分别止于编译失败和 97 项通过。后续复用译文定向复验达到 100/126，仍有 26 项未完成。

## Windows x64 快速开始

1. 将本分支放到纯英文短路径（例如 D:\sa）。[配套下载](https://github.com/goblin-zy/java-cangjie-test-bridge/releases/tag/hzy-week15-new_SA-v1)中选择 env-windows-x64.zip，放到根目录，或用初始化脚本自动下载。详见[环境说明](env/README.md)。
2. 双击「初始化环境.bat」，已有工具链可直接双击「检查环境.bat」。检查通过后先在根目录用 PowerShell 做一次免费范围检查。
3. 完整翻译前安装并登录 Codex CLI，确认账号可用模型。模型请求会发送所选代码和材料并消耗额度。完整运行用新配置和空目录，避免占用已有结果。

~~~powershell
$py = ".\env\python\python.exe"
$sa = "repo/orchestrator/orchestrator.py"
$cfg = "repo/configs/task_03_jmustache.json"
& $py -B $sa discover --config $cfg
~~~

**确认要调用模型后**，在同一窗口执行以下命令。每次生成独立配置，保留原来的配置和实验。

~~~powershell
$id = Get-Date -Format yyyyMMdd-HHmmss
$copy = "repo/configs/local-$id.json"
& $py -c "import sys,json,pathlib; p,q,i=sys.argv[1:]; t=json.loads(pathlib.Path(p).read_text(encoding='utf8')); t['paths']['run_dir']='../../runs/03-jmustache/'+i; pathlib.Path(q).write_text(json.dumps(t),encoding='utf8')" $cfg $copy $id
& $py -B $sa run --config $copy
& $py -B $sa status --config $copy
~~~

## 按任务阅读

| 需求 | 首选入口 |
|---|---|
| 理解模块、定位代码 | [架构设计](repo/docs/架构设计.md) |
| 新接或替换工具 | [工具接入说明](repo/docs/工具接入说明.md) |
| 分阶段调试、判断结果 | [运行流程](repo/docs/运行流程.md) |
| 修改路径、模型、开关 | [配置说明](repo/docs/配置说明.md) |
| 已知限制与版本变化 | [已知问题](repo/docs/已知问题.md) · [更新记录](CHANGELOG.md) |
| 测试输入及来源 | [基准项目](benchmarks/README.md) |

优先使用以上 CLI。旧版工作台保留供开发参考，尚未验证对新版流程的完整支持。历史编号文档及旧修改记录中的布局和命令以本页链接的新版说明为准。
