# `tools/` 原样复用的现有工具目录导航

R04 V3 另新增 `jtcc/` 源码组件及总控 provider，提供骨架辅助上下文与片段上下文；不是替换 Java 骨架提取器。JTCC 使用方法以 [静态交付手册](../docs/USAGE_STATIC_RELEASE.md) 为准。下表说明其余既有工具的来源。

本目录下所有工具均从 GitHub 最新分支**原样复制、未改动一行源码**，并补齐了原分支自带的自动化回归测试，方便对应负责成员在各自目录内独立优化和回归验证。

| 子目录 | 来源 GitHub 分支 | 在总控流水线中的位置 | 自带回归测试（优化后请先跑通） |
| --- | --- | --- | --- |
| `java-skeleton-extractor/` | `蔡俊杰week12` | **Step 1**：提取 Java 测试骨架与 `members.json` | 编译并提取样例目录，核对 `members.json` |
| `context-tool/` | `codex/jiang-week12-integration` | **Step 2 & 6**：构建静态索引、导出 `suite`、响应 `need_context` 符号查询 | 进入 `tools/context-tool` 执行 `python -m unittest discover -s tests` |
| `java-coverage/` | `hyz-week10-translation-all` | **Step 2c（参考基线）**：当前由 `orchestrator/on_demand_coverage.py` 按需 JSONL 包装调用；可直接在本目录重构替换 | 见 `docs/02_各工具接口规约与队友优化指南.md` |
| `project-materials/` | `hyz-week10-translation-all` | **Step 0**：复用其中 `src/src/pmtool/cj_ast.py` 解析 `ast_dump.exe` 生成 C03；`pmtool` 主流程待简化裁剪 | `pmtool.py doctor` / `check` |
| `rule-mapping/` | `hyz-week10-translation-all` | **Step 5**：提供 33 条通用转换规则 `translation_rules.json` | 校验 JSON 格式与规则 ID 唯一性 |
| `skeleton-checker/` | `蔡俊杰week12` | **Step 4b**：填充前校验仓颉骨架声明、包命名空间与槽位标记 | 配合样例骨架运行 `check_skeleton.py` |
| `fragment-translation/` | `hyz-week10-translation-all` | **Step 5–7（参考基线）**：当前由 `orchestrator/batch_slicer.py` 提供 Batch 化扩展；可在原工具内吸收升级 | 进入 `tools/fragment-translation` 执行 `python -m unittest discover -p "test_*.py"` |
| `static-validation/` | `hzy-week11` / `jiang-week12` | **Step 9b（按需辅助验证）**：对 `PASS_WEAK_WARNING` 或抽检用例做跨语言静态比对 | 进入 `tools/static-validation/src` 执行 `python -m unittest discover -s tests` |
