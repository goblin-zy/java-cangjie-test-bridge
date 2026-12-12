# R04 V3 真实接口审计

基线：`origin/week13-unified`，`376c7ae242dfea588d266d44bfbc649f8139f7da`。原本机工作树 main 干净，未切换或覆盖。先在独立分支开发，用户最后指定验收通过后推送至 `蒋逸舟week13`。

下表的 IMPLEMENTED 表示存在可定位实现；运行是否通过以阶段证据和验收报告为准，不能以此表代替实测。

| 接口 | 基线事实 | R04 V3 处理 |
|---|---|---|
| Step 0 | IMPLEMENTED：preflight_c03.py 解析 C03 并输出 selected_tests/support；完整 FQN 注解候选原来有遗漏 | 增补候选；显式 SOURCE_ONLY 不静默删除；原字节副本解决固定 AST 工具的非 ASCII argv 限制 |
| Step 1 | IMPLEMENTED：JavaTestSkeletonExtractor.java，parse-only javac Tree API | 原源码不替换、不改提取算法；继续运行真实入口 |
| 外部成员 | IMPLEMENTED：members.json 的 files/members/classes/test_invocations；UTF-16 半开区间；field 为完整声明 | 严格源身份/原文/区间对齐 JTCC；字段的声明范围与初始化片段分别核对 |
| 原骨架 Agent 输入 | IMPLEMENTED：skeleton_prompt.md + 单份外部 Java 骨架 + source_member_id 清单 + C03 | 追加独立 skeletonContextTask、规则；不派发 JTCC 内部骨架 |
| JTCC D1—D7 | 基线统一仓库 MISSING，原研究工作区已有生产实现 | 完整纳入 tools/jtcc/prototypes，保持相邻后端布局和旧协议 |
| 发布范围 | 原 verify_release 只检查现有项，已复现删除漏检 | scope-lock、独立 expected scope、计数/唯一性/来源与路径校验 |
| 失败状态 | READY 之后可选导出失败可能不撤销 READY | 用非零/超时测试替身复现，失败统一回退 FAILED；不是虚构真实磁盘故障 |
| 目标 mapping | IMPLEMENTED：原 skeleton_response.schema.json 数组；check_skeleton.py 的 TargetSource 和 slot 校验 | 沿用 schema/真实校验器，补齐外部成员/fragment/slot、完整目标文件集和骨架哈希 |
| Batch | IMPLEMENTED：batch_slicer.py，角色分组和方法/行数；原代码有目标骨架/helper 文本截取 | provider 分支完整内联 required，精确去重、序列化字节预算、拆批/单槽超限/硬阻断 |
| 依赖 DAG | DOCUMENTED_ONLY：基线没有通用源调用 DAG 调度实现 | 使用保守基建前置依赖并记录 depends_on；不宣称实现任意源调用图 |
| 缓存 | IMPLEMENTED：StateStore 原来主要依赖 stage_done 布尔值 | 输入、不可变索引/产物和目标/packet 身份校验；不把新分析直接当同 contentId |
| 源侧补查 | IMPLEMENTED：旧 query_untouched_context_symbols + context-tool | 保留 legacy；JTCC 不支持的查询明确 deferred/QUERY_UNSUPPORTED |
| 安全静态入口 | 基线 MISSING：prepare 会运行 Java 基准与覆盖流程 | 新增 prepare-static、batch-static；不调用模型/基准/覆盖/仓颉执行 |
| JDK/Maven 配置 | IMPLEMENTED：env_profile、java_home、现有 task scope.java_release；模板不等于项目模型 | 固定子进程环境与探针、显式 Maven/仓库，release 按真实有效模型核对 |
| GitHub | 远端与实际 week13-unified 已读取 | 按用户最终指定的 `蒋逸舟week13` 交付；实际推送和远端新检出结果单独记录 |

当前旧提取器在 BOM 与部分编码/分区情形下不能直接与 JTCC 的 BOM-less 区间协议等同；这些情形明确阻断。没有增加新 Java 解析器、通用 JDK 发现或跨平台移植层。

真实 07 评测源中 POM 的 Java 8/ISO-8859-1 与原模板 release 17 不一致，本轮本机配置按实际 POM 运行并保留原模板，不假称原模板已经适合所有项目。
