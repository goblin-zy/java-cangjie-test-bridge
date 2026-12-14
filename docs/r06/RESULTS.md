# R06 验收检查点（2026-12-15）

总体PARTIAL：独立静态工具的有界闭环已验证，完整语义、运行时效果、任意外部分片和稳定降成本未完成。

- 原生基线330项、后端40项通过；最终R06新增29项、相关原有回归56项通过。56与330有重叠，不相加宣称独立总数。
- 独立源码ZIP解压后新增29项通过，实际重新分析Java测试夹具，不需要orchestrator、目标工程或模型。
- 三个项目固定代码生成、独立验证、查询、ZIP校验通过：DiffTest 5片段/5 WITH_GAPS；jmustache 142/140；Levenshtein 10/9。后者真实旧members.json接入10个消费者ID，无目标骨架依赖。
- 代码身份SHA256：818f23b0c416a7e50075632d4ae01a137e057ab8f2101b09c62312db677b499f（r06/context.py）。
- 同index、范围、片段与无source-links proof的314条版本/片段成本记录；固定cl100k_base。默认加必须补查合计：DiffTest R05 4838 / R06 9257；jmustache 48210 / 88137；Levenshtein 33586 / 27234。信息量不同，不是纯压缩对照，不证明翻译效果或普遍节省。

原D0–D7底座、orchestrator及旧configs未改。独立包保留复用底座相对路径；提示词、模型、目标语言骨架、C03和slot不进入新工具调用链和独立包。

已知边界包括：jmustache部分引用未绑定，保守构造/初始化展开可能过多；fixture状态UNKNOWN；动态资源/动态派发不闭合；直接Jupiter assertThrows尚未解释，已支持的AssertJ异常链有重哈希负例。查询不制造未知语义，完整verify需要原冻结索引。没有执行业务测试、模型或push。

本机完整交付：原共享工作区deliverables/JTCC_R06_交付成果_20261215；外部证据D:/JTCC_experiment_artifacts/jtcc-r06-20261215；最终材料release-frozen。完整命令、失败原文、成本CSV、项目源码ZIP及context.zip均在交付目录。恢复过程见仓库根R06_DEVELOPMENT_STATE.md。
