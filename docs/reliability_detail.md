# 可靠装配与双端共同详细协议

首次翻译仅依赖Java源码、分析环境和外部骨架交接。仓颉独立材料供外部消费者使用。JTCC不调用模型、不判断译文等价、不自动修复译文。旧before/after入口保留兼容，不是两端导出的前置步骤。

## 环境与源码准备

Python3.11+、同一Python对应的jsonschema及完整JDK17。原工程release、classpath、编码按prepare.json显式提供；仓颉独立提取使用SDK1.2.0。不要混用Python3.12与3.13的二进制依赖目录。

```powershell
python -m pip install -r tools/jtcc/prototypes/jtcc/requirements.txt
python -m orchestrator.prepare_java --request prepare.json --output D:/runs/prepared
python -m orchestrator.review_task --request D:/runs/prepared/requests/TASK.json --output D:/runs/skeleton
```

Java外部骨架按原始源字节重新执行已有提取器策略核对声明集合、所有者、签名与范围；需要完整JDK。源码准备失败保留OUTPUT.failure.json，包含实际命令、输出、环境配置与返回码。

骨架输入按sourceHash+类身份给skeletonReuseKey，同类只需消费一次。保留源骨架、字段、类型、注解与成员角色，不复制片段业务算法/断言说明/长查询列表。上游返回slotMap+skeleton后生成片段输入；映射中的源位置必须与当前成员一致，目标签名和槽位必须匹配。新交接格式保留原始未填充目标骨架与结构化槽位在lookup，摘要纳入assembly-manifest。after中assembly与translatedSource必须同给或同缺；它只验证接口一致性，不代表翻译正确。

## 查询及启动

```powershell
python TOOL_ROOT/orchestrator/query_run.py --run D:/runs/fragment --language JAVA --view summary
python TOOL_ROOT/orchestrator/query_run.py --run D:/runs/fragment --language JAVA --assertion ASSERTION_ID
python TOOL_ROOT/orchestrator/query_run.py --run D:/runs/fragment --language JAVA --resource gap:1
python TOOL_ROOT/orchestrator/query_run.py --run D:/runs/fragment --language JAVA --member 'difflib.Chunk#<init>(int,T[])'
```

最后一条对应实际DiffTest材料；其他项目使用其真实lookup成员身份。此启动脚本从自身位置配置模块路径，与当前工作目录无关。result.materials.lookup.launcher声明解释器、模块根、运行目录及默认summary视图。总控按primary.fragment或primary.skeleton选择角色，entry在有槽位时指向片段输入。

旧的无选择器用法仍读完整契约；新默认阅读提示使用summary。--test必须属于本次发布范围；显式member/assertion/call/resource必须生效或BLOCKED，冲突、未知及超预算均拒绝。不得把查不到变成整个默认契约。仓颉查询不接受Java资源选择器。

## 共同第二层协议

```powershell
python -m jtcc_detail export --language JAVA --input D:/runs/prepared/java --output D:/runs/java-detail
python -m jtcc_detail export --language CANGJIE --input D:/runs/native/native --output D:/runs/cj-detail
python -m jtcc_detail list --bundle D:/runs/java-detail
python -m jtcc_detail read --bundle D:/runs/java-detail --task TASK --view assertions
python -m jtcc_detail read --bundle D:/runs/cj-detail --task TASK --view values --id VALUE_ID
python -m jtcc_detail validate --bundle D:/runs/cj-detail
```

导出到新目录，位于原生包之外，避免改变冻结原生清单。它是第二层的可版本化公共表示，不增加Agent阅读层。保留原生索引/查询，用相同schema和读取程序消费共同详细信息，无须另一语言、审核表或after。

目录包含index.json路由、每测试一个tasks/*.json、去重原字节source/*.bin、完整manifest.json。通用读取器仅使用这些文件，不读取原生材料。原始源码单独按摘要去重，不塞进每个事实。

核心字段：schema/language/snapshot/task；sources与BYTE半开spans（保留UTF16/BYTE原生坐标、精度和范围摘要）；assertions的次序、观察/方向/角色/精确信息；values的来源、接收者、有序参数、类型/字面量；dependencies和declarations区分TRUSTED、SYNTAX_CANDIDATE、UNRESOLVED；gaps及evidence显式未知、影响和依据。extensions只放原生版本/身份。来源缺失与解析未知分开，不虚构源码位置。

Java精确类比较保持EXACT_RUNTIME_CLASS，仓颉类型判断为SUBTYPE_TEST；显式equals保留接收者到参数的方向。无静态依据的仓颉双参数断言保留POSITIONAL，不猜测Java的expected/actual。共同格式不等于共同语义，更不等于两端配对或等价。

校验覆盖字段/枚举、重复任务、跨任务引用、缺失证据、越界、摘要、原始字节与UTF16换算。相同静态快照导出与覆盖率无关；动态证据不混入共同详细文件。

## 验证与边界

外部check_fixes16项、原35项及10附加请求、两端各5任务20断言金样例、打乱任务、隐藏原生模块读取和重封负例均已验证。最终146回归通过。Java/CJ本机重新生成；同类五份骨架内容相同，可复用1625字节一份。归档运行证据127/107/7对照保持；这是脚本回放，没有新采集或模型收益。

有界第二工程Levenshtein使用已有冻结静态材料，9任务56断言共同导出与读取通过；不冒称本轮完整工程重建。helper/fixture新工程独立生成，重载元数据篡改被拒绝。保持PARTIAL的静态语义，暂不扩展通用切片、完整运行效果、仓颉覆盖率、稀疏审核或翻译验证算法。
