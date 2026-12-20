# 迁移与验证汇总报告 (`03-jmustache`)

- 更新时间：`2026-12-12T12:53:24+08:00`
- 最终测试文件（`results/tests/`）：`MustacheTest_test.cj, ThreadSafetyTest_test.cj`
- 原 Java 基准：`{"passed": 126, "failed": 0, "skipped": 0}`
- 仓颉编译状态：`ok`
- 运行对账 7 档分级：`{"PASS_VERIFIED": 82, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 0, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 30, "BLOCKED_UNSUPPORTED": 14}`
- 跟踪槽位状态分布（共 134 项）：`{"translated": 7, "unsupported": 12, "deferred": 30, "pass_verified": 82, "blocked": 3}`
- 可迁移测试通过率 82/112（73.21%），明确受阻 14，意外数量差异 30
- Batch 共 23 包，基建 3 包，包体最小 / 中位 / 最大 7843 / 22675 / 25942 字节，每包最多 12 个槽位、149 行 Java 代码
- 编译诊断错误数（初轮及反馈重译后）2 → 0
- 运行结果差异中已确认的目标业务行为差异 0 项
- Codex SubAgent 调用统计：`31 次，累计耗时 2077.7s`

## 交付文件索引（`results/`）
- 最终仓颉测试代码：`results/tests/`
- 结构化验收报告：`results/reports/`（`comparison_report.json` / `compile_report.json` / `cangjie_run.json` / `java_baseline.json` / `slot_status.json` / `mutation_report.json`）

## 各阶段执行记录
- **00_preflight**: `{"status": "done", "updated_at": "2026-12-12T12:33:56+08:00", "artifacts": ["work/00-preflight"], "c03_callables": 278, "selected_tests": 2, "support_files": 4, "skipped_unsupported": 0}`
- **02_java_skeleton**: `{"status": "done", "updated_at": "2026-12-12T12:33:58+08:00", "members": 175, "artifacts": ["work/02-java-skeleton/members.json"]}`
- **03_context**: `{"status": "done", "updated_at": "2026-12-12T12:34:13+08:00", "artifacts": ["work/03-context/index", "work/03-context/suites"], "suites": 2}`
- **01_java_baseline**: `{"status": "done", "updated_at": "2026-12-12T12:34:16+08:00", "baseline_status": "ok", "counts": {"passed": 126, "failed": 0, "skipped": 0}, "artifacts": ["results/reports/java_baseline.json", "logs/java_junit.log"]}`
- **03b_on_demand_coverage**: `{"status": "done", "updated_at": "2026-12-12T12:34:16+08:00", "requested": 0, "collected": 0}`
- **05_cangjie_skeleton**: `{"status": "done", "updated_at": "2026-12-12T12:40:53+08:00", "check_status": "partial", "slots": 131, "blocked": 3, "packets": 7, "sharded_classes": 1, "artifacts": ["work/05-cangjie-skeleton/member_mapping.json", "work/05-cangjie-skeleton/skeleton_check.json", "work/05-cangjie-skeleton/skeleton_manifest.json"]}`
- **05_batch_packing**: `{"status": "done", "updated_at": "2026-12-12T12:52:27+08:00", "batches": 23, "artifacts": ["work/07-fragment-translation/batch_history.json"]}`
- **06_batch_translation**: `{"status": "done", "updated_at": "2026-12-12T12:52:27+08:00", "artifacts": ["work/07-fragment-translation/results"]}`
- **07_fragment_translation**: `{"status": "done", "updated_at": "2026-12-12T12:52:27+08:00", "artifacts": ["results/tests", "work/07-fragment-translation/slot_lines.json"], "generated_files": ["MustacheTest_test.cj", "ThreadSafetyTest_test.cj"], "results_tests_dir": "D:\\cj-platform-test\\runs\\03-jmustache\\run-03\\results\\tests", "mapped_slot_lines": 89, "isolated_slots": [{"slot_id": "C001_T003", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T004", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T005", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T006", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T007", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T008", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T009", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T010", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T011", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T012", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T013", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T016", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T024", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T025", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T026", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T027", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T029", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T030", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T031", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T037", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T060", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T061", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T062", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T063", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T064", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T065", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T066", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T067", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T068", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T069", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T070", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T071", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T072", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T073", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T090", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T091", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T120", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T121", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T122", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T123", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T124", "file": "MustacheTest_test.cj"}, {"slot_id": "C001_T125", "file": "MustacheTest_test.cj"}]}`
- **08_runtime_validation**: `{"status": "done", "updated_at": "2026-12-12T12:53:24+08:00", "artifacts": ["results/reports/compile_report.json", "results/reports/comparison_report.json"], "compile_status": "ok", "tiers": {"PASS_VERIFIED": 82, "PASS_WEAK_WARNING": 0, "COMPILE_FAIL": 0, "EXEC_MISMATCH": 0, "ENV_OR_CRASH": 0, "COUNT_MISMATCH": 30, "BLOCKED_UNSUPPORTED": 14}}`
- **09_feedback**: `{"status": "done", "updated_at": "2026-12-12T12:53:24+08:00", "rounds": 1, "artifacts": ["work/08-runtime-build/verification_history.json"]}`
