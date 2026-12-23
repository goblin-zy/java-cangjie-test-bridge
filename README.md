# JTCC 双端静态上下文工具

输入Java或仓颉工程源码，生成两层材料：默认阅读的当前源码、必要支撑、额外语义和重要未知；按需查询的完整源码、静态事实及证据。工具交付材料后结束，模型调用、译文回填、编译测试和覆盖率采集由外部总控负责。

## 按需要选择指南

| 你的任务 | 从这里开始 | 所需环境 |
|---|---|---|
| 提取Java源码、准备骨架与片段材料 | [Java使用指南](docs/java_usage.md) | Python3.11+、完整JDK17；无需仓颉SDK |
| 提取仓颉业务或测试上下文 | [仓颉使用指南](docs/cangjie_usage.md) | Python3.11+、仓颉SDK1.2.0；无需JDK或Java材料 |
| 查询已经生成的材料 | [统一查询说明](docs/unified_query.md) | Python；读取共同详细包时还需jsonschema |

两种语言可独立使用。首次使用只需阅读对应指南，按其中的完整示例准备输入；跨语言映射和共同详细协议按需再看。完整Java依赖见 `tools/jtcc/prototypes/jtcc/requirements.txt`。

## Java命令概览

```powershell
python -m orchestrator.prepare_java --request prepare.json --output run/java
python -m jtcc query --root run/java
python -m jtcc query --root run/java --task TASK_ID --member MEMBER_ID
python -m orchestrator.review_task --request run/java/requests/TASK_ID.json --output run/skeleton
```

所有输出目录须新建。骨架Agent读取 `inputs/skeleton-agent-input.md`；外部返回目标骨架与slotMap后，第二次装配产生片段Agent读取的 `inputs/fragment-agent-input.md`。总控读取 `preparation.json`、`result.json` 和 `materials.lookup.publicPythonArgv` 导航，Agent不默认读取完整索引。

## 仓库结构

```text
jtcc/               公共查询与路由测试
source_context/     Java源码目录、轻量上下文、可靠增强
r06/                原Java完整分析
cj_context/         仓颉业务上下文及既有审核映射接口
cj_native/          仓颉测试独立静态分析
jtcc_detail/        双端共同第二层协议
orchestrator/       静态准备、角色装配与兼容接口
coverage_adapter/   可选报告消费，不采集覆盖率
tools/              静态后端、Java提取器、槽位检查器
docs/               控制、算法、配置、查询与迁移说明
R06_DEVELOPMENT_STATE.md  开发检查点
```

## 进一步阅读

- [统一查询](docs/unified_query.md)：格式、选择器、范围及错误。
- [Java输入与两次交接](docs/general_java.md)：配置、策略、输出文件。
- [控制流程](docs/r06/01_控制流程与命令行.md)、[完整算法](docs/r06/02_算法与材料结构.md)、[配置与片段接口](docs/r06/03_配置与片段接口.md)。
- [仓颉业务](cj_context/README.md)、[仓颉测试](cj_native/README.md)、[共同详细协议](docs/reliability_detail.md)。
- [迁移与兼容边界](docs/legacy_migration.md)、[本轮验收](docs/convergence_assessment.md)。

SOURCE/LIGHT提供源码与候选，不声称可信断言方向或完整值来源。FULL保留既有静态能力及局部缺口。不支持的查询明确报错。静态结构、测试通过和覆盖率一致均不证明翻译等价。旧静态CLI继续兼容；Git交付不含历史总控、模型调用、运行器和大批实验产物。
