# 整体架构与快速使用

## 职责与材料

Java静态端、仓颉静态端相互独立。总控只准备材料、校验文件交接与调用已有核查器。骨架Agent在外部生成声明和槽位；片段Agent在外部填入当前测试正文；编译/测试在外部执行。工具内不调用模型。

```text
Java源码+环境 → prepare_java → Java两层材料+骨架请求
骨架请求 → 外部骨架/槽位 → java_before → 片段Agent材料
已有仓颉业务(可选)+审核映射 → before → 补充目标业务上下文
外部译文 → native → 仓颉两层材料 → after → 全量/单任务核查
                              lookup ← 各运行的统一材料导航
```

两层设计保持不变。result.json的materials只是入口清单：primary按skeleton/fragment/native/comparison列路径，lookup提供可执行Python参数数组，tasks记录当前任务。Agent默认阅读Markdown，机器清单供总控使用，不默认要求Agent读大型context-index。

## 1. 从完整Java源码准备

```json
{"project":"./java-project","files":["src/test/java/demo/ExampleTest.java"],"analysis":{"release":8,"encoding":"UTF-8","javaHome":"C:/Program Files/Java/jdk-17","classpath":["./libs/junit.jar"]}}
```

```powershell
python -m orchestrator.prepare_java --request prepare.json --output D:/runs/prepared
```

复用r06和现有骨架提取器；读取preparation.json中真实tasks与requests，禁止沿用旧fragmentId。java是公开两层材料；extraction是源成员目录；java.work/java.semantics是本次分析中间产物，不是第三层Agent材料。多个文件分别提取并按源码身份关联。当前包装入口验证UTF-8真实工程；其他输入编码按现有r06能力独立使用，不宣称全编码包装兼容。

## 2. 骨架与片段输入

```powershell
python -m orchestrator.review_task --request D:/runs/prepared/requests/真实任务ID.json --output D:/runs/skeleton
```

首读result.materials.primary.skeleton。外部骨架返回完整目标类和member_mapping，原请求增加slotMap与skeleton即可生成片段输入。两者路径相对请求文件；必须成对，源码身份和槽位必须通过校验。一个目标类可含多个槽位，各请求仅绑定当前成员；实际样例使用同一完整骨架的五个槽位。

片段Agent阅读materials.primary.fragment：完整当前Java测试、目标骨架/当前槽位、原静态上下文、语义和缺口。必要信息不因关闭覆盖率删除。已存在目标业务时保留兼容mode=before，提供index/registry/extraction及可选slotMap+skeleton。

## 3. 仓颉独立提取

```json
{"mode":"native","project":"./cj-project","tests":["test/translated_test.cj"],"support":[],"cjc":"E:/cangjie/bin/cjc.exe"}
```

```powershell
python -m orchestrator.review_task --request native.json --output D:/runs/native
```

entry现在直接指第一份测试Markdown；全部测试路径在materials.primary.native。原context-index仍保留。此模式不加载Java或覆盖率。

## 4. 全量与单任务核查

```json
{"mode":"after","java":"./prepared/java","native":"./native/native","review":"./review.json","task":"真实Java任务ID","assembly":"./fragment-run","translatedSource":"./cj-project/test/translated_test.cj"}
```

省略task为全量；指定task时先完整验证审核计划、两端目录及全部断言，再返回所选任务。scope标注SINGLE_TASK_VIEW及原审核测试数，不能理解成支持任意稀疏审核。未知任务、删减审核测试及不完整断言继续拒绝。

assembly与translatedSource可选配对，用于核查外部交接。assembly须为本次java_before片段输出；核对其源快照、输入摘要、目标类/方法及实际译文文件摘要。译文正文与目标业务语义由核查器有限比较，不能从交接身份一致推出语义正确。

pairing保留实际MANUAL_REVIEWED或EXPERIMENTAL_REBIND；实验重新配对不升级为人工审核。旧完整审核的输出格式保留兼容。

## 5. 统一查询

```powershell
python -m orchestrator.lookup --run D:/runs/fragment --language JAVA
python -m orchestrator.lookup --run D:/runs/after --language CANGJIE
python -m orchestrator.lookup --run D:/runs/native --language CANGJIE --test 真实仓颉任务ID --assertion A0
```

默认读取入口中第一项任务契约；多任务时用--resource contract:ID或--test指定。--member/--call沿用各端真实查询能力，不支持时明确拒绝。仍可直接执行materials.lookup.pythonArgv或原r06/cj_native查询。此入口不编译项目、不读取覆盖率，保留来源端完整性与响应大小校验。

## 6. 覆盖率、验证与暂缓项

覆盖率默认关闭；有效证据可补充实现，缺失/损坏降级UNAVAILABLE，原静态材料照常交付。执行身份摘要非64位小写十六进制时明确拒绝该证据，不能使整条静态装配变为INTERNAL_ERROR。

本轮139项相关回归通过；DiffTest从源码新分析五测/20断言、五槽位填入、仓颉新提取、全量与单任务比较、统一查询和仓颉实际编译/测试走通。复用已有译文，未运行模型。旧Java73项沿用紧邻复核的实跑记录；本轮底层r06代码未改，不把该记录写成本轮重跑。

暂缓：稀疏单任务审核、新静态语义传播/通用切片、继承equals/fixture完整证明、正则类型解析的通用替代、多模块/全编码包装、缓存与性能优化、覆盖率新采集和模型收益实验。必要未知保留，不用删材料获得“通过”。
