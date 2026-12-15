# R06.2 实际开发评估与发布判定

整体 **PARTIAL**。文件管理器归因崩溃已修复；jmustache 测试模块环境仍有真实错误，三项目全面就绪仍 **BLOCKED**。不宣称已满足全部发布门槛。


新索引 jmustache 的第一层累计 **1,093,350 Token**，实际必读批量响应 **394,802 Token**，合计 **1,488,152 Token**；固定模拟查询累计 **2,956,458 Token**。142 个片段保留，可信断言覆盖仍为 0。保守源码依赖展开与 2567 次必读资源的成本尚未收敛，轻量化发布目标未通过；不能把查询/验证通过写成实验全面就绪。新旧索引覆盖不同，不把增量全部归因于展示冗余。

## 实际变更

- 标准文件身份适配和冻结真实 SOURCE_PATH；源码解码/哈希/字节与 UTF16 坐标保持校验，release、输入文件与 classpath 顺序未改变。
- 对照最小复现：旧后端 ATTRIBUTION_FAILED，新后端 ATTRIBUTED；真实缺失类型仍报告错误。
- 两层结构保留；默认材料增加源码保留理由、可读未知和可执行 read 入口，程序自动路由索引。
- 未扩展构造字段传播。既有保守候选与入口节选规则保留；不按样例硬编码。

## 验收

- 当前生产/兼容/负例 73 项通过；相关原回归 56 项通过；独立源码包安装依赖后 73 项通过。各套有重叠，不相加。
- 首次源码包未安装 Python 依赖失败；PyPI 安装超时。随后独立复制已安装依赖，确认导入路径位于解压包内，版本 jsonschema 4.25.1 / tiktoken 0.12.0，重新测试通过。
- 最终源码包相对实际测试包仅文档和清单变化；非 Markdown 文件逐字节一致，证明见 evidence/source-runtime-equivalence.json。
- 三项目同索引实际生成、验证、查询和打包通过，片段集合、候选和规范 D2-D5 与 R06.1 一致。
- 索引恢复与消费优化分别记录，不混合作等覆盖比较。

## 同索引成本

| 项目 | R06.1 默认 | R06.2 默认 | 必须补查 | 模拟累计 API 响应成本 | 断言数 |
|---|---:|---:|---:|---:|---:|
| diff-utils | 4741 | 7528 | 0 | 11522 | 20 |
| jmustache | 58251 | 82706 | 0 | 1551012 | 0 |
| levenshtein | 10399 | 14574 | 0 | 36402 | 56 |

本轮默认 Token 上升来自可读未知、保留理由与逐任务可执行查询命令。不能称进一步压缩；消费表达仍可在后续实验中压缩。必须补查为零不等于知识完整。固定模拟每片段再取一次完整当前测试文件响应，不跨任务缓存；包含 API 包装，不是模型账单，也不包含骨架及控制索引。

## jmustache 归因与恢复边界

旧索引保留；新索引从同一 PR01 分析重建。旧 3872 条为 NO_ELEMENT；新 3839 COMPILER_BOUND、32 ERROR_TYPE、1 ERROR_DIAGNOSTIC，3779/3872 trusted，13 冲突保留。主源码 2316/2336 trusted，测试源码 1463/1536 trusted；覆盖报告中有字段、源码方法、构造器及 7 组重载声明。
主源码 ATTRIBUTED；测试 ATTRIBUTED_WITH_ERRORS，55 条诊断，主要是命名模块不读取未命名模块中的 JUnit。人工核查未发现可信 JUnit Assert 绑定，不能用大量已恢复的业务引用代替断言覆盖证明。完整诊断见 evidence/binding-review.json。两个实际选定测试文件的分母另列：1116/1175 trusted，10 冲突，20 SOLVER_ONLY；SharedTests.context(Object[]) 等真实 helper 已核对，详见 selected-scope-binding-review.json。
真实 POM 含模块编译与测试编译配置差异。当前静态测试编译环境尚未完整表达该策略；本轮未伪造 --add-reads、删除 module-info.java、改变 release 或降低可信门槛。下一步须依据真实构建模型建立准确测试编译策略并新建索引。当前 PATH 无 mvn，默认本地 Maven 仓库没有 POM 指定的 compiler plugin 3.16.0；没有改用其他缓存版本。该事实仅描述当前环境，见 build-model-boundary.json。

新索引实际生成/验证/打包结果：

```json
{
  "generate": {
    "command": [
      "C:\\Users\\jiangyizhou\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe",
      "-m",
      "r06.export61",
      "--index",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\jmustache-index",
      "--output",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\release3\\jmustache-recovered",
      "--facts-bundle",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\recovered-canonical-cache",
      "--file",
      "src/test/java/com/samskivert/mustache/MustacheTest.java",
      "--file",
      "src/test/java/com/samskivert/mustache/SharedTests.java"
    ],
    "cwd": "C:\\Users\\jiangyizhou\\.codex\\worktrees\\jtcc-r06\\java-cangjie-test-bridge",
    "exitCode": 0,
    "seconds": 1165.3696,
    "status": "PASS"
  },
  "verify": {
    "command": [
      "C:\\Users\\jiangyizhou\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe",
      "-m",
      "r06",
      "verify",
      "--index",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\jmustache-index",
      "--output",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\release3\\jmustache-recovered"
    ],
    "cwd": "C:\\Users\\jiangyizhou\\.codex\\worktrees\\jtcc-r06\\java-cangjie-test-bridge",
    "exitCode": 0,
    "seconds": 187.3213,
    "status": "PASS"
  },
  "package": {
    "command": [
      "C:\\Users\\jiangyizhou\\.cache\\codex-runtimes\\codex-primary-runtime\\dependencies\\python\\python.exe",
      "-m",
      "r06",
      "package",
      "--index",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\jmustache-index",
      "--output",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\release3\\jmustache-recovered",
      "--archive",
      "D:\\JTCC_experiment_artifacts\\jtcc-r062-20261215\\release3\\jmustache-recovered.zip"
    ],
    "cwd": "C:\\Users\\jiangyizhou\\.codex\\worktrees\\jtcc-r06\\java-cangjie-test-bridge",
    "exitCode": 0,
    "seconds": 187.165,
    "status": "PASS"
  }
}
```

新索引成本（范围/知识恢复发生变化，不作为纯压缩对照）：

```json
{
  "case": "jmustache",
  "track": "R06.2 new index; coverage differs",
  "mandatoryTokens": 379748,
  "sourceTokens": 9761,
  "defaultTokens": 1093350,
  "semanticsTokens": 10146,
  "simulatedResponseTokens": 1468306,
  "defaultPlusMandatoryTokens": 1473098,
  "simulatedCumulativeTokens": 2941404,
  "fragments": 142,
  "assertions": 0,
  "distinctCandidateMembers": 168,
  "tokenizer": "cl100k_base",
  "scenario": "one full current source file API response per fragment; no cross-task cache; excludes skeleton/control index",
  "mandatoryBatchTokens": 394802,
  "mandatoryResourceOccurrences": 2567,
  "defaultPlusMandatoryBatchTokens": 1488152,
  "simulatedBatchCumulativeTokens": 2956458,
  "supportSourceTokens": 890473,
  "gapsAndLookupTokens": 46475,
  "skeletonDefaultTokens": 7359
}
```

## 阶段状态

| 阶段 | 判定 |
|---|---|
| A 文件管理器崩溃 | PASS：最小复现及真实主源码归因恢复 |
| A 测试环境与断言 | BLOCKED：模块可读性及可信 JUnit Assert 绑定尚未恢复 |
| B 消费入口 | PASS：可读原因、未知、包内查询；成本收敛 PARTIAL |
| C 字段传播扩展 | NOT_RUN / DEFERRED：非本轮基本发布前置 |
| D 稳定候选 | PARTIAL：支持范围验证通过，三项目全面就绪未通过 |

## 发布范围与下一步

消费流程、已支持规则和查询可用于有明确边界的实验；jmustache 的完整测试语义输入仍阻塞。主要架构保持冻结。先恢复可核实的测试模块环境，再进行外部 Agent 消费及翻译实验。真实模型翻译、输入业务测试、push 均 NOT_RUN。

生产提交：1461e23；R05 干净且未修改。全部命令、退出码和中间失败保留在 evidence。
