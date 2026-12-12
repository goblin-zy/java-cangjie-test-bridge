# Agent Context：静态事实、Expanded 阅读与 D7 源码优先语义增量

## R03.1 独立声明及环境证明检查点

R03.1 增加独立的 `source_link_pipeline.py` 和 `source_link_verify.py` 入口，不自动切换旧 D5 解析器或改写旧交付。它分别记录精确声明、声明自身环境与静态引用/类型对照证明，尚不生成业务摘要或附加 D5 应用。

```powershell
python prototypes/jtcc/scripts/agent_context/source_link_pipeline.py --index <冻结索引> --contract <D4交付> --comparison <隔离javac对照目录> --output <新目录>
python prototypes/jtcc/scripts/agent_context/source_link_verify.py --index <同一索引> --contract <同一D4> --bundle <新目录>
```

对照目录由 `experiments/d8a/r03_reattribute.py` 在两个真实环境中隔离归因得到；原 main 证据不会改成 test 身份。默认独立验证会重新编译工具后端、重放 javac 任务，核对全部捕获记录，并与原 main 索引对账。需要冻结 JDK、依赖路径及官方 Python 依赖；环境不具备时不能称完整复核。内部 `replay=False` 仅供结构负例，状态明确为 NOT_COMPILER_REPLAYED。

`PROVEN_BOUNDED_COMPATIBILITY` 只确认指定完整声明文件的已捕获引用、类型目标及诊断一致，`permitsConditionalDeclarationReference` 仅允许后续建立受限声明关系。它不证明隐式转换、初始化、类加载、动态分派、全局效果或运行结果等价。当前新交付所有应用均为 `NOT_ATTACHED_R03_1_CHECKPOINT`；R03.2 需继续对摘要所需证据及延迟条件验收。JSON proof 与比较流是审计材料，不是 Agent 默认必读上下文。

## D8-A R02：有限 Jupiter / AssertJ 静态支持

R02 为直接 Jupiter `@Test`（junit-jupiter-api 5.10.2）及 AssertJ 3.25.3 增加经过 JAR SHA、classpath 和 class entry 核验的有限路径。D2 使用 v2 声明/候选台账；JUnit3 旧包继续按 v1 验证。只有直接 `assertThat(Integer).isEqualTo(int)`、`isNull()` 及 `assertThatIllegalArgumentException().isThrownBy(直接 Lambda)` 支持新规则。自定义比较器、中间 fluent 链、变量 callable、未确认框架和其他异常工厂不猜测语义。

角色的 `rule.roleSources` 明确 actual 来自 producer arg0，expected 来自 terminal arg0；D3 分开保存 producer 观察和 terminal 开始前状态。异常的 comparison 保存条件 DeferredInvocationLink，区域保持 DEFERRED，回调保留 may-write，运行状态始终 NOT_EXECUTED。D4 保留角色来源与观察状态，D6/D7 区分 AssertJ 政策与旧 JUnit expected-side equals。

Commons Text 原冻结文件实测为 9 个测试、56 个断言（49 整数、1 空值、6 异常），独立源码对账及结构校验通过。**这不代表业务摘要闭环完成**：main/test classpath 不同被 D5 的严格 source_member 门槛保守拒绝，当前仍无业务摘要，全部任务需要回退；未执行模型、Java 项目或仓颉测试。阶段源码、补丁、回归、真实源码变异和诊断在 `audits/jtcc-d8a-20261211-r02/`。

2026-12-11。已完成 D0–D6 静态材料链，新增 D7 source-first Delta。D6 原接口及 Expanded 文件保留；D7 真实文件整体 Delta 960 Token、含源 1506，达到 1000 Markdown 软目标。该结果是静态联合覆盖及文本计量，不是 Agent/翻译收益。历史阶段口径保留；D7 见文末。

## 处理流程

`原始 Java/POM + 显式依赖和语言级别 → analyze → compiler-evidence → expression_facts.py → 三个 JSON 文件`

JavaParser / SymbolSolver 和 javac 沿用原路径。`SymbolFacts.java` 为 streaming AST 节点增添 `expression`、`evaluation`、`executionRegion`，文件头增加 `expressionFactsVersion`。旧节点、引用和字段保留；SQL 表结构、L0/L1/L2 格式不变。旧数据库需重新分析才能获得新字段，适配器遇到旧版本会拒绝，不通过解析表达式字符串补齐。

Python 适配器以只读连接查询现有 `nodes`、`symbols`、`refs` 和可用的 `merged_bindings`，映射到带快照、环境、文件和源码位置的身份。它不调用 Java、Maven、JUnit、Agent 或翻译状态模块，不执行项目代码。

## 使用

```powershell
$jtccPython = 'C:/Users/jiangyizhou/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'

# index 是新 Java 提取器生成的分析索引或编译证据索引；output 必须是新目录。
& $jtccPython prototypes/jtcc/scripts/agent_context/expression_facts.py --index <索引目录> --file src/test/java/diffutils/DiffTest.java --output <新目录>
```

`--file` 可重复；省略时导出索引全部文件。路径必须匹配索引中的源文件；源文件哈希、位置可信性和 ABI 版本必须符合。输出与输入目录互不包含，且不得覆盖已有目录。

## 文件组织

| 文件 | 内容和用途 |
|---|---|
| `expression-facts.json` | 文件、节点、表达式、区域、事件及缺口；用于下一阶段开发，不是 Agent 默认阅读材料 |
| `report.json` | 实际数量、范围、缺口、父快照及编译证据修订、原数据库未修改检查 |
| `manifest.json` | 内容身份和两个数据文件的 SHA-256 |

JSON Schema 位于 `schemas/expression-evidence.schema.json`。复核绑定仍需原索引，本轮不声明这些 JSON 是独立便携证据包。

## 字段与算法边界

- `links` 中接收者、实参、初始化值、赋值两侧、运算数、数组索引、类型、Lambda 体均关联节点，实参按源码顺序保存。`nodes` 支持位置定位，表达式另有独立 `exprId`。
- 变量引用保留旧 `localDeclarationId`；新 `declarationId` 把 SymbolSolver 返回的声明容器规范到具体 `VariableDeclarator`。该关联是语法声明关联，不是跨过程值求解。
- 字符串、字符、布尔和 null 保存解码值；数值保存 Java token、表示方式和类型提示，不在本轮解释进制、溢出或负号运算。表达式通用类型标为 `NOT_INFERRED`，现有绑定与 javac 类型信息原样保留。
- 调用、构造、赋值、声明和表达式按嵌套关系生成静态事件；每个结果身份对应一个源码出现点。调用和构造的副作用为 `UNKNOWN`，不按方法名推断纯度。
- 直线区域按接收者、实参、外层调用及声明/赋值的正常完成顺序记录。`orderWithinRegion` 是区域内潜在求值顺序，不是运行轨迹，也不证明事件一定执行。
- Java 原始序号保存在 `sourceOrderWithinRegion`。编译证据已信任的 `TYPE_QUALIFIER` 从适配结果的求值事件中排除，再重编号；语法表达式和绑定仍保留。无法区分的名称角色标为 `UNRESOLVED_NAME_ROLE`。
- Lambda 创建与函数体位于不同区域，后者为 `DEFERRED`，无跨区域前驱。方法引用只产生创建事件；绑定接收者的求值保留，不产生目标方法的调用事件。匿名类成员有独立成员区域。
- 分支、循环、短路、条件表达式、try、同步、Java assert、复合赋值和不支持表达式使所在整个区域降为 `PARTIAL`，清空顺序和前驱，保留源码及结构。本轮不建立精细 CFG，也不宣称支持路径选择或循环次数。
- 不建模异常流、堆效果、隐式装箱、类初始化或对象分配失败的完整顺序。对象构造事件代表实参完成后的构造器调用，分配时点为 `NOT_MODELED`。
- 适配器不提升绑定信任。类型缺失、绑定冲突及环境不完整须继续按原证据处理。结构验证 PASS 不等于 Java 语义完备或测试通过。

## 当前实测

真实 diff-utils 在 JDK17 + 显式 release 7 + JUnit4.11/Hamcrest1.3 的兼容配置下完成静态分析及 javac 归因，原源码和 POM 未改写。原声明的 Java1.5 在 JDK17 编译证据阶段受阻。

DiffTest 的最终适配结果为 181 个表达式、152 个潜在求值事件、5 个直线区域；18 个编译确认的类型限定名称保留语法身份但不计入求值事件。20 项 D1 测试包含接收者/参数、重复调用、局部声明、构造、赋值、延迟区域、未知控制流、源码破坏、旧索引和类型限定符等检查。

以上 D0/D1 阶段记录在 `audits/jtcc-agent-context-d01-20261210/`，其 5 个方法区域不代表框架发现结果。D2 的独立实现和验收见下文。

## D2 使用与文件

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py assertion-facts --index <冻结编译证据索引> --file src/test/java/diffutils/DiffTest.java --output <新目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-assertions --index <同一索引> --bundle <新目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-assertions.json
```

| 文件 | 内容 |
|---|---|
| `test-discovery.json` | JUnit3 类型继承与方法签名证据、继承/覆盖后的测试声明、fixture、suite 边界及未确认候选 |
| `assertion-facts.json` | 每次断言的独立身份、参数原表达式与角色、比较方式、事件/区域、可信绑定、库身份和未解释调用 |
| `assertions.preview.md` | 供人工复核的断言清单，不是正式 L3 上下文，不承诺 Token 优化 |
| `report.json` | 计数、输入不变、范围与边界；独立验收需另运行验证器 |
| `manifest.json` | 父快照、编译修订、索引哈希、选取文件及输出哈希；复核仍依赖原索引 |

`--file` 可重复；所有输出使用新目录。`verify-assertions` 未提供独立 golden 时只报告 `PASS_STRUCTURAL_ONLY`，不证明没有遗漏整个测试声明。提供匹配冻结源码的 golden 后，逐项检查测试集合、断言顺序、实际签名、参数角色、比较方式及精确运行时类观测。

## D2 实现及限定范围

- 共享的 `static_test_discovery.py` 同时用于旧 `test_semantics.enrich()` 和新只读交付，没有创建第二套按名称猜测的发现路径。JUnit3 必须有编译确认的 TestCase 继承和已识别的实际库身份，再检查 public、非 static、void、无参方法。支持源码中的继承、覆盖、抽象基类和嵌套类；不会执行构造器、suite、fixture 或测试。
- 旧 `trusted_test_semantics.py` 为 JUnit3 使用继承证据，不再要求 JUnit4/5 注解。旧 JUnit4/5 注解路径保留；新 D2 文件交付当前只覆盖 JUnit3 测试。
- `framework_identity.py` 按冻结 classpath、JAR 内容 SHA-256 和实际 class origin 判断库身份，不按包名或文件名确认。登记原版 JUnit3.8.1、4.11、4.13.2 的内容身份；本轮完整真实样例与新测试使用 4.11，其余版本未做同等全流程验收。其他版本、重打包或 shaded JAR 不自动确认。
- `assertion_registry.py` 匹配可信的 TestCase/Assert/org.junit.Assert owner、参数类型、返回类型、JVM descriptor 和库身份。P0 支持 null/非 null、布尔、same/notSame、整数类 primitive equals、对象/String equals 和消息参数。浮点 delta、assertThrows、AssertJ、Hamcrest 等留作后续扩展。
- 对象 equals 记录 expected 到 actual 的调用方向和 null 规则；不会把对象比较误写成引用同一性。只有实际 `Object.getClass()` 绑定与期望类字面量匹配时才标记 `EXACT_RUNTIME_CLASS`。不分析 Chunk.equals 的业务实现。
- 参数保留原表达式、节点和源锚点，不求值、不展开列表、不追踪 helper 的跨过程断言。延迟区域中的断言保留 DEFERRED，不将其表述为当前已执行。
- 独立验证器不导入测试发现器、规则匹配器或断言解释器，独立核对原引用、参数、事件、规则和覆盖；删除/改写后重算哈希仍不能绕过。人工 golden 只属于测试/审计输入，不进入运行提取规则。
- D1 关系检查补上唯一前驱、成员归属、区域归属与区域循环检查；先验证原始关系，再做类型限定符适配。匿名对象创建归到外层可执行成员，全限定类型名称可按可信编译角色排除求值，实例限定的静态调用仍保留接收者求值。

外部 JAR 中的中间继承层、完整 suite 行为、运行时实例数量、值传播、异常/堆效果及正式测试契约不在当前确认范围。既有两个匿名构造器的随机 UUID 问题仍未修复，不用于跨次稳定缓存键。

## D2 实测及离线测试

新鲜分析的真实 diff-utils：5 个 JUnit3 测试、20 条断言，独立 golden 验证通过；原 tests 表同样为 5，缺少测试注解的错误缺口为 0。断言计数为 5/5/5/2/3；实际签名为 int/int 5、Object/Object 10、notNull 5。

真实源码进行了改值、交换参数、删调用、重复调用、自定义同名方法、缺依赖六组变异；产物另进行了七组重算哈希后的语义破坏检查。完整回归 161 原生 + 40 旧后端 = 201 项通过，其中本轮新增 29 项（D1 修补 5、D2 24）。D1/D2 专项共 49 项通过。

`vendor/test-libs/manifest.json` 提供新增离线测试依赖的来源和哈希；JUnit4.11/Hamcrest1.3 JAR 随源码交付。现有 JavaParser/JDK/tokenizer 环境仍需按 JTCC 原项目准备。详细实际命令、失败记录、golden、mutation-report 与验收在 `audits/jtcc-agent-context-d2-20261210/`。

## D3 使用与产物

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py trace-origins --index <冻结编译索引> --assertions <匹配的D2交付> --output <新D3目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-origins --index <同一索引> --bundle <D3目录> --assertions <原D2交付> --golden prototypes/jtcc/tests/golden/diff-utils/golden-origins.json

# 精简复核证据：保留原 DB 字节、源码、编译覆盖层和按哈希镜像的依赖，移除 JDK/helper classes/原始编译日志。
& $jtccPython prototypes/jtcc/scripts/jtcc.py export-origin-evidence --index <冻结编译索引> --bundle <D3目录> --output <新证据目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-origin-evidence --bundle <证据目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-origins.json
```

| 文件 | 内容 |
|---|---|
| `value-origins.json` | testId/classId/region 上下文、逐事件值节点、声明版本、调用参数/接收者、引用 token、对象状态快照、断言角色来源及缺口 |
| `semantic-slices.json` | 每条断言的值依赖闭包和区域前缀；每个测试保留整个成员及尾部修改事件，未声称最小切片 |
| `origins.preview.md` | 调试来源链，不是最终 L3 默认材料；数值保留 Java token 字符串，真实类型见 JSON |
| `assertions/` | 原 D2 文件字节副本，绑定原 contentId |
| `report.json` / `manifest.json` | 数量、边界、输入不变、父快照和修订、规则版本及材料哈希 |

`verify-origins` 未给 golden 时仅报告 `PASS_STRUCTURAL_ONLY`。正式本样例验收使用手工标注的五组输入、20 条断言链及调用计数。生产追踪不会读取 golden；验证器不调用追踪器、集合规则选择器或切片器。

## D3 算法与支持边界

- `ExpressionQueries` 增量索引原有 expr/node/event/result/decl，不正则解析 Java。类型查询优先已有可信编译类型；缺失为 UNKNOWN。
- 按每个测试上下文、每个受支持 DIRECT 区域独立单次前向扫描。局部定义/赋值形成版本，使用绑定到当时到达定义；早期断言不会被后续赋值改写。继承声明在不同 classId/testId 下不共用状态。
- 值来源、类型和对象身份分开。字面量保存原类型类别/值或 token，调用与构造保留参数和结果出现身份。返回 token 独立不代表实际返回对象必不相同；局部 b=a 可保留相同引用 token。
- 只对可信 JDK 平台绑定的 Arrays.asList 字面量 varargs、Collections.emptyList、无参且无匿名体的 ArrayList 构造记录初始元素。分别标为定长数组视图、不可变空表、可变表。显式数组、单个 null 或未知 varargs 形态保留符号和缺口。不会执行 List.size/get 或 DiffUtils.diff 来算结果。
- 未知调用、未解释构造、堆写入、Object equals 回调等产生 may-write 屏障；保守使当前区域所有已知引用内容失效，引用来源仍保留。这是过近似，不证明发生了写入。getDeltas 的两次调用不会合并或当作纯 getter。
- 输入在子表达式求值时与整个调用/断言开始前分别记录快照。后续实参的未知修改会影响前面实参的引用当前状态，不沿用其早先内容。
- DEFERRED/PARTIAL 区域不跨区域传播外层局部状态；保留未知来源及整个成员。Fixture、helper 体、未知断言规则显式留缺口，不扩展通用跨过程断言分析。前后缀更新无法区分时使版本未知，不沿用旧常量。
- 每条断言保留直线事件前缀；测试级材料保留整个方法、各区域和尾部效果。没有预算裁剪或最小因果图声明。
- 不解释 Chunk 构造器复制/别名或 equals 业务体，不推断 Patch/Delta 结果，不做完整 CFG/SSA/堆/异常/隐式装箱转换证明。D3 验收时 D4–D8 未启动；D4 后续实现见下文。

## D3 复核与重建

`export-origin-evidence` 的精简证据保留完整冻结 semantic.db，未宣称数据库全局最小。源码和依赖按哈希复制；依赖镜像只替代取字节的位置，不改变原 classpath、目标 URI、身份或信任。镜像存在时必须匹配原 SHA-256，不能在损坏时退回原路径绕过检查。

移动后的证据可以用 JTCC Python 校验器及 jsonschema 复核，不需 JDK、JavaParser JAR、Maven 或原绝对依赖路径。它证明产物与冻结证据一致，不等于重新运行 javac 证明索引本身。需要重新生成编译证据时，使用 `audits/jtcc-agent-context-d3-20261211/rebuild_d3.py`，并准备原 JTCC JavaParser/JDK 依赖；新快照身份可能不同，语义按源哈希和独立 golden 对照。

## D4 使用与文件组织

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py build-contract --index <冻结编译索引> --origins <D3目录> --output <新D4目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-contract --index <同一索引> --bundle <D4目录> --origins <原D3目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-contracts.json
& $jtccPython prototypes/jtcc/scripts/jtcc.py export-contract-evidence --index <冻结编译索引> --bundle <D4目录> --output <新证据目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-contract-evidence --bundle <证据目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-contracts.json
```

| 文件 | 内容与功能 |
|---|---|
| `contract.json` | 未压缩契约：tests、symbols、values、events、referenceTokens。逐测试组织输入、调用候选、区域顺序、断言、潜在效果与覆盖缺口 |
| `evidence-map.json` | 值、事件、测试、断言、fixture 到原源码锚点及 D2/D3/DB 证据的映射 |
| `contract.preview.md` | 一次绑定、多处引用的人工调试表；保留全部区域事件，不是 D6 默认 Agent 材料 |
| `origins/` | 原 D3 与内嵌 D2 的完整字节副本，通过 contentId 关联；生成器不改写历史产物 |
| `report.json` / `manifest.json` | 计数、未执行状态、父身份、原 DB 哈希、规则版本及文件哈希；独立验收结果另存审计目录 |
| 证据包 `index-snapshot/` | 完整冻结 DB、编译覆盖层、源码和依赖哈希镜像，支持离线复核 |

## D4 算法与验收边界

- `contract_builder.py` 读取已验证的 D2/D3 和 D1 查询，不重新解析 Java，不调用业务代码。值和调用结果按出现身份绑定一次，断言引用 expected/actual/message 的 valueId。规范十进制 INTEGER token 输出 JSON 数字；其他 Java 数值 token 保留类型及原 token，不做通用常量求值。
- `eventSequence` 只来自 D1 的区域内顺序及前驱。PARTIAL 区域使用无序 eventSet；DEFERRED 保留调用条件。`retainedEventSet` 是覆盖集合，不能当成执行时间线。
- `projectCallCandidates` 保留所有可信项目主源码调用及断言可达角色；`isDataflowRoot` 只表示未依赖其他项目调用，不能证明唯一被测 API。根调用的有序参数作为 setupInputs；全部调用的接收者与参数仍在值表和事件表，不因入口候选筛选丢失。
- 历史集合构造、子表达式求值状态、调用开始前状态分别保存。保留所有 may-write 屏障、尾部事件、fixture/helper 缺口和源锚点，不把未知状态升格为结果事实。
- `contract_verify.py` 独立核对 D1/D2/D3 覆盖、顺序、类型、状态、角色、入口关系与证据，不导入 builder 或入口选择器。校验器与生成器仅共享纯展示 codec；预览一致性检查不构成独立语义证明。人工 golden 仅用于验收，生产不读取。
- 没有 golden 时仅 `PASS_STRUCTURAL_ONLY`。当前完整 golden 针对 diff-utils 的五个直线测试；其入口选择和断言对比口径不能直接推广为任意多区域项目的完整人工验收器。
- D3-01 已正式修复：`artifact_paths.py` 按原路径所属 OS 作词法规范化，分离 origin/classpath 身份和宿主文件访问。支持 Windows drive/UNC、POSIX、URI 转义；歧义/相对路径失败。镜像仍必须满足唯一原路径关联、JUnit 已登记哈希、实际 JAR 哈希和 class entry。实际 Ubuntu/WSL 已验证同一未改写的 Windows 冻结证据，修复前失败、修复后通过。

D4 当前实测：真实 5 测试、20 断言、152 值/事件、45 潜在修改屏障；4 条精确类观测、6 条 Chunk 对象比较、9 次 getDeltas 源码出现均保留。六组真实 D3 源码变异索引用于重新生成 D4 并对照独立变异 golden；本轮另新建 21 测试上下文/29 断言的合成工程。十类真实产物篡改在重算哈希后仍被拒绝。

回归 222 原生 + 40 旧后端 = 262 项通过，新增 31 项（D4 22、跨平台路径 9）。完整记录、从原材料重建脚本、失败日志及诊断位于 `audits/jtcc-agent-context-d4-20261211/`。D4 不声明 Java/仓颉业务测试通过、通用 Java 语义完备、Agent 翻译收益或 Token 节省。D4 验收时 D5–D8 尚未实施；D5 后续实现见下文。

## D5 使用与文件

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py build-business --index <冻结索引> --contract <D4目录> --output <新D5目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-business --index <同一索引> --bundle <D5目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-business.json
& $jtccPython prototypes/jtcc/scripts/jtcc.py export-business-evidence --index <冻结索引> --bundle <D5目录> --output <新证据目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-business-evidence --bundle <证据目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-business.json
```

| 文件 | 内容和作用 |
|---|---|
| `business-semantics.json` | 共享声明摘要、独立调用应用、有条件依赖和缺口。包含方法体结构化守卫/返回、可信字段身份、读路径、潜在写路径、参数别名和外部效果边界 |
| `business-evidence-map.json` | 所有摘要中的节点到冻结源码位置、环境和源哈希；声明 fingerprint 另含方法体哈希与编译修订 |
| `business.preview.md` | 面向人工复核的业务表及守卫路径；不是 D6 正式骨架/片段材料 |
| `contract/` | 原 D4 及其父 D3/D2 完整字节副本，继续保持 5/20/152/152/45 的原事实 |
| `manifest.json` / `report.json` | 父身份、原 DB 哈希、规则版本、文件哈希及生成计数；独立 PASS 另存审计材料 |
| 便携包 `index-snapshot/` + `business/` | 原冻结证据及 D5 交付，可在 Windows/Linux 离线复核 |

`BusinessQueries` 按文件身份映射原节点 ID，读取 BlockStmt.statements、IfStmt.conditionId/thenId/elseId 和 ReturnStmt.children；不从源行/字符串/UUID 推测控制流。表达式、字段、参数、调用使用原 D1 与编译绑定。测试与主源码环境通过原编译器声明位置、源哈希、模块/release/platform/classpath 兼容及源根可见性关联，不能仅按名称或参数个数匹配。

摘要只描述声明实现的条件关系。RETURN_FIELD 只确认本对象非静态字段；构造器规则只接受完整方法体中直接字段=参数的赋值。其余受支持守卫、返回、调用、局部定义组织成符号体；不支持的循环、instanceof、匿名体等保留 UNKNOWN/PARTIAL。不会用 PARTIAL 的求值事件拼出全局顺序。每个方法最多 400 个节点，依赖展开深度 5、摘要 64；停止原因显式。查询阶段仍加载当前 `src/main/` 业务事实，尚未优化为任意布局或大型工程的按需数据库遍历。

完整方法摘要按环境、声明、体哈希、源锚点、编译修订与规则版本绑定身份；调用应用仍保留原 D4 eventRef、接收者/参数/断言引用及分派条件。当前没有独立持久化缓存。六次对象比较可指向一个 Chunk.equals 声明，九次 getDeltas 各保留独立应用；隐式 equals 不创建 Java 执行事件。

潜在写路径指已识别的字段赋值或该字段引用对象的排序修改，不证明发生写入或重排。列表 equals、sort、构造器、动态方法及隐式异常的全局效果仍未闭合。所有 D3 UNKNOWN、45 条屏障和 D4 断言保持不变。Comparator 的条件返回路径和相关 getter 摘要通过依赖关联；不自动新增排序断言，也不在 returnRelation 中无条件宣称排序方向。

D5 独立 verifier 不导入 assemble 或 summarize；重新检查语句角色、完整正文、绑定、效果、来源、应用、依赖和缺口。共享只读查询及纯预览 codec，不构成第二套编译器或独立展示实现。完整 B01–B06 golden 为手工源读的守卫树、字段路径及应用数量，生产不读取。没有 golden 时仍为 `PASS_STRUCTURAL_ONLY`。

实际 D5：10 份摘要、32 个应用（26 显式、6 隐式 equals）、8 条依赖、1 条抽象方法无体缺口；9 次 getDeltas、6 次 Chunk 对象比较、4 条类观测均保持。十组真实业务源码变异在本轮新建 Java/编译索引后验证，另有 13 类重算哈希的产物篡改被拒绝。245 原生 + 40 旧后端 = 285 回归通过，新增 23 项。阶段报告、失败记录、重建脚本和验收材料在 `audits/jtcc-agent-context-d5-20261211/`。B07 Myers 局部分类摘要未实施；D5 验收时 D6–D8 尚未启动。

## D6 正式静态阅读材料

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py build-reading --index <冻结索引> --business <D5目录> --file src/test/java/diffutils/DiffTest.java --output <新阅读目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-reading --index <同一索引> --bundle <阅读目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-reading.json
& $jtccPython prototypes/jtcc/scripts/jtcc.py export-reading-evidence --index <冻结索引> --bundle <阅读目录> --output <新证据目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-reading-evidence --bundle <证据目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-reading.json
```

一次发布一个源文件；D4 输入含多个源文件时必须显式 `--file`。`--soft-budget` 默认 1000，超出保留必要语义并报告，不裁剪或触发 Agent。读取顺序和必读合集在 `read-plan.json`，它是总控可读协议，不要求 Agent 默认读取 JSON。

| 模式 | 默认必读文件 |
|---|---|
| 骨架 | `skeleton.read.md` + `source.skeleton.java` |
| 单片段 | `agent-context.md` + `fragments/<fragment-id>/fragment.read.md` + 同目录 `source.java` |
| 文件整体 | `agent-context.md` + `file.read.md` + 根目录 `source.java`；无需再读全部片段 |

沿用现有 member-body partition 和 fragmentId；Lambda/嵌套结构随外层完整体保留。未拆分的声明保留在源骨架。骨架由原符号/声明及原文构建，含包、导入、类/泛型/继承、字段、签名、注解及 fixture/helper 声明，不从测试契约猜结构。

`compact_model.py` 只做安全展示归并：类型字面量内联，已确认局部 READ/DEFINE 折叠到该版本的定义；调用、构造、断言、未知操作和 ASSIGN 局部版本仍单独绑定。75 个真实非简单操作覆盖原 152 个事件；没有按签名合并 getDeltas。PARTIAL 只列集合，DEFERRED 保留条件。每个可能效果在对应行标记，并按原因/策略归并影响出现点；原 45 屏障不变。K/U/- 分别为调用开始前已知初始内容、未知、不适用，不把历史构造替代当前状态。

共享业务正文使用 D5 已证实角色生成简短条件代码；S 编号连接每个显式/隐式应用。所有显式应用仍是声明目标条件，equals 应用不创建执行事件。D5 的 Comparator/equals 泛化风险继续披露，未增加新分派规则。`projection-map.json` 为每项事件/值/断言/区域/效果/缺口/成员/业务应用登记显示、内联、归并或引用位置及原因；完整 D5/D4 在 `parents/business/` 按需回查，不是默认必读。

`compact_verify.py` 不调用 project/selector/planner；独立核对父事实、正文关系、角色、类型、时点、顺序、完整覆盖、结构、必读闭包和 Token。共享渲染 codec 仅检查显示一致性；另以人工关系 oracle、人工 Markdown 预期和单次绑定行检查核验。没有 golden 时为 `PASS_STRUCTURAL_ONLY`。保留原 CRLF 和 UTF-16 源区间，预算按实际 UTF-8 文件文本统计。

D6 实测 5 测试/20 断言、75 非简单操作、45 屏障、32 应用；271 原生 + 40 旧后端 = 311 回归通过，新增 26 项。十组 D5 源码变异复用冻结索引重新投影，不是重新 Java 提取；18 类重算哈希篡改拒绝；Windows/Linux 移动复核一致。合成 7 测试/9 断言覆盖多入口、alias、尾部调用/局部赋值、未知控制流、DEFERRED、fixture/helper。

真实唯一必读文本：骨架 560 Token；文件整体 Markdown 4884、源码 546，合计 5430；Insert 单片段首次 2979，已读取共享文件后的新增 818。全部片段共享只读一次为 5524；每次重复读共享则为 14168。均为本地 cl100k_base 计数，不是 API 用量或压缩收益。1000 软目标未达，D7 再优化；D8 Agent 实验未运行。

D6 离线复核额外需要 tiktoken 0.12.0 及原固定 cl100k_base 词表，词表纳入本轮源码快照；不用 JDK。完整开发、失败记录、read-plan、材料及诊断在 `audits/jtcc-agent-context-d6-20261211/`。B07、通用 CFG/堆/跨过程求值和翻译调度仍未扩大。

## D7 Source-first Delta

```powershell
& $jtccPython prototypes/jtcc/scripts/jtcc.py delta-preflight
& $jtccPython prototypes/jtcc/scripts/jtcc.py build-delta --index <冻结索引> --reading <D6目录> --output <新D7目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-delta --index <同一索引> --bundle <D7目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-delta.json
& $jtccPython prototypes/jtcc/scripts/jtcc.py export-delta-evidence --index <冻结索引> --bundle <D7目录> --output <新证据目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py verify-delta-evidence --bundle <证据目录> --golden prototypes/jtcc/tests/golden/diff-utils/golden-delta.json
```

D7 是新增入口：`expanded/` 原样保留已验证 D6，原 build-reading/verify-reading 等命令不变。`read-plan-v2.json` 中 Delta 是新包的默认翻译模式；骨架继续使用 D6 声明与源骨架。默认必读是当前完整原源体 + 当前自包含增量；不要求读所有共享业务或其他片段。文件模式为 `expanded/source.java` + `delta/file.delta.md`，片段模式为原 `expanded/fragments/<id>/source.java` + `delta/fragments/<id>.delta.md`，必要 detail/业务原文另列且计量。

| 产物 | 作用 |
|---|---|
| `delta/*.delta.md` | 按任务输出绑定及调用点结果类型、JUnit 比较方向、相关声明条件短规则、别名/排序、未知边界；不复述原测试操作程序 |
| `delta/details/` | 复杂控制流、重赋值、fixture/helper、不能编码业务正文的任务专属必读 detail/原文；按需生成 |
| `coverage-map.json` | 原152事件/值、75操作、20断言、45屏障、32应用、10摘要及 gap 的源码/增量/政策/回退联合覆盖；只按需查询 |
| `read-plan-v2.json` | 骨架、Delta、Expanded 的显式必读闭包、顺序和必读回退 |
| `budget-report.json` | 所有实际必读文本、冷读/唯一文件合集/重复读取、可选查阅体积及软目标状态 |
| `expanded/` | 完整原 D6 字节副本；按需阅读/校验，非 Delta 默认必读 |

`delta_model.py` 从当前任务的调用和断言选择 D5 应用，并在现有有界证据图内求完整可达闭包，不按方法名选取。EmptyList 只需要7份摘要，排除 Chunk 构造/equals/getRevised。集合说明只由已验证的 D3 JDK 构造事实触发；项目同名 asList 不触发标准库图例。

SOURCE_VISIBLE 只证明直接语法出现，必须落在实际必读源码的原 UTF-16/字节区间并匹配源哈希。比较方向/绑定/别名/排序/声明应用另为 EXPLICIT_DELTA；屏障、状态和缺口按原身份 GROUPED_POLICY，不消除 UNKNOWN。不能安全编码或存在 PARTIAL/DEFERRED、重赋值/fixture/helper 时生成 FALLBACK_REQUIRED。局部/调用身份和完整父事实继续回查，不能把源码可见性当成 Agent 理解保证。

`delta_summary.py` 按 D5 已验证 IR 确定性缩写正文，保留守卫、操作符、参数/字段方向、返回和异常；未知结构不猜，用原文回退。`delta_verify.py` 不调用生产 make_tasks/encode/planner，独立核对任务闭包、分类、源码范围、条件正文、回退和实际成本；共享 renderer 仅作显示一致性检查。另有人工方法体/任务 oracle。预检记录 jsonschema/tiktoken 版本与固定词表哈希；缺 tokenizer 明确 FULL_VALIDATION_NOT_PERFORMED，不用非官方计数器冒充通过。

D7 实测：文件 Delta 960 Markdown +546 源码=1506 Token；Insert 冷读1102，EmptyList冷读742；D6对照分别为5430/2979/2508。五片段各自自包含、唯一文本合计4847，重复读取口径同为4847；D6共享一次5524、重复共享14168。覆盖映射整体本身较大（347909 Token），不是默认必读，按需整读成本另列；尚无 Delta 专属查询服务。差异含呈现语言和表达方式变化，不宣称 API/翻译准确率收益。

298 原生 +40 旧后端=338 回归通过，新增27项。十组冻结 D5/D6 变异重新生成 D7；17类真实产物篡改和2类合成回退篡改均重算哈希后拒绝。新鲜合成9测试/8断言验证重赋值、尾部未知、同名工厂、未知业务/控制流等，7任务必需回退，文件 Markdown2461，明确未达软预算。equals-instanceof 变异正确触发回退，4228 Token；不将其隐藏为压缩成功。

详细口径、实际文件及困难见 `audits/jtcc-agent-context-d7-20261211/`。D7 不改 Java 前端或扩大 D2–D5 覆盖，不减少原 UNKNOWN，不执行业务项目/Agent；D8 正式实验未运行。
