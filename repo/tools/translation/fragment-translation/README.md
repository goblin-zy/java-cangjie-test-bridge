# `fragment-translation`（Step 5–7 Batch 切片与装配工具）

- 核心文件：
  - `batch_slicer.py`：Batch 自动装箱（基建优先 + 方法数/行数双上限）、规则动态挑选、5 道输出清洗与仓颉测试代码回填组装（生成 `slot_lines.json` 行号反查表）。
  - 骨架分片与合并见 [独立骨架翻译器](../cangjie-skeleton-translator/README.md)。
- 独立运行：`python batch_slicer.py --config ../../../configs/task_06_caverphone.json --action pack|ingest|assemble`
