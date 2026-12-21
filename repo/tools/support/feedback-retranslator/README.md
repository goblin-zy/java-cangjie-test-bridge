# `feedback-retranslator`（Step 9 失败反馈与单槽重译工具）

- 核心入口：`feedback_retranslator.py`
- 功能：汇总运行验证结果（编译失败 `COMPILE_FAIL`、结果不一致 `EXEC_MISMATCH` 及可选弱断言告警 `PASS_WEAK_WARNING`），生成单槽位定点修复包，执行最多 2 轮强模型修复、连续相同错误熔断与目标业务行为差异（`target_behavior_diff`）保护。
- 独立运行：`python feedback_retranslator.py --config ../../../configs/task_06_caverphone.json --round 1`
