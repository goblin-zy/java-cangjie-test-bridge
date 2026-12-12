# R05 接口与历史问题复验

基线为远端 `蒋逸舟week13` 的 b132b3e530a6f6529162bf47ebaeafdc9470ef14，工作树从该提交隔离创建。源码、提交、实际日志与 frozen archive 哈希见 release-baseline.json。R04 的 459 是六套用例总和；远端 26 是其中接线套件的重复验证，不另加。

| 项目 | 当前状态 | 实际证据与处理 |
|---|---|---|
| 历史范围缺失 | IMPLEMENTED_VERIFIED | 原生 test_r04_release 的删除根项、重算 scope-lock/计数/selector 删除、额外范围、角色与 snapshot 负例通过；未重写 |
| 发布失败状态 | IMPLEMENTED_VERIFIED | 非零导出和超时撤销 READY 的原用例通过；使用受控测试替身，没有宣称复现真实磁盘故障 |
| 外部成员映射 | IMPLEMENTED_VERIFIED | 真实提取器、字段/初始化、重载、support、非 BMP 正例；未知 ID、声明体区间、目标签名、重复/缺失槽位、目标文件集变动均拒绝 |
| 缓存及证据 | IMPLEMENTED_VERIFIED | 源码、规则、工具、依赖、目标、核心数据库和 required 变更测试通过；没有缩减既有指纹或 proof 重放 |
| 骨架辅助上下文 | IMPLEMENTED_VERIFIED | 原骨架提取器保持原样；实际 skeletonContextTask 只做无损重复事实共享，独立逐字节还原 |
| Batch 接线 | IMPLEMENTED_VERIFIED | prepare-static → 真实外部成员 → 明确 PROTOCOL_FIXTURE 响应 → batch-static，两个真实冻结工程闭包及三种格式通过 |
| 无损阅读视图 | IMPLEMENTED_VERIFIED | 共享受 nativeContentId/type 约束；每成员/路径/角色/顺序仍保留；逐 required 与原生字节核对；围栏/CRLF/Unicode 负例覆盖 |
| 任务策略投影 | IMPLEMENTED_VERIFIED | 独立校验器从 D4 和原覆盖的 testIds 重建权限；只允许纯 AssertJ 异常任务的固定 Integer/isNull 说明省略，其余逐字节保留 |
| 原生用例误选构造器 | FIXED_VERIFIED | 首轮 330 有 1 失败；用例从同名构造器误选 Derived，改为精确 Model 身份；生产算法未改，复跑 330 通过 |
| 跨 staging contentId 稳定性 | OPEN_DOCUMENTED | 本轮不归一化来源路径；冻结索引安全复用或显式重建，不能宣称跨次 ID 一致 |
| BOM/不可信区间分区 | NOT_APPLICABLE_TO_ACCEPTED_SAMPLE; BLOCKED_BY_DESIGN | 保留原有明确阻断，没有扩展提取器或绕过来源校验 |
| 运行性能改造 | DEFERRED | 新 cProfile 指向完整性哈希和文件 I/O；保留所有证据检查，未按历史热点重构算法 |

独立验证不调用新阅读生产器。删除 actual/expected、异常子类匹配、DEFERRED 触发、未知/may-write、必读正文或目标签名，即使重算传输哈希仍拒绝。原生 D1—D7 发布与独立使用格式不修改。
