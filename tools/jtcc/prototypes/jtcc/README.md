# JTCC V0.3 实现与 V0.2 兼容入口

2026-12-11 Agent Context D7：新增 source-first Delta，按任务提供源码之外的绑定/隐式语义/条件业务/未知边界，保留 D6 Expanded 与旧入口。真实文件 Markdown960、含源1506 Token，达到1000软目标；338回归通过。复杂/未知任务保留必读回退并计量，不宣称所有项目达标或 Agent 收益。见 [Agent Context](AGENT_CONTEXT.md) 及 [D7 阶段报告](../../audits/jtcc-agent-context-d7-20261211/D7_阶段成果与诊断报告.md)。

2026-12-11 Agent Context D6：已交付正式骨架/片段 Markdown 双入口和文件整体模式，包含明确 read-plan、投影追溯、源码及真实必读预算。5 测试/20 断言保持，311 项回归通过；文件整体 Markdown 4884 Token，含源码 5430，超过 1000 软目标，未声称预算优化完成。用法见 [Agent Context](AGENT_CONTEXT.md)，范围与失败记录见 [D6 阶段报告](../../audits/jtcc-agent-context-d6-20261211/D6_阶段成果与诊断报告.md)。静态交付仍不调用 Agent 或执行业务测试。

2026-12-11 Agent Context D5：新增独立业务与副作用附加层，在 D4 之外保存字段返回、构造参数别名、受限守卫/比较器/委托、隐式 equals 及潜在排序写效果，不改写原契约的 UNKNOWN 或屏障。真实 B01–B06 oracle、十组新鲜源码变异、13 类产物负例和 285 项回归通过。用法见 [Agent Context](AGENT_CONTEXT.md)，边界与失败记录见 [D5 阶段报告](../../audits/jtcc-agent-context-d5-20261211/D5_阶段成果与诊断报告.md)。

2026-12-11 Agent Context D4：在 D1/D2/D3 事实之上新增未压缩测试契约、独立校验及冻结证据导出/复核四个 CLI；修复 Windows 证据在 Linux 上的库路径身份匹配。真实 diff-utils 的 5 测试/20 断言通过独立 golden，262 项回归通过。用法见 [Agent Context](AGENT_CONTEXT.md)，实际数据和未解决边界见 [D4 阶段成果与诊断报告](../../audits/jtcc-agent-context-d4-20261211/D4_阶段成果与诊断报告.md)。当前仍是静态处理工具，不执行业务测试或 Agent 翻译。

2026-12-10 PR-04 开发首版 R2：新增 `project-context` 和 `verify-projection`，实现 L0 归档、L1 事实规范化、L2 阅读投影、类型化依赖及独立覆盖校验。94 个测试文件、1,460 个片段已完成首版工程检查；152 项检查通过。预算目标尚未达成，不将此结果表述为 PR-04 优化验收完成。实施路线、命令和限制见 [PR04.md](PR04.md)。

2026-12-10 PR-03：按最新边界增加纯静态交付入口 `export-context` 与脱离索引的 `verify-context`。骨架阶段读取文件级上下文；片段阶段根据成员/整文件策略读取文件级及片段级上下文。新路径不需要目标骨架、翻译状态或 Agent 调用。当前用法与文件组织以 [PR-03 实施说明](PR03.md) 为准，以下旧交接/目标操作仅保留历史兼容说明。

2026-12-10 PR-02：已增加独立 JavacTask 证据、双后端目标比较、类型角色/隐式成员、类型边及测试契约。用法见 [PR-02 实施说明](PR02.md)，真实数据及保留缺口见 [PR-02 验收报告](../../audits/jtcc-pr02-20261210/PR02_验收与困难记录.md)。原求解器观察和范围锁保留，新证据写入派生快照。

2026-12-10 PR-01：已接入严格编码、原始字节映射、有效 Maven 模型与有序依赖校验、固定实验范围及稳定引用配对。开发说明与复现命令见 [PR-01 实施说明](PR01.md)，量化结果见 [PR-01 验收与困难记录](../../audits/jtcc-pr01-20261210/PR01_验收与困难记录.md)。V0.3 数据库契约保留，新增能力通过清单版本字段和文件元数据扩展。

2026-12-10：已按桌面《JTCC V0.2 落地问题分析与 V0.3 改进方案》继续实现。当前使用说明见 [V0.3 运行说明](V03.md)，逐项范围和困难见 [V0.3 落地记录](V03_DIFFICULTIES.md)。V0.3 CLI 默认进入新的环境隔离、JSONL 和原生 SQL 链路；下文保留 V0.2 沿革，旧 CLI 可显式加 `--legacy`。旧验收目录保持原样。

## V0.2 实现沿革

以桌面 `JTCC_上下文获取与Agent交接设计_V0.2.docx` 为设计依据。此目录是首次实现尝试，不代表文档能力全部完成。

已实现只读项目扫描、冻结源码、JavaParser/SymbolSolver 分析、SQLite 索引、AST 区间片段提取、四层上下文文件、骨架输入包、骨架响应结构验收、版本化映射提案、FCF 输入包、真实 tokenizer 预算检查和符号查询。已有后端保留在相邻 `java-test-context-v2`，通过其真实 Java CLI 运行，不维护第二份 AST 实现。

真实项目暴露了既有内部分析的 AST 父节点自环；本次对 `java-test-context-v2/internal_analysis.py` 增加防环与 UNKNOWN 诊断，原有 40 项回归检查通过。新原型的 8 项检查通过。最新小样例证据为 `audits/jtcc-v02-20261209/current-acceptance/acceptance.json`；真实项目索引为同目录下 `levenshtein-verified/snapshot`。

Java 模块 `analyzer-java/pom.xml` 复用同一 `SymbolFacts.java`；已经使用工作区 Maven 离线编译成功。Python 分析入口当前调用既有后端的 javac/java 路径，不依赖 Maven 启动。

## 运行

需要 JDK 17+ 和 Python 3.12+。本机 Python 不在 PATH，本次使用：

```powershell
$jtccPython = 'C:/Users/jiangyizhou/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
& $jtccPython -m pip install --target prototypes/jtcc/.deps -r prototypes/jtcc/requirements.txt
& $jtccPython prototypes/jtcc/scripts/run_acceptance.py --output audits/jtcc-v02-new-run
```

输出目录必须不存在，且与输入项目目录互不包含。验收程序会运行真实 Java 分析，但骨架响应使用明确标注的协议夹具，不把它当作实际仓颉译文。

```powershell
& $jtccPython prototypes/jtcc/scripts/run_analysis.py --project <Java项目> --output <新快照目录>
& $jtccPython prototypes/jtcc/scripts/build_contexts.py --index <快照目录>
& $jtccPython prototypes/jtcc/scripts/build_skeleton_context.py --index <快照目录> --file-id <fileId> --output <新骨架交接目录>
& $jtccPython prototypes/jtcc/scripts/accept_skeleton.py --index <快照目录> --task <骨架task.json> --result <响应JSON>
& $jtccPython prototypes/jtcc/scripts/prepare_handoff.py --index <快照目录> --fragment <fid> --mapping-version <版本> --budget 8000 --output <新片段交接目录>
& $jtccPython prototypes/jtcc/scripts/jtcc.py query --index <快照目录> --symbol <symbolId> --level signature
```

`load_project.py` 输出静态 ProjectManifest；`extract_skeleton.py` 与 `build_contexts.py` 共用同一提取入口。`--classpath` 可重复传入真实依赖 JAR。`fileId`、`fid`、符号身份从 `index/fragments.json` 与 `index/identities.json` 读取。

## 数据与状态

输出遵循 `project.json`、`index/semantic.db`、`diagnostics.jsonl`、`modules/<module>/tests/<fileId>`、`translation-state` 的组织。`index/legacy` 保留可查询的冻结源码及现有索引。SQLite 是结构化发布层，现有查询仍通过 legacy 适配器实现，不宣称已完成原生 SQLite 查询引擎。

字段初始化以完整表达式划分；Lambda、匿名类和内部方法随外层片段保留。UTF-16 半开区间通过原始字节解码切片；每个文件执行还原字节一致性验证。占位符源骨架不要求可以编译。

FCF 包含原始片段、目标骨架、共享状态、依赖事实、相关映射与缺口。Token 使用本地 `cl100k_base` 词表计数，非所有模型的通用精确计数。词表 SHA-256 为 `223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7`，来源 `https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken`，运行时不下载词表。

CLI 退出码：0 为命令完成（可能带诊断或映射缺口），1 为失败，2 为预算溢出。消费者必须检查 `status`，不能把退出码 0 直接计为翻译通过。预算溢出保留完整包和诊断，不自动派发。

## 本次边界

详见 [困难记录](DIFFICULTIES.md)。项目有效构建模型、模块隔离、完整局部 def-use、目标 SDK 确认映射和跨文件目标骨架状态均未完成。所有映射只允许提案；缺口显式传递。尚未接入真实 Agent、Batch 总控或仓颉编译运行。

JSON Schema 校验和占位符检查只能证明响应形状及槽位覆盖，不能证明目标仓颉语法、接口或行为正确。
