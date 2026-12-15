# R06.1 实际验收检查点（2026-12-15）

支持范围内A–E收敛PASS；材料知识保留PARTIAL，jmustache原归因数据BLOCKED。65项兼容/新增测试与56项相关旧回归通过；独立源码包65项通过。不同轮次有重叠，不相加。

| 项目 | 版本 | 第一层Token | 必查Token | 累计Token |
|---|---|---:|---:|---:|
| diff-utils | R06 | 9257 | 0 | 9257 |
| diff-utils | R06.1 | 4741 | 0 | 4741 |
| jmustache | R06 | 88137 | 0 | 88137 |
| jmustache | R06.1 | 58251 | 0 | 58251 |
| levenshtein | R06 | 27234 | 0 | 27234 |
| levenshtein | R06.1 | 10399 | 0 | 10399 |

三个固定索引、源范围、片段集、候选集、完整D2–D5事实和无source-links proof保持一致；固定cl100k_base。每片段独立阅读，不跨任务缓存。模拟查询另计完整源文件内容/实际响应成本。声明环境和所属类泛型头计入支撑源码，组件分词与全文分词不严格相加。

Levenshtein异常样例从3082降到684Token；两个方法仅在已证明入口即异常时展示原文节选，普通返回值测试仍保留完整实现。实际证据ID d72cee7c23c6ddaa1990f62d5a9a1b42 可按当前任务查询，约977字节；完整本片段契约包含可达事实，约235KB，不必读整文件6.64MB。

jmustache底层summary确认ATTRIBUTION_FAILED，JavacFileManager.asPath与Modules.checkSourceLocation异常；源码对象/模块适配需另建索引修复。其成本仍高于R05，不宣称未知helper已补齐，也不将归因失败误写成零编译错误通过。

改动在r06/消费层，D0–D7、orchestrator、旧configs与R05工作区不改。验证器不调用生产选择器；共享低层适配器的局限明确保留，独立黄金与重哈希负例覆盖支持范围。模型/业务测试/push均NOT_RUN。
