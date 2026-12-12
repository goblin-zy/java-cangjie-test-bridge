# `tools/` 独立工具模块导航

本目录集中存放流水线 Step 0 → Step 9 的全部 **11 个独立工具模块**；总控层 `orchestrator/` 仅负责流程编排、断点状态、模型并发派发与外部工具适配，不再混放业务工具代码。

| 执行阶段 | 子目录 | 核心入口文件 | 职责说明 |
| --- | --- | --- | --- |
| **Step 0** | `preflight-gate/` | `preflight_c03.py` | 0-Token 仓颉 C03 签名提取、Java 测试前置门控与依赖闭包收集 |
| **Step 0** | `project-materials/` | `src/src/pmtool/cj_ast.py` | 仓颉 `ast_dump.exe` AST 规范化解析库 |
| **Step 1** | `java-skeleton-extractor/` | `src/JavaTestSkeletonExtractor.java` | 提取 Java 测试骨架与 `members.json`（支持组合测试注解预扫描） |
| **Step 2 & 6** | `context-tool/` | `context_tool.py` | Java 静态索引（`build`）、套件上下文导出（`suite`）与按需符号检索（`search`/`read`） |
| **Step 2c** | `java-coverage/` | `on_demand_coverage.py` | 按需 JaCoCo 方法级覆盖率采集（JSONL 增量输出） |
| **Step 4b** | `skeleton-checker/` | `check_skeleton.py` | 仓颉测试骨架结构、包名与填充槽位校验 |
| **Step 5** | `rule-mapping/` | `translation_rules.json` | 33 条 Java → 仓颉转换规则库（带 `tags` 与 `prompt_hint` 动态选条） |
| **Step 5–7** | `fragment-translation/` | `batch_slicer.py`、`skeleton_parts.py` | 超大类骨架分片与合并、Batch 自动装箱切片、5 道输出清洗与代码组装 |
| **Step 8** | `runtime-validation/` | `runtime_verifier.py` | Java 基准运行、`cjc` 编译运行、7 档对账分级与轻量变异检出 |
| **Step 9** | `feedback-retranslator/` | `feedback_retranslator.py` | 编译/运行失败反馈定位、单槽修复包生成与相同错误熔断 |
| **Step 9b** | `static-validation/` | `src/verify_tool.py` | 按需跨语言静态结构对齐与差异核查（独立辅助验证工具） |

## 回归测试命令

```powershell
$PY = "D:\cj-platform\env\python\python.exe"

# 1. context-tool 单元测试（42 项）
& $PY -m unittest discover -s D:\cj-platform\repo\tools\context-tool\tests -t D:\cj-platform\repo\tools\context-tool

# 2. static-validation 单元测试
& $PY -m unittest discover -s D:\cj-platform\repo\tools\static-validation\src\tests -t D:\cj-platform\repo\tools\static-validation\src
```
