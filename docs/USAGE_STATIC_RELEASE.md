# JTCC R04 V3：总控静态交付使用说明

R05 扩展说明：[可选阅读视图、总控调用与文件用途](R05_工具使用与交付文件说明.md)。未设置新字段时保持本页 R04 格式。

JTCC 提供**骨架翻译辅助上下文和片段翻译上下文**。Java 骨架和源成员目录继续由 `tools/java-skeleton-extractor` 产生；总控负责 C03、规则、目标映射、Batch 和后续执行。JTCC 内部骨架保留供独立使用和源码还原校验，不作为集成模式的第二份 Java 骨架派发。

## 固定环境与依赖

复用现有 `configs/env_profile.json` 和项目 task 配置，不建立另一套全局配置。沿用团队确定的 Python、JDK、AST dumper、SDK、Maven 和离线仓库。JTCC 不自动发现、安装或迁移这些环境。

JTCC 完整源码位于 `tools/jtcc/prototypes/jtcc`，同级 `java-test-context-v2` 后端、schema、vendor 和固定词表必须一起保留。使用团队 Python 安装固定依赖：

```powershell
$PY = '<团队 Python 路径>'
& $PY -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
```

离线环境用团队已准备且核对哈希的 wheel 目录：

```powershell
& $PY -m pip install --no-index --find-links '<wheel 目录>' --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
```

`requirements.txt` 固定 jsonschema 4.25.1、tiktoken 0.12.0。词表由仓库提供并验证 SHA-256；Token 使用官方本地计数器，不调用模型。

env_profile 沿用现有字段，BUILD_MODEL 额外需要 `maven_bin` 和 `maven_repository`，均填写团队实际固定路径。Maven 仓库通过子进程局部 JVM 参数传入；全局终端环境不修改。探针记录实际 java/javac/Maven 版本，同一发布必须使用约定 JDK。外置本机配置可命名 `*.local.json`，不得提交含个人路径或凭据的配置。

JDK 版本与项目 release 是不同概念。示例 `07-levenshtein` 的实际 Commons Text 1.12.0 POM 指定 Java 8、ISO-8859-1；原统一模板中的 release 17 不应直接沿用。BUILD_MODEL 从有效模型获取 release，再与显式 scope 对比，冲突会阻断。无 POM 的 STATIC_ONLY 工程必须显式给出真实 release、编码和完整有序依赖。

## 配置

新增的 `configs/task_07_levenshtein_jtcc.json` 采用团队目录布局；使用前在 env_profile 配好实际固定环境。新配置没有改变旧 provider 的默认值。

关键字段：

```json
{
  "context": {
    "provider": "jtcc",
    "mode": "BUILD_MODEL"
  },
  "scope": {
    "java_release": 8,
    "test_files": ["src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java"],
    "test_support_files": []
  },
  "batching": {
    "max_methods": 12,
    "max_lines": 250,
    "max_packet_bytes": 10000,
    "oversize_policy": "allow_complete"
  }
}
```

其他 `project_id/env_profile/paths` 字段继续遵循总控现有格式。`paths.run_dir` 必须是独立的 ASCII 无空格目录，不能与任何源工程、冻结索引、已有发布或 proof 输入互为祖先目录。

Step 0 输出选定文件及 support，调用 JTCC 前按原源文件哈希形成独立 `expected-scope.json`。JTCC 分析完整工程、只交付该范围。显式选择的 SOURCE_ONLY 文件不能因正则未识别测试而静默消失；SOURCE_ONLY 不表示该文件无用。

## 两个本轮静态入口

从仓库根目录执行：

```powershell
& $PY orchestrator/orchestrator.py prepare-static --config configs/task_07_levenshtein_jtcc.json
```

这条命令实际执行 C03 静态解析、原骨架提取器、JTCC 分析与独立验证、源成员桥接、辅助上下文生成，以及真实骨架 packet 构建。它不运行 Java 基准、覆盖率、模型、仓颉编译或业务测试。

普通 `prepare/run/skeleton/translate/verify` 属于既有执行流程，可能运行基准、模型或业务验证，不能用于本轮无执行验收。JTCC 模式的普通 prepare 保留总控 Java 基准职责；纯静态工作使用 prepare-static。

骨架响应使用原 `orchestrator/schemas/skeleton_response.schema.json`。外部提供真实响应后，可使用下面的静态入口校验并生成 Batch，不派发模型：

```powershell
& $PY orchestrator/orchestrator.py batch-static --config '<任务配置>' --responses '<响应目录>' --response-origin EXTERNAL_RESPONSE
```

响应目录内文件名必须与 `work/03-context/jtcc/skeleton-packet-tasks.json` 的 response 文件名一致。路径、schema、目标声明、全部源成员覆盖和槽位结构都会校验。

工具协议试验必须明确标记：

```powershell
& $PY orchestrator/orchestrator.py batch-static --config '<任务配置>' --responses '<协议 fixture 目录>' --response-origin PROTOCOL_FIXTURE
```

fixture 只验证真实消费和装箱路径，不是仓颉译文。其目标身份保留 PROTOCOL_FIXTURE；即使续跑状态丢失，也不能被当作正常模型翻译缓存。已绑定响应的同一次运行可省略 `--responses` 重建和核对 Batch。

## 输出和身份

```text
RUN_DIR/
  logs/jtcc/                          实际命令、退出码、耗时、stdout/stderr
  results/reports/jtcc-static-*.json   分阶段验收；业务执行指标明确 NOT_RUN
  work/00-preflight/                  C03、选定文件及原字节 AST 运输副本
  work/02-java-skeleton/              原提取器的 original、skeleton、members.json
  work/03-context/jtcc/
    expected-scope.json               总控独立期望范围
    input-lock.json                   源/依赖/环境/工具/规则输入指纹
    provider-state.json               验证过的索引、发布和辅助视图身份
    release-*/                       原 D1—D7 发布，旧协议完整保留
    integration-*/
      member-link-map.json            外部成员 → JTCC 声明/片段
      integration-index.json          skeletonContextTask 必读清单
      files/<fileId>/skeleton-context.{md,json}
    target-slot-map.json              外部成员/fragmentId → 实际目标 slot
  work/05-cangjie-skeleton/
    packets/                         单份外部 Java 骨架 + 辅助上下文 + C03/规则
    target-skeleton-identity.json     目标文件集合、原文哈希和 mapping 哈希
  work/07-fragment-translation/
    batches/jtcc-*/                   完整内联的实际 packet、本地 Token 计量
    batch_manifest.json
    packet-material-map.json          每槽 required 的路径/hash/块引用
    packet-preparation-report.json    超限或阻断原因
```

原发布每个文件的 `bundlePath` 是权威位置，不能用 fileId 猜目录。外部成员 ID 来自提取器；JTCC fragmentId 是源分区身份；slot_id 是目标骨架身份，三者不能互换。

桥接首先核对完整源哈希、解码与 UTF-16 半开区间、owner/kind/声明和原文，再核对方法体或字段初始化片段。字段声明与初始化表达式以原声明包围范围验证，不按方法名或目录顺序猜测。声明无 body 时只关联 declaration；分区冲突、BOM 坐标不兼容、嵌套拆合无法证明等情况会阻断，不能冒充匹配。

辅助上下文提供声明类型绑定、修饰符、泛型/继承等原有事实、可信框架角色与边界，以及必要声明回退。AssertJ 是有限断言库，不参与测试发现。此视图不把初始化、fixture 顺序、null 可能性或动态效果改写成运行结论。

目标映射沿用原 schema，另外保存实际骨架文件集合与哈希。缺成员、未知 ID、重复 slot、跨文件错配、过期或增删目标骨架均阻断。fixture/helper/字段/support 都参与分母。

## 片段必读闭包、装箱和预算

按 `fragmentTasks[fragmentId].required` 顺序读取完整源码、Delta 和所有必要回退；原生 required 文件不删除、不重写。外部源体只有与对应 JTCC 源片段字节等价时才在 packet 中只呈现一次。

JTCC 模式实际调用原 `pack_and_slice_batches` 的 provider 分支，保留方法数/行数限制，区分基建与测试批。基建批按顺序形成依赖，测试批依赖其目标文件的未完成基建批；已有代码没有通用源调用 DAG，本轮使用这一保守角色依赖，不声称完成任意调用图调度。

packet 使用可逆 JSON 材料封套完整内联，源码内 Markdown 围栏不会破坏边界。仅在相同证据身份、材料类型、SHA-256 和实际字节均一致时去重，保留每槽原路径与引用。目标骨架和已定型 helper 不截断。

预算单位是**十进制字节**，默认 10,000 B，计算序列化后包含提示词、共享头、C03、规则、全部槽位和 required 的真实 UTF-8 大小。超限先拆批，单槽仍超限标 OVERSIZE_REQUIRED：allow_complete 完整交付；block 则 BLOCKED_BUDGET、非零退出且无可派发清单。长成员超过行数限制明确阻断，不私自拆成员体。

每批记录原闭包字节、去重后字节、实际 packet 字节、重复块数、cl100k_base 本地 Token 和超限原因。存储去重不等于跨批模型阅读节省；模型 usage 保持 null。

## 状态、失败和缓存

只有独立期望范围、根状态/计数、成员关联、必读哈希和目标映射均通过，才进入本次静态派发准备。READY_WITH_GAPS 仍须阅读所有回退；READY 不等于完整语义或运行正确。无独立期望的旧消费校验继续返回内在一致性，但 `scope.dispatchEligible=false`。

根清单删项、重算可编辑 lock/计数后缺项、重复或额外文件、support 遗漏等会拒绝。请求 evidence 导出时，其非零或超时会回退 FAILED；集成入口默认不启用可选导出。失败的新目录和日志保留，不能派发半包。

重复相同配置会先核对不可变索引、全部发布/辅助材料哈希、源文件、选择、依赖顺序、平台、编码、工具、规则及 proof 状态。已完成的静态语义验证以不可变内容身份复用；续跑的消费协议检查不会冒充重新做了一次语义或模型验证。输入变化、损坏或不兼容时要求新 RUN_DIR，不覆盖旧证据。

原始 refs 中随机 staging 路径仍可能改变重新分析的 evidenceRevision/contentId。本轮没有改写旧证据或删掉 location 摘要列；同源码新分析不能自动当作缓存命中。

可选路径 `paths.jtcc_index` 指定显式冻结索引，使用其冻结的有序环境；改变依赖或构建环境应重新分析。`paths.jtcc_release` 可同时指定已发布材料，必须同时提供对应 index，并重新执行当前独立静态与辅助视图校验，不能只信原 READY。两种复用均检查完整项目/source 镜像和实际依赖。显式导入已有发布时，proof 使用其已捕获父链，不能另塞一份 proof。

从原工程/冻结索引新生成时可给 `paths.jtcc_source_links`，仅接受精确匹配的 proof；错配拒绝，不自动降级。没有 proof 的普通工程沿用保守摘要，不能强求历史 Commons 的 97 个条件应用。本轮未规范化跨环境证据或自动生成 proof。

旧 context-tool 的 legacy provider 保留。JTCC 源补查未实现的查询返回 QUERY_UNSUPPORTED/deferred，不能虚构结果；目标信息继续由总控 C03/既有工具提供。

## 回归与 Git 交付边界

```powershell
& $PY -m unittest discover -s tools/jtcc/prototypes/jtcc/tests -v
& $PY -m unittest discover -s tools/jtcc/prototypes/java-test-context-v2/tests -v
$env:JTCC_TEST_ENV_PROFILE='<外置固定环境 JSON>'
$env:JTCC_TEST_ARTIFACTS='<新的 ASCII 实验目录>'
& $PY -m unittest discover -s orchestrator/tests -v
```

没有显式测试环境时，总控新测试会跳过，不能将跳过写为通过。完整验收还包括团队原 context-tool、fragment-translation、static-validation 套件。

`.gitattributes` 固定源码换行，并将按字节验证的历史材料设为不转换。历史材料的 LF/CRLF 必须来自可核验原件；禁止重算旧 manifest 哈希来掩盖检出损坏。

本轮按用户最新要求，验收通过后推送到 `蒋逸舟week13`。正式远端推送和远端新检出验证必须另外记录实际结果；本地源码、commit 或本地新检出不等于已交付 GitHub。所有静态通过状态均不代表译文正确、Java/仓颉业务测试通过。
