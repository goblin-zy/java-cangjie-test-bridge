# V0.2 落地困难与复现记录

对应设计：桌面 V0.2 文档第 1.1、2.3、3.4、4.3、5.3 节。开始于 2026-12-09，继续验证于 2026-12-10（Asia/Shanghai）。此处记录实际尝试和未完成项，不把设计示例当作已实现功能。

| ID | 现象或困难 | 处理与当前状态 | 影响与复现 |
|---|---|---|---|
| E01 | PATH 中找不到 Python、Maven | 已解决：使用缓存运行时 Python 与工作区 `.tools/apache-maven-3.9.16/bin/mvn.cmd` | README 给出命令；不用修改全机 PATH |
| E02 | 缺少 jsonschema、tiktoken；首次 pip 下载超时 | 已解决：依赖安装至原型 `.deps`，重试后完成 | 安装版本记录在 requirements.txt；首次环境安装仍需联网 |
| E03 | tiktoken 首次读取远程词表发生 SSL UNEXPECTED_EOF，导致第 5 项测试失败 | 已解决：用 PowerShell 下载官方词表并校验官方 SHA-256，改为本地读取 | 原失败在包生成 Token 计数处；当前无远程词表请求 |
| E04 | 测试假设符号显示格式含 `#add()`，实际 SymbolSolver 使用限定签名 | 已解决：修正测试查找条件，生产关联仍使用显式身份表 | 首轮 5 项测试中 4 通过、1 StopIteration；修复后全部通过 |
| D01 | 有效 POM、profiles、生成源码及完整 test Classpath 不能从静态目录可靠恢复 | 未完成：ProjectManifest 标记 STATIC_PARTIAL 并输出诊断；支持显式 JAR | 有 POM 时记录 EFFECTIVE_BUILD_MODEL_NOT_RESOLVED。尚未实现隔离构建解析 |
| D02 | 原后端把多个源码根放入一个 CombinedTypeSolver，不满足按模块/source set 隔离 | 未完成并阻断：发现多 POM 输入时写相邻 blocked.json，不发布索引 | 测试 `test_multi_module_blocked_and_input_unchanged`；避免同名类错误绑定 |
| D03 | Java 语法级别固定 17，ReflectionTypeSolver 使用运行工具的 JDK | 未完成：记录真实 JDK 和解析器摘要；尚不能保证 Java 8 等目标 API 隔离 | 不宣称可精确分析任意 release；需增加工具链选择及 API 可见性约束 |
| D04 | SQLite 新契约与已有 JSON 索引不一致 | 已做适配：发布 symbols/refs/facts/tests 四表并保留 legacy 快照；查询调用既有实现 | 原生 SQL 查询、Ref 目标全量正规化、外部符号统一建表仍待实现 |
| D05 | assigned_by、def-use、Mock 副作用、资源和跨过程因果关系不能由声明绑定直接推出 | 部分实现：复用已有控制包围、断言依据、初始化及依赖闭包；不生成确定的运行轨迹 | 尚无文档中完整局部 def-use 与自动最优粒度选择。复杂辅助方法显式保留缺口 |
| D06 | Fixture 组合注解、外围类、扩展注入及参数化运行实例需要框架级规则 | 部分实现：复用普通 JUnit 继承与生命周期上下文；未知边界由底座输出 | 尚未与真实 JUnit discovery 做全量对照；本次夹具仅验证普通继承 |
| D07 | 无工程规则/目标 SDK 验证时无法将 Agent 提案标成 CONFIRMED | 未完成并阻断自动确认：仅接收 PROPOSED/UNRESOLVED，CONFIRMED 输入拒绝 | 测试 `test_no_automatic_confirmation`；生成 FCF 会保留映射缺口，不能宣称翻译可通过 |
| D08 | 单一 accepted-skeleton.json 无法管理多个文件的目标骨架 | 未完成并阻断：拒绝用另一文件槽位集合覆盖既有目标状态 | 源索引支持多测试文件；目标交接目前限制一个文件，需按 fileId 分区及依赖失效 |
| D09 | 必需上下文可能超过预算，完整类骨架也增加包大小 | 部分实现：cl100k_base 计数，超限返回 BUDGET_OVERFLOW、退出码 2，不截断 | 第 5 项测试 budget=1；尚未实现 L0–L4 成本优化和 Batch 去重装箱 |
| D10 | AST 范围含 Unicode、CRLF、多字段、构造器、内部类时容易重叠或错位 | 已验证：UTF-16 半开区间、外层优先、逆序替换、原字节还原 | 测试包含 emoji、CRLF、Lambda、匿名类、重载、this/super、多初始化块 |
| D11 | 响应 JSON 合法不等于目标语法或行为正确 | 未完成下游验证：本次只做 schema、快照、槽位集合及占位符覆盖检查 | 骨架响应是标注的协议夹具；无真实 Agent、目标 AST 检查、仓颉编译或执行 |
| D12 | 状态发布、依赖失效与并发更新需要总控协议 | 部分实现：索引原子发布，单文件 JSON 原子写入，检查快照/映射版本 | 多文件状态事务、并发锁、映射更新的传递失效、FragmentResult 接收与回填尚未完成 |
| E05 | 真实 Levenshtein 输入实际包含 201 个 Java 文件；第一次分析中 Python 持续运行数分钟、内存增长，Java 阶段已正常结束 | 已定位并修复防挂死：ConditionalExpr 的父子区间相同，原祖先遍历产生自环；自父关系改为 UNKNOWN_SELF_PARENT，记录 SELF_PARENT_RANGE，其余循环报错 | 对应 ExtendedMessageFormatTest.java UTF-16 区间 [3129,3336)。原 46,813,618 字节 semantic.json 与 self-parent-diagnostic.json 保留在 audits/jtcc-v02-20261209/levenshtein；终止的确切进程命令与输入一致，未终止其他任务。补充专门回归用例并重试真实项目 |
| E06 | 枚举 CharacterPredicates 七个常量的匿名实现被 SymbolSolver 统一解析为 CharacterPredicates.test(int)，新身份表发生冲突 | 已解决：匿名实现使用 AST 声明 owner，匿名位置转换为文件内结构顺序编号；不再用被折叠的 resolved_signature 覆盖它 | 第二次失败证据保留在 levenshtein-retry/.jtcc-q4bqnlis/FAILED.json；测试夹具加入两个枚举常量实现。插入匿名声明后的跨快照身份稳定性仍有限 |
| E07 | Java 特殊 Unicode 值在语义 JSON 中包含孤立代理码元，SQLite payload UTF-8 编码抛出 surrogates not allowed | 已解决：SQLite payload 使用 JSON Unicode 转义，文本发布对孤立代理码元保留转义；原始源码另行保存不变 | 第三次失败证据保留在 levenshtein-final/.jtcc-e9d13ynn/FAILED.json；新增 surrogate 序列化回归用例 |
| E08 | 新增防环测试的合成事实缺少 roles、try_with_resources 字段 | 已解决：补齐符合底座数据契约的测试夹具 | 两次失败日志保留在 verified-acceptance、release-acceptance；current-acceptance 的 8 项测试全部通过 |

## 验收证据

持久化样例位于工作区 `audits/jtcc-v02-20261209/` 的各轮验收目录：`acceptance.json`、测试日志、真实 Java 解析输出、SQLite、片段、骨架包、协议响应夹具、正常及溢出 FCF。最终结果以该目录 README 为准。首轮 `account/snapshot` 保留 55 个符号、26 个片段和 43 条诊断，缺少 JUnit JAR 的解析缺口没有隐去。

本次没有修改桌面设计文档，也没有删除或改写输入项目。未对耗时收益、Token 降幅或跨语言等价率做未经实验支持的承诺。

最终 Java 索引重试成功：201 个 Java 文件，3,403 个符号，7,362 条诊断；输出 `levenshtein-verified/snapshot`。诊断数不能解释为通过率，输入没有提供完整 JUnit/业务依赖。旧上下文模块因防环修复发生一处源码变更，其原有 40 项回归检查通过，日志 `legacy-regression.log`。
