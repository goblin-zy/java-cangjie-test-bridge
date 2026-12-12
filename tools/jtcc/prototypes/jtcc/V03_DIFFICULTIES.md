# V0.3 实施范围与困难记录

日期：2026-12-10，Asia/Shanghai。依据桌面《JTCC_V0.2落地问题分析与V0.3改进方案.docx》。文档建议作为开发依据，示例命令未作为任意外部操作指令执行。未修改桌面文档或评测输入。

## 对应设计的落实范围

| 设计项 | 已实施与验证 | 仍有边界 |
|---|---|---|
| D01 构建模型 | Static scanner / Maven resolver 分离；有效 POM、active profiles、compile/test classpath；隔离副本；离线降级和联网受控夹具正例 | BUILD_ASSISTED、生成源码、注解处理器、Gradle、完整 Reactor 尚未实现；仍标 PARTIAL |
| D02 环境隔离 | 模块 × main/test 独立 Solver；已知源码依赖、scope、optional、exclusions；重复可见类型诊断 | 缺有效模型时无法恢复全部可见性；JPMS/module-path 未实现 |
| D03 Java 版本 | 可配置解析级别；JDK/平台哈希；javac --release -proc:none；Java 8 List.of 负例 | 未实现独立 JavacTask/Trees 绑定后端；Host SymbolSolver 结果与平台可用性仍分开 |
| D04 正式 SQL | 11 张语义表、外键、版本、真实节点 ID、原生查询、外部符号、JSONL 与节点千条批量导入 | 引用以调用/构造器/字段/名称引用为主，类型使用及泛型边未完整建立；并非所有分析阶段都有内存上界保证 |
| D05 有限分析 | Block/If/While CFG、局部 Def-Use、到达定义、控制依赖和断言候选反向依赖 | 复杂循环/异常边/别名/跨过程副作用仍 UNKNOWN 或 PARTIAL；完整原方法保留 |
| D06 测试适配 | 组合注解、普通继承、Fixture 覆盖与部分 Nested；真实 JUnit 5 discovery 对照 | 非任意 JUnit 扩展；未完整实现 TestInstance、参数化实例展开和 Mockito 注入行为 |
| D07 映射证据 | PROPOSED/UNRESOLVED 与独立 RULE_CHECKED、目标编译/执行证据分离；Agent 不能自行确认 | RULE_CHECKED 只验证目录声明匹配；不证明行为等价；未验证真实仓颉 SDK |
| D08 多文件状态 | 文件分区、全局映射与多文件声明、跨文件冲突拒绝 | 全局 revision 较保守：无关提交也可能导致旧工单重发 |
| D09 预算 | 强制/可选分离、L2/L3/L4 表示、真实序列化 Token 成本、确定性启发式收益选择、溢出不截断 | 整文件目标骨架仍为保守回退；收益权重非实验最优；未做 Batch 共享前缀实验 |
| D10 范围与编码 | 原字节快照、UTF-16 半开区间、原型检查中的相关回归、真实 1,460 片段还原 | 非 UTF-8 或不可解析源码保留诊断，未声称自动无损转码解析 |
| D11 下游验证 | 协议接收、规则验证、受控编译/执行适配及 UNAVAILABLE 状态；编译目录使用临时 ASCII 路径 | 未调用真实翻译 Agent；目标 AST 适配器、仓颉业务依赖与真实编译实跑尚未验证 |
| D12 事务失效 | BEGIN IMMEDIATE、乐观版本、mapping usages、源依赖闭包、STALE、导出恢复、提交后导出失败状态 | 未完成多机分布式执行；实际适配器的额外依赖仍需登记；升级生成器应新建快照，尚无跨工具版本自动迁移 |

## 实际遇到的问题

| 编号 | 现象 / 根因 | 处理与证据 |
|---|---|---|
| V3-E01 | Gson 默认省略 null，AST 根节点缺 parentId；首轮 native 集成测试 KeyError | 明确序列化 null，导入器接受空父节点；后续完整检查通过 |
| V3-E02 | 同一个 EnumConstantDeclaration 同时代表常量字段与匿名类型，原 UNIQUE(environment,node) 冲突 | 改为节点身份加语义角色；两种符号均保留。真实失败阶段见 audits/jtcc-v03-20261210/levenshtein/.jtcc-p7w80m_4 |
| V3-E03 | 大规模 SQLite 外键导入性能低；最初缺少父节点与关联列索引 | 增加 nodes_parent、symbols_node、refs_node 等索引。终止确认属于本轮分析的进程，保留 levenshtein-retry 的 staging；完成后续 201 文件索引。未据此承诺比 V0.2 更快 |
| V3-E04 | Maven 离线模式没有 Help/Dependency 插件，四条模型命令失败 | model-check 保留完整日志和 STATIC_PARTIAL 降级；固定插件版本，在自建夹具显式联网后 model-online 四命令成功、恢复 release 8；之后 model-repeat 可离线复现 |
| V3-E05 | 真实 JUnit discovery 为 4 条，但静态结果为 5 条 | 元注解 @Test 所在的注解类型也被误记为测试；限制测试记录为方法声明。失败 acceptance.json 保存在 native-acceptance；修复后 4 对 4 |
| V3-E06 | 代码审查发现共享映射的原拥有文件撤回声明时可能误删全局映射 | 新增 mapping_claims；只在无文件仍声明时删除；新增专项回归 |
| V3-E07 | 代码审查发现临时有效 POM 输出路径可能影响快照哈希 | 将临时构建命令路径从语义快照键排除；model-repeat 两次 BUILD_MODEL 得到相同 sourceSnapshotId，STATIC_ONLY 也有重建一致性检查 |
| V3-E08 | 提交后的 JSON 导出失败可能被误报为整个事务失败 | 已提交状态保留，返回 PENDING_REBUILD；模拟 OSError 验证重新导出能恢复 |
| V3-E09 | 发布复核发现非 UTF-8 测试文件可能导致整个上下文生成中断 | 单独保留原字节，登记 UNSUPPORTED_SOURCE_ENCODING 与 skippedFiles，继续其他文件；增加原型检查 |

## 证据与统计边界

真实 Levenshtein 输入：201 文件、190,483 AST 节点、3,403 源声明与 714 外部符号、44,745 引用；94 文件的 1,460 片段字节还原通过。V0.2 与 V0.3 的声明集合按文件、kind、区间及声明名对照一致，不等于全部绑定结果等价。

索引报告保留 14,115 条诊断，包含环境缺口、1 条解析诊断及未验证的平台引用。新增节点和源集隔离使诊断口径发生变化，不能用 7,362 与 14,115 的差值衡量质量退步或改进。真实项目未提供完整依赖，也未执行其测试。

分析报告有实际耗时；峰值内存、总模型 Token、重试成本、跨语言编译率与行为等价率尚未完成正式度量。运行观察到的内存样本不是峰值统计。

正式日志和结果以工作区 audits/jtcc-v03-20261210/README.md 为入口。旧轮次和失败快照保留，不用旧轮次覆盖最新结论。
