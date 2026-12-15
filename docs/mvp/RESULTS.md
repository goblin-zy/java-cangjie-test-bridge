# JTCC MVP 开发评估

结论：**MVP_READY**。只针对固定 DiffTest、Levenshtein 和一个已有 helper/fixture 夹具；不覆盖所有 Java 工程，不代表翻译效果已验证。jmustache 继续 BLOCKED，本轮未重建或全量实验；真实模型翻译 NOT_RUN。

本轮只修改 reading62.lookup_text 和 render61.render_fragment 的显示：公共命令参数设一次，保留原因集中去重。控制链、D0-D7、选择、可信门槛、事实、缺口和查询路由未改，没有添加验证框架。生成/查询/原有 verify/package 接口可继续使用。

验收：DiffTest 5 片段、20 条断言；Levenshtein 10 片段、56 条断言。逐项确认片段集合、items、selection、gaps 及规范 D2-D5 与 R06.2 一致，当前源码仍完整。现有独立验证器在发布前重新构建父事实。fixture 中 calculate、normalize、base、setup、prepare、value、parentSetup、changed、adjust 均在默认源码和完整成员查询中核对，未借此声称初始化/fixture效果已证明。

本轮生产测试 73 项通过，相关原回归 56 项通过。最小源码包解压 smoke 4 项通过。三份实际 Markdown 的 PowerShell 查询块已从独立解压源码执行成功，包含完整源码、契约及小事实。套件有重叠，不相加。

首次源码包 Java 分析失败且 stderr 为空，原因未确认；相同代码/依赖独立重试 4 项通过，原失败日志保留。会话中断发生在 Levenshtein 冗余 package 复核阶段，未虚报该命令通过；其生成已原子发布并通过独立验证，后按标准 ZIP 压缩并检查 CRC 与全部清单哈希。CLI package 未修改，DiffTest 与 fixture 本轮实际调用通过。辅助验收脚本错误假定原生 consumerFragmentId 非空，已改为核对实际符号身份，不涉及生产修补。

| 案例 | R06.1 默认 | R06.2 默认 | MVP 默认 | 必须补查 | 单次代表性小查询 |
|---|---:|---:|---:|---:|---:|
| DiffTest | 4741 | 7528 | 6445 | 0 | 436 |
| Levenshtein | 10399 | 14574 | 13461 | 0 | 453 |

单位为固定 cl100k_base 的本地 Token。默认值是项目全部片段合计，不是单次模型请求；小查询列是单个事实响应成本。未采用每片段读取完整测试文件作为日常唯一场景；未测真实模型账单。相对于 R06.2 的下降仅来自展示去重，MVP 不要求优于 R06.1；必要源码及语义未删。

支持范围以外的超大闭包及 jmustache 排除在本轮推荐派发范围，本轮没有新增 OVERSIZE 算法或截断策略。通用切片、字段传播、完整 fixture 证明及新框架均暂停。停止条件已经满足，不追加研发任务。

生产冻结提交：a21213d817342727963bc7630601d14006d16f7f，分支 codex/jtcc-r06，未 push。运行命令、退出码、查询结果和源码包等价说明位于实际样例/验收记录。源码最终包相对实际 smoke 包仅 Markdown/清单改变，执行文件逐字节一致。
