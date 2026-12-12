# Java 测试上下文模块 0.3.0

输入完整 Java 项目，生成可查询的项目索引、测试类共享上下文和逐条测试上下文。当前 Agent 先读取初始上下文，再通过本地命令补查源码。构建、组装和查询都已实现，不再要求先运行预处理程序或提供 `context_config.json`。

本版作为当前阶段的上下文模块定版，增加成员内部结构及适配特征识别。旧版 `java-test-context` 0.1.1 和既有交付包保留；两版索引协议不同，新程序需要重新构建索引。

```mermaid
flowchart TD
    A[完整 Java 项目：业务、测试、辅助源码、资源、配置] --> B[project_source.scan_project：识别目录并冻结原文]
    B --> C[backend.analyze：编译并运行 SymbolFacts.java]
    C --> D[JavaParser.parse / findAll：提取类型、成员、注解、初始化]
    D --> E[resolve：尝试绑定方法、构造器和字段引用]
    E --> F[facts.normalize_facts + indexer.build：建立位置身份和引用关系]
    F --> G[project_schema.json + source/]
    G --> H[assemble_class：类共享上下文]
    G --> I[assemble_test：逐条测试上下文]
    H --> I
    G --> J[assemble + compact_context：整类初始阅读视图]
    H --> K[shared.json]
    I --> L[tests/*.json + tasks.json]
    J --> M[agent_context.json]
    M --> N[Agent 开始当前翻译任务]
    L --> N
    K --> N
    N --> O[search / read / references / resolve / resources / file]
    G --> O
    O --> N
```

这里的 `resolve` 是第三方 SymbolSolver 支持的方法调用，例如 `MethodCallExpr.resolve()`；不是 Java 编译器自带的独立工具。`SymbolFacts.java` 是组织这些调用的本项目源码。结构提取与绑定共用本轮解析的语法树；类型求解器可能另行解析源文件，不能把它理解为整个进程内每个文件只解析一次。

## 运行与阅读入口

需要 Python 3.12+、完整 JDK 17+。随包提供 11 个离线解析依赖，不需要 Maven 安装、服务器或模型 API。只编译本工具的 `SymbolFacts.java`，不执行输入项目。

在本目录运行，替换输出目录；输出目录必须尚不存在，而且位于输入项目之外：

```powershell
python context_tool.py build --project examples/account --test-scope '**/AccountTest.java' --output 'D:/context-demo/index'
python context_tool.py suite --index 'D:/context-demo/index/project_schema.json' --target 'study.translation.AccountTest' --output 'D:/context-demo/AccountTest'
python context_tool.py read --index 'D:/context-demo/index/project_schema.json' --id 'study.translation.Account#withdraw(int)'
```

如果 Java 不在 PATH，在 build 中增加 `--java 'C:/实际位置/java.exe' --javac 'C:/实际位置/javac.exe'`。Python 同样可以用其完整路径执行。

| 文件 | 负责什么 |
| --- | --- |
| `context_tool.py` | 参数定义、调用分派和 JSON 输出 |
| `project_source.py`、`layout.py` | 接收项目、识别来源、冻结同版源码和资源 |
| `backend.py`、`tools/SymbolFacts.java` | 调用 JavaParser/SymbolSolver，提取结构和静态引用 |
| `facts.py`、`indexer.py` | 身份、归属、位置核对，以及项目级索引 |
| `project.py` | 原文读取、引用查询、测试识别、继承和资源定位 |
| `assemble.py`、`agent_view.py` | 类共享材料、单测材料和整类阅读视图 |
| `internal_analysis.py` | 内部语句、控制区域、断言依据和适配特征；只读分析 |
| `common.py` | JSON、摘要、身份和安全相对路径 |
| `tests/` | 40 项输入边界、绑定、组装和查询回归检查 |
| `examples/` | 原始账户项目和小型边界样例 |
| `vendor/` | 离线 JAR、摘要清单和已有许可材料 |

先读 [核心流程与函数](docs/核心流程与函数.md)，它只围绕六段核心调用解释底层实现，并用存取款账户串联。实际使用和文件格式见 [接口与 Agent 使用](docs/接口与Agent使用.md)；复测及已确认边界见 [测试说明](docs/测试说明.md)。样例出处见 [样例说明](examples/README.md)，复用来源见 [SOURCES.md](SOURCES.md)。

## 输入与输出

整个项目参与分析，`--test-scope` 只限制本轮允许翻译的测试文件，不删掉其他业务或辅助源码。自动识别常规 Maven/Gradle 目录，以及可静态读取的 Maven 根目录声明；非标准布局用 `--business-root`、`--test-root`、`--support-root`、`--resource-root` 指定。

```text
index/
  source/                      按原相对目录保留的字节副本
  source_manifest.json         文件角色、摘要、源码根、任务范围、缺项和来源
  project_schema.json          files / types / members / references 四张表
  context_manifest.json        索引摘要和身份
  backend/                     实际解析任务、原始分析结果、日志和可选 JAR 副本
  artifacts/                   可选规则、公共材料或成员映射的 JSON 副本
  query_log.jsonl              查询记录，首次查询后生成
AccountTest/
  tasks.json                   测试清单、共享入口和文件摘要
  shared.json                  字段、初始化和生命周期等共享证据
  tests/testSequence-*.json     一条测试及其辅助依赖，通过 shared_ref 引用共享文件
  initial_context.json         整类上下文完整证据
  agent_context.json           整类翻译默认阅读入口
  initial_context.md           对应的可读展示
```

`suite` 一次导出上述测试材料；`initial` 可单独导出某个阶段或测试的上下文。`read` 从 `source/` 按位置取原文，不根据摘要重新生成代码。索引及其 `source/` 一起移动后仍可查询，不需要原项目或原预处理包。

## 实际确认的效果

2026-11-23：40 项回归检查全部通过，13 条验收命令全部成功。账户项目有 7 个 Java 文件、24 个识别到的测试方法，本轮选择 `AccountTest` 的 9 个；逐条上下文保留了 `prepareSequence()` 内余额 150、130 的中间断言和测试最终余额 120 的断言。

另外在 40 个 Java 文件、3,251 行（含空行和注释）的既有 Interval 项目源码副本上完成索引构建及 9 条测试上下文导出。这能说明本地链路可处理该规模样例，不能据此推断所有同规模项目都能完整解析。实际输出仍保留未解析引用。

本次验证的是上下文模块；没有用新版重新生成或执行仓颉译文。静态声明绑定不等于运行时派发，缺少外部 JAR、反射、动态资源、JUnit 扩展和数据源仍需 Agent 补查。上下文模块也不自动保证 Java 接口与仓颉业务接口对应，翻译时仍须读取实际仓颉源码或其他部分提供的映射证据。

## 阶段定版：内部分析与职责划分

新增 analyze（成员内部语句/断言/控制包围）与 features（适配特征识别）。suite、initial 和精简视图均携带 test_structure 摘要，辅助方法仍通过真实引用另查，不自动内联成执行轨迹。

取消独立预处理的原因、三个方向的当前能力、未实现项和本轮定版条件见 [阶段定版与预处理取消说明](docs/阶段定版与预处理取消说明.md)。查询格式与识别精度见 [内部分析接口](docs/内部分析接口.md)。

索引协议由 2.0 升至 2.1，增加 internal_analysis，旧索引必须重建；source_manifest 协议保持 context-source-2.0。源代码转换和可执行测试前缀生成均为 UNSUPPORTED，不属于此次定版成果。
