# 静态骨架与片段交付：稳定候选使用说明

工具只处理 Java 项目材料。它不调用模型，不修改仓颉工程，不执行 JUnit 或目标测试。两路“Agent”指外部消费者角色，不是工具内置的运行代理。

## 支持矩阵

| 范围 | 当前支持 | 边界 |
|---|---|---|
| JUnit3 | 可信 TestCase 继承链、常规 public test* 声明；setUp/tearDown 声明 | suite、实例化和 fixture 执行不模拟 |
| JUnit4 | 可信直接 org.junit.Test；public 类/方法、非 static、无参 void；Before/After/BeforeClass/AfterClass 声明 | Runner、Rule、Ignore、expected/timeout、参数化、继承注解测试等保留边界与源码回退 |
| JUnit5 | 可信直接 Jupiter Test；允许包可见方法；BeforeEach/AfterEach/BeforeAll/AfterAll 声明 | Nested、参数化、TestFactory、扩展、Disabled、继承注解测试等不承诺完整语义 |
| JUnit 基础断言 | null/non-null、boolean、same/notSame、整数类 primitive equals、Object/String equals及已匹配的 String 消息重载 | Supplier 消息、浮点 delta、数组、Hamcrest、assertThrows 等未实现的签名记录 unsupported；不按同名猜测 |
| Jupiter 消息 | 支持消息为最后一个 String 参数；JUnit3/4 为第一个消息参数 | 只按可信完整签名解释 |
| AssertJ | 3.25.3 直接 assertThat(Integer).isEqualTo(int)、isNull；指定 IllegalArgumentException 工厂与直接 Lambda isThrownBy | comparator/中间链、变量 callable、其他异常工厂不泛化；可在已发现的三种测试框架中使用 |
| 业务摘要 | 同环境原有限规则；可选已独立验证的 R03 proof 跨 main/test 条件关联 | 仅捕获静态关系；不证明运行时等价；复杂正文仍 PARTIAL/源码回退 |

身份登记包含 JUnit3.8.1/4.11/4.13.2、Jupiter API5.10.2 与 AssertJ3.25.3 的固定 JAR SHA；本次三框架端到端代表测试实际使用 JUnit4.11（含 JUnit3 风格）及 Jupiter5.10.2。未登记版本不自动确认，登记也不代表所有高级 API 已支持。fixture 的声明可交付，执行效果仍 UNKNOWN；不会把字段初始化算测试。

## 环境与入口

需要现有 JTCC Python 环境及 requirements 中的官方依赖、固定词表、JDK17；Java项目语言/API级别由 release/build-model 指定。Windows 示例先设置 UTF-8 和 JDK：

```powershell
$env:PYTHONUTF8='1'
$env:PATH='C:/Program Files/Java/jdk-17/bin;'+$env:PATH
python prototypes/jtcc/scripts/jtcc.py delta-preflight
```

从兼容冻结索引发布（输出必须不存在）：

```powershell
python prototypes/jtcc/scripts/publish_agent_context.py --index <索引> --select-test 'src/test/java/*.java' --output <新发布目录>
```

从原项目发布（只提取/归因一次，文件 selector 不会删减工程分析范围）：

```powershell
python prototypes/jtcc/scripts/publish_agent_context.py --project <Java项目> --mode BUILD_MODEL --maven <mvn.cmd> --select-test <项目相对路径> --output <新目录>
```

Maven 默认离线恢复有效模型/依赖，不运行测试或代码生成。无 POM 的小工程可使用 `--mode STATIC_ONLY --release 8 --source-encoding UTF-8`，并逐项传入完整 `--classpath`。即使只交付一个测试，也需要其他分析源文件的真实依赖。

`--select-test` 可重复，按区分大小写的相对路径/glob 匹配。未知 selector 不静默忽略。`--export-evidence` 可额外导出完整冻结证据，体积可能较大。

## 可选 R03 proof

默认继续保守执行原 D5 同环境规则。已有与该冻结索引、D4 完全匹配的 source-links 时可使用：

```powershell
python prototypes/jtcc/scripts/publish_agent_context.py --index <索引> --select-test <单个匹配文件> --source-links <R03交付> --output <新目录>
python prototypes/jtcc/scripts/jtcc.py build-business --index <索引> --contract <D4> --source-links <R03交付> --output <新D5>
```

proof 仅能用于它绑定的 D4，不能给多个不同文件套用第一份 proof。过期、错配或缺失必须拒绝。当前 proof 验证会实际重放冻结 JDK 归因，需匹配版本/ct.sym。D5 v2 将 proof 引用和每次调用条件单独保存；声明摘要仍在 main 环境提取，DEFERRED 调用保留原触发边及 IF_SOURCE_CALL_IS_REACHED_IN_BODY。原 D5/v1 及旧 D7 包保留验证入口。

## 两路消费者协议

先读根目录 START_HERE.md 和 delivery-index.json。每个文件列出真实 fileId、sourcePath、bundlePath、contentId、状态及任务。

- 骨架消费者：依次加载 skeletonTask.required，得到原 Java 源骨架、声明和槽位信息。
- 片段消费者：按 fragmentId 依次加载 fragmentTasks[id].required，包含完整原成员片段、对应 Delta 和所有必要 detail/业务源码回退。

字段初始化、helper、fixture 也保留原槽位，不因为缺少测试契约而丢弃。槽位与完整片段可还原原源文件。目标 API、目标槽位映射和仓颉骨架版本由外部总控提供，本工具不自动对接或翻译。

验证消费协议（不会调用 Agent）：

```powershell
python prototypes/jtcc/scripts/publish_agent_context.py --verify-release <发布目录>
python prototypes/jtcc/scripts/publish_agent_context.py --verify-release <发布目录> --verify-index <原兼容索引>
```

前者只检查任务/路径/哈希/槽位及源文件还原，状态 PASS_CONSUMER_PROTOCOL_ONLY；后者额外逐文件执行独立静态验证。消费者加载清单只含 required；校验器为核验槽位会另读分区和各源码，不应误计为实际模型使用量。

## 状态与错误

READY_SUPPORTED 表示当前声明支持范围内可消费；READY_WITH_GAPS 表示可读且必须处理回退，不代表完整测试语义。无确认测试时 discoveryStatus 明确为 SOURCE_ONLY。BLOCKED/FAILED 禁止整包派发；失败目录保留实际日志和已完成文件，修复后用新输出目录重发。退出0与状态仍须共同核对。

verificationStatus 与预算单列；PASS_STRUCTURAL_ONLY 不等于源语义 oracle 或运行测试通过。软预算超限不会删除必须阅读的内容。旧 ABI、依赖不足、编码/源码身份冲突、错 proof、必读缺失或路径越界会拒绝或明确阻断。日志保留真实 staging 命令路径，复现时使用文档入口和新输出，不直接复用已消失的 staging 路径。

大型 coverage/projection JSON、数据库和可选 evidence 不应默认整读给 Agent。不要将本地文本 Token 当成模型账单；本版模型 usage 和翻译/编译测试均 NOT_RUN。
