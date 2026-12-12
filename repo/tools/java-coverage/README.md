# `java-coverage`（Step 2c 按需覆盖率工具）

- 核心入口：`on_demand_coverage.py`
- 功能：解析 `context-tool` 导出的 `tasks.json` / `tests/*.json` 中仍存在未解析引用的测试 selector，仅针对这些用例按需调用 JaCoCo 采集方法级覆盖，以 O(1) JSONL 格式增量写入 `work/03-context/coverage.jsonl` 并生成 `coverage_index.json`。
- 独立运行：`python on_demand_coverage.py --config ../../configs/task_06_caverphone.json`
