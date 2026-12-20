# 迁移与验证汇总报告 (`02-aho-corasick`)

- 更新时间：`2026-12-11T09:13:48+08:00`
- 最终测试文件（`results/tests/`）：`EmitTest_test.cj, IntervalTest_test.cj, IntervalTreeTest_test.cj, PayloadTrieTest_test.cj, StateTest_test.cj, TrieTest_test.cj`
- 原 Java 基准：`{"passed": 94, "failed": 0, "skipped": 0}`
- 仓颉编译状态：`ok`
- 运行对账 7 档分级：`{"PASS_VERIFIED": 74, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 14, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 0, "BLOCKED_UNSUPPORTED": 6}`
- 跟踪槽位状态分布（共 124 项）：`{"pass_verified": 74, "translated": 30, "unsupported": 2, "target_behavior_diff": 14, "blocked": 4}`
- 可迁移测试通过率 74/88（84.09%），明确受阻 6，意外数量差异 0
- Batch 共 14 包，基建 4 包，包体最小 / 中位 / 最大 5088 / 13978 / 25148 字节，每包最多 12 个槽位、184 行 Java 代码
- 编译诊断错误数（初轮及反馈重译后）0
- 运行结果差异中已确认的目标业务行为差异 14 项
- 轻量变异检出：`killed=1/5, score=0.2`
- Codex SubAgent 调用统计：`14 次，累计耗时 1135.5s`

## 交付文件索引（`results/`）
- 最终仓颉测试代码：`results/tests/`
- 结构化验收报告：`results/reports/`（`comparison_report.json` / `compile_report.json` / `cangjie_run.json` / `java_baseline.json` / `slot_status.json` / `mutation_report.json`）

## 各阶段执行记录
- **02_java_skeleton**: `{"status": "done", "updated_at": "2026-12-10T16:44:23+08:00", "members": 127}`
- **03_context**: `{"status": "done", "updated_at": "2026-12-10T16:44:29+08:00"}`
- **03b_on_demand_coverage**: `{"status": "done", "updated_at": "2026-12-10T16:44:31+08:00", "requested": 0, "collected": 0}`
- **00_preflight**: `{"status": "done", "updated_at": "2026-12-10T16:46:53+08:00", "c03_callables": 188, "selected_tests": 8, "support_files": 1, "skipped_unsupported": 0}`
- **01_java_baseline**: `{"status": "done", "updated_at": "2026-12-10T16:46:55+08:00", "baseline_status": "ok", "counts": {"passed": 94, "failed": 0, "skipped": 0}}`
- **05_cangjie_skeleton**: `{"status": "done", "updated_at": "2026-12-10T16:55:26+08:00", "check_status": "partial", "slots": 120, "blocked": 4}`
- **07_fragment_translation**: `{"status": "done", "updated_at": "2026-12-10T17:00:46+08:00", "generated_files": ["EmitTest_test.cj", "IntervalTest_test.cj", "IntervalTreeTest_test.cj", "PayloadTrieTest_test.cj", "StateTest_test.cj", "TrieTest_test.cj"], "results_tests_dir": "D:\\cj-platform-test\\runs\\02-aho-corasick\\run-01\\results\\tests", "mapped_slot_lines": 118, "isolated_slots": [{"slot_id": "C005_T001", "file": "EmitTest_test.cj"}, {"slot_id": "C005_T002", "file": "EmitTest_test.cj"}]}`
- **08_runtime_validation**: `{"status": "done", "updated_at": "2026-12-11T09:13:10+08:00", "compile_status": "ok", "tiers": {"PASS_VERIFIED": 74, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 14, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 0, "BLOCKED_UNSUPPORTED": 6}}`
- **08b_mutation**: `{"status": "done", "updated_at": "2026-12-11T09:13:48+08:00", "mutation_score": 0.2, "killed": 1, "valid": 5}`
