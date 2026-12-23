# 仓颉上下文限定试用版

业务提取可以只输入仓颉工程。首次操作请读[仓颉使用指南](../docs/cangjie_usage.md)，无需Java材料或JDK。将目标业务补充给Java翻译任务时，再提供Java冻结上下文、审核映射和外部骨架成员表。工具完成两层材料交付后结束。

Java片段驱动的多API选材和有限断言来源核查继续保留。统一查询见[公共入口](../docs/unified_query.md)，历史实验资料见[归档说明](../docs/legacy_migration.md)。独立提取需要Python3.11+和仓颉SDK1.2.0；JDK17用于需要Java骨架核验的映射流程。

以下保留已有接口与历史试用说明。Git仓库不包含下述历史实验目录；当前生成流程以仓颉指南为准。

## 历史试用包的文件

- 实际样例/agent-inputs/skeleton-agent-input.md：骨架角色的完整输入，包括外部 Java 骨架、当前成员身份和目标业务声明。
- 实际样例/agent-inputs/fragment-agent-input.md：片段角色的完整输入，包括当前槽位、完整当前 Java 测试及其默认材料、仓颉业务材料和 getDeltas 独立映射。当前测试正文只注入一次。
- 实际样例/skeleton-output/：本轮生成的目标骨架和测试成员与槽位的映射。该映射不同于 business-mapping.json 的业务 API 对应。
- 实际样例/translation/：本轮译文、人工断言来源核查及常量断言负例。两个输入由当前 Codex 会话按顺序读取并分角色处理，没有自动调用两个独立模型会话。
- 实际样例/cangjie-context/ 和 assertion-context/：同一测试的两个业务入口上下文，分别覆盖 diff 和 getDeltas。各自仍为 primary + lookup 两层，未新增第三层。

## 使用工具

从工具源码.zip 解压后的根目录运行。首次分析用新输出目录：

```powershell
python -m cj_context index --project D:/project/cangjie --output D:/run/index --cjc E:/cangjie/bin/cjc.exe
python -m cj_context context --index D:/run/index --output D:/run/context --task TASK --member EXACT_MEMBER_ID
```

映射模式加 `--mapping mapping.json --java-bundle Java材料目录`。显式空映射是错误，未传映射才是独立仓颉模式。必须明确 parameterAdaptation；零参数写明无需位置参数。只能使用有编译器证据的方法或构造调用，字段、类型、方法引用不算调用。

从对应材料根目录执行正文查询。装配输入中已注明相对材料目录，Java 和仓颉的点号根目录不可混用。

```powershell
python -m cj_context read --bundle . --task TASK
python -m cj_context read --bundle . --task TASK --view contract
python -m cj_context read --bundle . --task TASK --member EXACT_MEMBER_ID
python -m cj_context read --bundle . --task TASK --member EXACT_MEMBER_ID --view facts
python -m cj_context read --bundle . --task TASK --file src/example.cj
```

默认是轻量目录；contract 保留完整任务详情，原成员原文、facts、references、evidence 查询仍可用。`--max-bytes` 限制最终 UTF-8 成功响应字节数，包含缩进及末尾 LF；失败响应退出码为 2，不按成功响应限额截断。`--snapshot` 拒绝过期版本。

```powershell
python -m cj_context verify --bundle D:/run/context --source D:/project/cangjie --expected reviewed-expected.json
python -m unittest cj_context.tests.test_replay -v
python -m unittest cj_context.tests.test_context -v
```

预期表必须明确 mode、snapshot、task、entry、required。映射任务还需要 javaSnapshot、mapping、mappingEvidenceHash；建议记录 declarations、ranges、facts、references 和 gaps。无精确范围的必需成员要在 fallbacks 中登记原始完整文件 SHA256，成功状态为 WITH_GAPS，不能冒充精确成员。新严格 verify 不把旧版无模式预期自动升级为通过；旧包可继续查询，需重新生成并审核新预期后再验证。

## 总控装配入口

```powershell
python -m orchestrator.assemble_cj_context --help
```

该离线适配器先验证材料，再核对外部提取成员、源码快照和槽位。支持独立的断言业务映射及查询上下文。不会调用模型、编译测试或采集覆盖率。历史运行命令在外部试用包的实际样例/logs/commands.json中。

## 完整回放

本节仅适用于带有 `实际样例/reproduce.py` 的历史试用包。该脚本已经归档，不在当前Git仓库内。将历史工具源码.zip 解压到 D:/jtcc-tool，并使用新的ASCII输出目录：

```powershell
python 实际样例/reproduce.py --tool-root D:/jtcc-tool --out D:/jtcc-trial-replay --cjc E:/cangjie/bin/cjc.exe --java-home 'C:/Program Files/Java/jdk-17'
```

脚本验证两端材料、重做双角色输入装配、编译运行仓颉正例和负例、重新编译运行 Java 原测试。它回放已有译文，不生成新的模型结果。常量断言负例会运行通过，但人工核查应拒绝，不能把运行通过等同于忠实翻译。

RELEASE_MANIFEST.json 覆盖源码包最终全部文件（排除清单自身）。JAVA_MVP_BASELINE_MANIFEST.json 仅记录旧 Java MVP 原始基线，包含其当时文档哈希，不用来校验当前扩展版 README 或状态文件。
