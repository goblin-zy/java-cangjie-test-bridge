# 统一材料查询

公共入口为 `python -m jtcc query --root MATERIAL_OR_RUN_DIRECTORY`。程序识别已有材料格式，调用原读取器，不重新分析、不执行项目代码、不生成新的语义事实。

```powershell
python -m jtcc query --root run/java
python -m jtcc query --root run/java --task TASK_ID --view source
python -m jtcc query --root run/java --task TASK_ID --member MEMBER_ID
python -m jtcc query --root run/cj --task TASK_ID --assertion A0
python -m jtcc query --root run/detail --task TASK_ID --view values --node VALUE_ID
python -m jtcc query --root run/fragment --language JAVA --view summary
```

| 材料 | 自动识别 | 支持查询 |
|---|---|---|
| SOURCE/LIGHT | context-index + source-manifest | 目录、任务、原文、成员、文件、缺口、语法调用候选 |
| Java FULL | 原生context-index及原资源路由 | 任务目录、summary/contract、断言、成员、调用、gap/resource |
| 仓颉原生测试 | cj-native-context-v1 | 测试、原文、断言来源、成员、调用、缺口 |
| 仓颉业务/已审核映射上下文 | allowedMembers或task-plan | 成员、文件、声明、facts/references/evidence；映射调用契约 |
| 双端共同详细包 | jtcc-detail-index-v1 | 断言、值、依赖、声明、证据、来源与位置 |
| 装配目录 | result.json的materials导航 | 仅本次装配允许的语言、任务和资源 |

默认summary。多语言装配必须指定language；`--task`与`--test`兼容，`--root`与`--run`兼容。业务源码可使用`--owner`和`--module`消歧，裸成员名有歧义时拒绝任选。其他材料不接受无意义的业务限定符。

选择器必须生效：member/file/assertion/call/gap/resource/node最多一个。显式错ID、错语言、越界和超预算返回BLOCKED、退出码2，不回退到整个契约。默认最终UTF8响应上限2MB，使用`--max-bytes`调整；不截断源码。成功退出0。SOURCE/LIGHT的断言、值来源和完整证据查询明确不可用，不把空数组当作无断言；`view=calls`仅返回原有语法候选，不声称可信绑定。

详细包使用`--node`查询原详细协议ID，未统一伪造各后端内部ID。公共CLI及选择器统一，原后端返回结构保留，避免改变已有协议。需要共同结构时使用原`jtcc_detail export`导出的第二层，不增加材料层。

新装配结果在`materials.lookup.publicPythonArgv`提供可直接执行的参数，从装配目录运行。旧`pythonArgv`、query_run.py及原生CLI继续保留。SOURCE/LIGHT的装配查询校验源快照及装配文件摘要，并限制到当前任务及其支撑/延后成员。

```powershell
# 旧入口继续可用；不要求重生成历史材料
python -m source_context query --root run/java --member SOURCE_MEMBER_ID
python -m orchestrator.lookup --run run/fragment --language JAVA --view summary
python -m cj_native read --bundle run/cj --test TASK_ID --view source
python -m jtcc_detail read --bundle run/detail --task TASK_ID --view assertions
```
