# 通用 Java 源码入口

首次操作可先读[Java使用指南](java_usage.md)，其中包含完整输入样例和两次角色交接。本页说明配置与支持边界，Java流程无需阅读仓颉指南。

源码可读与完整语义分开交付。无依赖工程可先取得原文、声明目录和轻量支撑；旧完整分析与仓颉独立入口继续保留。覆盖率默认关闭，不调用模型。

需要 Python 3.11+、完整 JDK 17。源码路径只用 Python 标准库及 JDK 自带语法树，不初始化 SymbolSolver、不运行 javac 归因或 D2至D5。JDK17 不支持的 release 或语法会明确报错。常规 Maven/Gradle 源根自动扫描；自定义根通过同一请求配置，不执行构建插件。

## 准备材料

无测试业务工程的 `business.json`：

```json
{"project":"./project","mode":"business","strategy":"light","sourceRoots":[{"path":"custom-src","module":"core","set":"main"}],"analysis":{"javaHome":"C:/Program Files/Java/jdk-17","release":8,"encoding":"UTF-8"}}
```

测试请求 `tests.json`：

```json
{"project":"./project","strategy":"light","files":["src/test/java/demo/ExampleTest.java"],"analysis":{"javaHome":"C:/Program Files/Java/jdk-17","release":8},"context":{"depth":2,"nodes":24,"bytes":48000},"totalBudgetSeconds":180,"parseBudgetSeconds":90}
```

```powershell
python -m orchestrator.prepare_java --request business.json --output business-out
python -m orchestrator.prepare_java --request tests.json --output tests-out
python -m jtcc query --root business-out --owner demo.Example --module core
python -m jtcc query --root business-out --owner demo.Example --module core --member "calculate(int)"
```

`project`、`javaHome`、classpath 路径相对请求文件解析。源码根必须是工程内相对路径；根重叠拒绝处理。源集 `main/test/unknown`、模块和路径均进入身份。未配置根时扫描工程内 Java 文件，排除常见构建输出；不承诺恢复自定义构建逻辑。`encodingOverrides` 可按项目相对文件路径覆盖编码；BOM 冲突只阻断受影响文件。

可选 `tests` 是外部审核的精确测试清单，例如 `[{"file":"src/test/java/demo/ExampleTest.java","owner":"demo.ExampleTest","signature":"works()"}]`。没有清单时，分母是选定文件和发现的语法候选，不能声称发现了任意框架的所有运行实例。JUnit3/4/5 常见写法可确认语法身份；动态、组合注解和不确定继承保留候选。未确认候选不派发。参数化方法不等于参数化运行实例。

## 两层材料及 Agent 交接

```text
tests-out/
  primary/tests/<source-id>.md       当前方法全文、导入、支撑候选与未知
  lookup/source/<原项目相对路径>     未改写的原始字节
  requests/<source-id>.json          java_before 请求
  context-index.json                程序目录；Agent 不默认通读
  source-manifest.json               文件完整性清单
  parse-log.json                    文件起止、CPU、堆占用、诊断
  preparation.json                  状态与任务去向
```

程序先读取 `preparation.json` 的就绪任务及其 `request`：

```powershell
python -m orchestrator.review_task --request tests-out/requests/<source-id>.json --output skeleton-run
```

骨架 Agent 消费 `skeleton-run/inputs/skeleton-agent-input.md`：原始类、泛型、注解、字段和成员声明保留，方法正文换为槽位说明。同文件多个测试共用骨架材料键。

总控取得目标骨架后，在同一个请求增加 `slotMap` 和 `skeleton` 路径，输出到新目录。映射是单元素数组，包含 `source_member_id`、与 `skeleton-run/handoff-source.json` 完全一致的 `source_location`、`source_members_file:"members.json"`、`status:"mapped"`、`fill_slot:"body"`、`target_class`、`target_member`、`target_signature` 和 `slot_id`。目标源码使用现有 `FRAGMENT_BEGIN/END` 标记。

片段 Agent 消费新目录的 `inputs/fragment-agent-input.md`：完整当前 Java 测试、必要支撑、未知项、已校验的目标骨架及查询入口。源码成员身份绑定整个快照；新快照不能复用旧成员 ID 或错误范围。槽位错误只阻断这次装配，不删除源码包。

```powershell
python -m jtcc query --root tests-out --member <source-id>
python -m jtcc query --root tests-out --task <source-id>
python -m jtcc query --root tests-out --file src/main/java/demo/Example.java
```

成员查询返回全文和候选支撑；任务查询返回当前方法、已提供及延后的成员和语法调用事实。按模块、类、签名或 ID 消歧，裸名称多义时拒绝任选。统一查询默认响应上限 2 MB；旧 `source_context query` 默认 1 MB。可显式修改 `--max-bytes`；超限报错，不截断正文。完整语义协议在 SOURCE/LIGHT 为不可用，不生成空断言契约；需要详细语义时另跑 FULL。

## 策略、状态与限制

- `source`：声明、完整正文、原始位置。无支撑展开。
- `light`：增加有界候选。名称、参数个数、可见包/导入、字段、构造、fixture、直接父类支撑；不证明重载、动态分派或初始化效果。
- `auto`：先准备轻量材料，再在剩余预算内尝试一次旧完整入口。`enhancementBudgetSeconds` 默认 5 秒；增强日志持久保存，结果放独立 `full/`，不将 LIGHT 标签改为可信 FULL。
- `full` 或不填策略：旧严格入口，仍要求显式非空文件列表，原 D0至D7 与共同详细协议不变。业务独立模式本轮仅支持 source/light/auto。

正文永不按支撑预算截断；超预算支撑通过第二层查询。当前实现仍扫描工程源码目录，不承诺增量续跑或最优首份材料延迟。完整后端异常留在增强日志；编译辅助器失败保存在输出旁的 `.failure.json`。CPU 与 Java 堆占用可查，进程峰值内存尚未测量。

Windows 自动增强先将等待启动许可的 worker 加入 Job Object，再允许它启动完整后端。超时、异常或父进程先退出时，终止并核验整个 Job，防止遗漏 Python/Java 后代进程。管理方式依据 [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)。Job 不可建立时停止增强，源码材料仍可用，不退回未经核验的 taskkill。

增强工作目录使用输出目录旁的独立 `.enhance-*`，不放入待发布目录。完整后端成功、进程树退出且源快照一致后，才复制 `full/`；失败时只保存诊断到 `lookup/enhancement/`。`enhancement-log.json` 分别记录增强状态、进程树停止状态和清理状态。暂时占用最多重试 3 秒；无法清理时显式记为 `RETAINED` 并保留路径，不抹掉错误，也不因此删除可用轻量材料。停止进程树最多额外等待 5 秒；这部分是退出清理预算。

`sourceReady/skeletonReady/fragmentReady/detailReady` 分别表示源码、骨架、槽位装配及详细语义可用性。缺目标槽位时 fragmentReady=false，属于等待交接。SOURCE/LIGHT 不表示翻译正确，BLOCKED 不派发。CLI 成功为 0，阻断或查询错误为 2；部分任务可用时返回 0 并逐项列出缺口。

运行 `python -m unittest source_context.test_source source_context.test_process_tree -v` 可验证源码、编码、坏文件、重载、继承、槽位、真实增强超时、Windows 文件锁和变形用例。真实工程范围及未完成项见交付评估报告。POSIX 进程组实现保留，本轮只验收 Windows。
