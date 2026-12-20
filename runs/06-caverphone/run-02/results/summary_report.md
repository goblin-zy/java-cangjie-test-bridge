# 迁移与验证汇总报告 (`06-caverphone`)

- 更新时间：`2026-12-11T10:00:57+08:00`
- 最终测试文件（`results/tests/`）：`Caverphone2Test_test.cj`
- 原 Java 基准：`{"passed": 22, "failed": 0, "skipped": 0}`
- 仓颉编译状态：`ok`
- 运行对账 7 档分级：`{"PASS_VERIFIED": 10, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 0, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 0, "BLOCKED_UNSUPPORTED": 12}`
- 跟踪槽位状态分布（共 24 项）：`{"translated": 1, "pass_verified": 10, "blocked": 13}`
- 可迁移测试通过率 10/10（100.00%），明确受阻 12，意外数量差异 0
- Batch 共 11 包，基建 1 包，包体最小 / 中位 / 最大 5383 / 7017 / 9989 字节，每包最多 3 个槽位、148 行 Java 代码
- 编译诊断错误数（初轮及反馈重译后）0
- 运行结果差异中已确认的目标业务行为差异 0 项
- 轻量变异检出：`killed=1/5, score=0.2`
- Codex SubAgent 调用统计：`15 次，累计耗时 2144.6s`

## 交付文件索引（`results/`）
- 最终仓颉测试代码：`results/tests/`
- 结构化验收报告：`results/reports/`（`comparison_report.json` / `compile_report.json` / `cangjie_run.json` / `java_baseline.json` / `slot_status.json` / `mutation_report.json`）

## 各阶段执行记录
- **00_preflight**: `{"status": "done", "updated_at": "2026-12-11T09:34:36+08:00", "artifacts": ["work/00-preflight"], "c03_callables": 2, "selected_tests": 2, "support_files": 1, "skipped_unsupported": 62}`
- **02_java_skeleton**: `{"status": "done", "updated_at": "2026-12-11T09:34:40+08:00", "members": 26, "artifacts": ["work/02-java-skeleton/members.json"]}`
- **03_context**: `{"status": "done", "updated_at": "2026-12-11T09:35:35+08:00", "artifacts": ["work/03-context/index", "work/03-context/suites"], "suites": 2}`
- **01_java_baseline**: `{"status": "done", "updated_at": "2026-12-11T09:35:41+08:00", "baseline_status": "ok", "counts": {"passed": 22, "failed": 0, "skipped": 0}, "artifacts": ["results/reports/java_baseline.json", "logs/java_junit.log"]}`
- **03b_on_demand_coverage**: `{"status": "done", "updated_at": "2026-12-11T09:35:41+08:00", "requested": 0, "collected": 0}`
- **05_cangjie_skeleton**: `{"status": "done", "updated_at": "2026-12-11T09:39:47+08:00", "check_status": "partial", "slots": 11, "blocked": 13, "artifacts": ["work/05-cangjie-skeleton/member_mapping.json", "work/05-cangjie-skeleton/skeleton_check.json"]}`
- **05_batch_packing**: `{"status": "done", "updated_at": "2026-12-11T09:59:06+08:00", "batches": 11, "artifacts": ["work/07-fragment-translation/batch_history.json"]}`
- **06_batch_translation**: `{"status": "done", "updated_at": "2026-12-11T09:59:06+08:00", "artifacts": ["work/07-fragment-translation/results"]}`
- **07_fragment_translation**: `{"status": "done", "updated_at": "2026-12-11T09:59:06+08:00", "artifacts": ["results/tests", "work/07-fragment-translation/slot_lines.json"], "generated_files": ["Caverphone2Test_test.cj"], "results_tests_dir": "D:\\cj-platform-test\\runs\\06-caverphone\\run-02\\results\\tests", "mapped_slot_lines": 11, "isolated_slots": []}`
- **08_runtime_validation**: `{"status": "done", "updated_at": "2026-12-11T09:59:07+08:00", "artifacts": ["results/reports/compile_report.json", "results/reports/comparison_report.json"], "compile_status": "ok", "tiers": {"PASS_VERIFIED": 10, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 0, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 0, "BLOCKED_UNSUPPORTED": 12}}`
- **09_feedback**: `{"status": "done", "updated_at": "2026-12-11T09:59:07+08:00", "rounds": 0, "artifacts": ["work/08-runtime-build/verification_history.json"]}`
- **08b_mutation**: `{"status": "done", "updated_at": "2026-12-11T10:00:57+08:00", "mutation_score": 0.2, "killed": 1, "valid": 5}`
