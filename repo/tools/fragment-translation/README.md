# `fragment-translation`（Step 5–7 骨架分片、Batch 切片与装配工具）

- 核心文件：
  - `batch_slicer.py`：骨架请求包生成、Batch 自动装箱（基建优先 + 方法数/行数双上限）、规则动态挑选、5 道输出清洗与仓颉测试代码回填组装（生成 `slot_lines.json` 行号反查表）。
  - `skeleton_parts.py`：超大测试类按方法数分片、预分配不重叠 `slot_id` 及确定性合并。
- 独立运行：`python batch_slicer.py --config ../../configs/task_06_caverphone.json --action pack|ingest|assemble`
