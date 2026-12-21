# `runtime-validation`（Step 8 运行验证与轻量变异测试工具）

- 核心入口：`runtime_verifier.py`
- 功能：执行 Java JUnit 基准、在纯 ASCII 目录编译运行仓颉测试（含 `cjc` 诊断行号反查到精确 `slot_id`）、7 档对账分级与可迁移通过率统计，以及可选的轻量变异测试检出。详见 `docs/04_运行验证模块说明.md`。
- 独立运行：`python runtime_verifier.py --config ../../configs/task_06_caverphone.json [--with-mutation]`
