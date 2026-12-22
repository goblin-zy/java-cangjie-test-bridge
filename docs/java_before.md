# Java 单端首次翻译

显式请求 `mode: java_before`。必填 `java`（r06 静态材料根）、`task`（本快照 fragmentId）、`extraction`（外部骨架提取目录）。路径相对请求文件解析。最小请求只产生骨架 Agent 输入；`slotMap` 与 `skeleton` 成对提供且验证成功后产生片段 Agent 输入。目标骨架是上游提供的目标测试声明，不要求目标业务工程。

```powershell
python -m orchestrator.review_task --request request.json --output NEW_DIRECTORY
```

可选 `dynamicJava` 指向现有覆盖率适配器导出的完整证据包，`project` 指向完整 Java 业务工程。只有片段任务消费动态证据。`analysis` 可含 `release`、`encoding`、`classpath`（本机可用 JAR 绝对路径列表）、`javaHome`。索引器使用标准 javac API，只分析显式声明，不编译业务字节码，不执行测试。多模块须提供可独立归属的编译源清单；无法归属或编译失败时回退静态材料。当前不缓存，避免跨运行/工程污染。

关闭状态为 `DISABLED`。证据不能确认属于本任务单测、摘要不一致、源文件变化或编译环境缺失时为 `UNAVAILABLE`，理由只进入机器结果；两份 Agent 文件与关闭状态保持一致（同相对布局）。可信证据为 `AVAILABLE`，包含实际命中/定位/未定位数和新增提升理由。

选择保留完整 Java primary，再按明确运行类型断言补充唯一观察到的构造器，按对象相等断言补充真正重写 Object.equals 的具体实现。只同名重载不适用，多个构造器不猜测。无静态联系的方法保留查询。大于 12000 UTF-8 字节的新增声明延后查询，不截断静态必要内容。

```powershell
python -m orchestrator.java_member --run RUN_DIRECTORY --project JAVA_PROJECT --member 'fully.qualified.Type#equals(Ljava/lang/Object;)Z'
python -m r06 query --output JAVA_MATERIALS --resource 'contract:FRAGMENT_ID'
```

前者核对 selection 与装配清单摘要、任务、快照及当前业务源码摘要，返回一个显式声明及选择理由；后者沿用静态查询。输出目录必须全新，发布原子化。成功 stdout 与 result.json 相同；主输入错误退出 2，不发布半成品。

运行证据是未签名的上游采集链。可检测组件之间不一致和单独重封篡改，不能认证协调替换整个采集链。冻结重放不等于现场新采集。命中不是断言归因、执行次数或翻译质量证明。当前不支持无法唯一识别的参数化/并发/混合执行。翻译模型实验未运行。
