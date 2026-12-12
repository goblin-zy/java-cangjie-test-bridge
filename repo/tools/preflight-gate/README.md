# `preflight-gate`（Step 0 前置门控与 C03 签名抽取）

- 核心入口：`preflight_c03.py`
- 功能：调用 `ast_dump.exe` + `tools/project-materials/src/src/pmtool/cj_ast.py` 0-Token 提取仓颉公开签名清单（`cangjie_symbols.json`），按主被测类与符号匹配过滤不可迁移 Java 测试，并通过 BFS 闭包追踪通配符导入、静态导入和全限定名辅助类。
- 独立运行：`python preflight_c03.py --config ../../configs/task_06_caverphone.json`
