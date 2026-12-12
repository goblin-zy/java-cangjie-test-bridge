# 实现来源与复用边界

本轮实现直接接受项目源码的本地程序路线，不启动 ReCodeAgent 的服务器或模型调用链。

阶段定版 0.3.0 新增本项目内部结构分析：JavaParser 语句/容器遍历、位置身份和只读断言/特征记录；不复用 AlphaTrans 测试改写脚本，不生成可执行前缀，也不实现其源程序转换。取消独立预处理的职责说明见 docs/阶段定版与预处理取消说明.md。

| 来源 | 借鉴或复用 | 本轮处理 |
| --- | --- | --- |
| 本项目 `project-context-preprocessor` | 目录扫描、Maven 字面声明与资源识别的已有 Python 代码 | 改编为本模块 `layout.py`；不调用该程序，不读取其配置或事实，不随包保留旧接收器 |
| 本项目 `java-test-context` 0.1.1 | 已验证的绑定、查询、预算、精简阅读能力 | 保留并改写直接源码接口；Java 结构事实改由本轮 JavaParser 提取；新增共享及逐条上下文 |
| 公共材料工具 `src/adapters/java/ProjectExtractor.java` | JavaParser、JavaSymbolSolver、Reflection/源码根/JAR 组合求解 | `tools/SymbolFacts.java` 改写适配，提取结构、精确区间、静态派发边界、资源锚点及未解析状态；不执行公共材料工具自身流程 |
| AlphaTrans `create_schema.py` | 先存项目级结构、声明和调用关联 | 组织成项目 schema；不复用其 CodeQL 文本入口和机器路径 |
| AlphaTrans `prompt_generator.py` | 根据当前片段选取字段、调用上下文 | 阶段化组装和按需读原文；不采用字段子串匹配或一次塞入全部上下文 |
| ReCodeAgent 项目分析工具与提示词模板 | 项目事实与任务证据分开、Agent 按问题补查 | 普通 Python CLI；没有复制其 LSP/MCP 服务实现 |

本地核对版本：公共材料工具分支 `hyz-week10-translation-all`，提交 `8cc9485ead9ac71eccf6c55a725176a1adc808dc`；AlphaTrans 提交 `c1cabf93d41a153de207d6b098e1da7bbd79abab`；ReCodeAgent 提交 `3a61479e718e8464e60e5bbb8bde0368279ae42f`。原始核对材料位于本工作区 `audits` 中，交付运行不依赖它们。

离线 JAR 从本工作区已下载并记录摘要的公共材料工具缓存复制，逐一比对原 `artifacts.json`。实际文件与 SHA-256 见 `vendor/java-libs/manifest.json`。没有将业务工程或第三方 JAR 自动加入运行时 classpath；第三方工程 JAR 只交给解析器读取声明。

JavaParser／SymbolSolver 为 3.26.3，Gson 为 2.11.0。依赖 JAR 原样保留；能从 JAR 提取的 LICENSE 文本和内嵌 POM 保存在 `vendor/licenses`，未额外补齐所有传递依赖的独立许可证全文。依赖自身的许可说明适用于对应依赖，不代表整个输入工程的许可。
