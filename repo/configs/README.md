# 配置

| 文件 | 职责 |
| --- | --- |
| env_profile.json | 共用工具链、SDK、工具入口、JUnit 与 JaCoCo 等依赖的位置 |
| defaults.json | 所有项目共用的默认策略（模型、分批、超时、排除项与默认开关） |
| projects/<项目ID>.json | 仅存放单个项目的差异项（如 Java 8、`exclude_add`、额外依赖），无差异项目无需建文件 |
| task_01 至 task_08 JSON | 保留的旧版单项目任务书（`--config` 仍完全兼容，供 01/03/05 逐步切换） |
| artifact_manifest.json | 核心交付物清单占位文件，待确定内容后接入总控 |

任务书包含 project_id、环境引用、工程和输出路径、Java 与仓颉附加依赖、测试与辅助文件范围、排除规则、Java 版本、分批配置、Codex 运行设置及验证策略。

新项目可从现有任务书复制生成。脚本可从目录结构和 Maven/Gradle 描述提取候选路径、Java 版本、依赖和资源。项目负责人确认测试选择、辅助文件、目标业务实现与必需依赖，然后用 discover 核对选中范围、用 verify 核对运行配置。当前 Java 编译按源码及显式 JAR 配置执行，默认资源路径为 src/main/resources 和 src/test/resources。
