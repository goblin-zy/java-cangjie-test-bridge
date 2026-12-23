# 外部总控迁移与兼容

本轮以d2c441c为基线，保留独立静态材料工具。完整基线已经在仓库外归档；本次移出的每个模块均可由该Git提交恢复。未改写原件，不调用归档中的模型或运行流程。

外部归档：`JTCC_外部总控历史归档_d2c441c.zip`。
SHA256：`1223deb50ba0b7cba99e48e532a192e666b9e7bdff9e6ea720f4c1136f81ac1d`。

| 处理 | 内容 |
|---|---|
| 保留 | Java SOURCE/LIGHT/FULL、D0至D7、仓颉独立提取、两层材料、角色装配、槽位校验、共同详细协议、有限静态比较 |
| 外移 | master orchestrator、codex_runner、runtime_verifier、feedback_retranslator、Batch/译文回填流程、C03总控预处理及执行采集 |
| 外移 | 旧总控配置/提示词/响应schema、旧工具副本、历史运行记录、大批旧样例和阶段实验文档 |
| 保留依赖 | tools/jtcc、Java声明提取器、槽位检查器、离线证据报告消费 |

`orchestrator`名称保留为兼容包，其剩余入口只做静态准备、材料装配和静态核查。模块原路径继续保留，既有静态接口和D0至D7实现保持兼容。

继续兼容：prepare_java/review_task/lookup/query_run、r06、source_context、cj_context、cj_native、jtcc_detail及既有静态请求/输出。新增publicPythonArgv为可选字段，原pythonArgv仍在，历史目录无需重生成。

运行/模型流程的兼容方式是外部基线包或Git基线，静态工具不会重定向到历史运行流程。需要旧总控时将历史ZIP解压到另一个目录，按其中配置使用；不要覆盖当前静态工具。归档包含完整基线及原相对依赖。

唯一运行采集兼容壳`orchestrator.coverage_evidence`在关闭状态仍返回DISABLED且不读配置；显式enabled返回迁移错误和退出码2。实际采集代码只在外部归档。coverage_adapter的报告导入、校验、查询和可选消费仍保留。

Git交付仅含当前README、生产源码、必要依赖、测试夹具和现行文档。外部历史ZIP、实际运行样例、验收日志和最终交付ZIP位于仓库外，不加入Git，也不增加Agent材料层。当前静态版本按用户指定的Git分支发布；历史基线只供独立恢复。
