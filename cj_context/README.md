# 仓颉业务上下文扩展

输入仓颉业务工程，提取入口成员、直接源码候选及语法事实，输出供 Agent 阅读和查询的两层材料。模块独立于 Java MVP，不执行项目代码，也不负责翻译或运行测试。

已实测环境：Python 3.11+、Windows、仓颉 SDK 1.2.0。仅使用 Python 标准库。原 Java CLI、D0—D7 和 C03 保持原样。当前能力是 **PARTIAL：语法上下文可用，类型及调用绑定未完成**。

## 使用

从工具源码根目录运行，或将该目录加入 `PYTHONPATH`。下面路径须替换为本机路径；输出必须是尚不存在的目录。

```powershell
python -m cj_context index --project D:/project/cangjie --output D:/run/cj-index --cjc E:/cangjie/bin/cjc.exe
```

默认分析 `src/**/*.cj`，排除 `*_test.cj`；用重复的 `--file src/example.cj` 指定范围。索引保留私有成员。`--dependency 文件` 和 `--c03 文件` 登记额外文件指纹，**不自动解析依赖或借此确认绑定**。工程配置、源字节、SDK、编译器和提取器均纳入快照。修改后重新建索引。SDK 读中文路径存在问题，适配器使用 ASCII 临时目录和原字节副本；若系统临时目录含非 ASCII 字符，先设置 TMP。

从索引声明表选择准确成员键（由总控持有，无需 Agent 阅读全量索引）：

```powershell
$idx = Get-Content D:/run/cj-index/index.json -Raw -Encoding UTF8 | ConvertFrom-Json
$idx.members.PSObject.Properties.Value | Select-Object id,owner,signature,file
python -m cj_context context --index D:/run/cj-index --output D:/run/cj-context --task TASK_ID --member EXACT_MEMBER_ID
```

接入 Java 任务时，加 `--mapping business-mapping.json --java-bundle Java材料目录`。映射必须包含 `javaTask`、`javaSnapshot`、`javaBindingId`、`javaElementKey`、`cangjieSnapshot`、`cangjieMember`、`confirmation: MANUAL_REVIEWED` 及参数适配说明。生成器校验 Java 可信调用、片段归属、源码哈希和两端快照；跨语言对应仍由人工审核，不能证明实现等价。它与总控的测试成员—骨架槽位表是两张不同的表。

## 两个消费者

```text
cj-context/
├── primary/
│   ├── fragment.md   # 仓颉业务入口原文、直接候选源码、额外说明和未知
│   └── skeleton.md   # 当前业务接口声明与所属类型，供骨架 Agent 补充查阅
├── context-index.json # 总控持有的任务、版本与查询范围
└── lookup/
    ├── business-mapping-evidence.json # 使用 Java 业务映射时保存
    └── index/        # 完整原始 .cj、详细事实和原始 AST；源码只存一份
```

**骨架 Agent** 继续接收外部提取器的目标测试骨架、成员表和槽位表；可加 `primary/skeleton.md` 了解当前业务接口。这里不生成测试骨架，也不改变槽位。

**片段 Agent** 接收当前完整 Java 测试片段及 Java 默认材料，再按该片段的业务映射补入 `primary/fragment.md`。业务上下文不能代替当前测试源码。总控仍按测试成员和骨架槽位派发任务，不按业务函数名猜槽位。

默认只提供一层直接语法候选，全部候选均标为未绑定；更深可达候选保留查询。默认材料可能保守多收。别名、宏、局部遮蔽、外部依赖和动态分派可能造成漏项，因此不能把候选目录称为完整调用图。

## 按需查询

从材料目录运行，下列操作均须使用正确任务标识；建议同时传入快照。

```powershell
python -m cj_context read --bundle . --task TASK_ID
python -m cj_context read --bundle . --task TASK_ID --member EXACT_MEMBER_ID
python -m cj_context read --bundle . --task TASK_ID --member EXACT_MEMBER_ID --view facts
python -m cj_context read --bundle . --task TASK_ID --member EXACT_MEMBER_ID --view references
python -m cj_context read --bundle . --task TASK_ID --member EXACT_MEMBER_ID --view evidence
python -m cj_context read --bundle . --task TASK_ID --file src/example.cj
```

首条返回任务契约及小型成员目录，其他命令返回完整成员、事实、候选引用、AST 或完整文件。`--view declaration` 返回全部声明信息。`--snapshot` 校验版本，`--max-bytes` 限制响应；过期、越任务、越成员、源篡改、歧义及超限退出码为 2，不静默截断。成员必须用准确键，唯一同名也不算绑定。

声明位置保存原字节半开区间。空单行函数体、以字符串字面量结束的字段等存在 SDK 坐标或词值边界问题时，明确报告缺口，默认提供完整文件，成员查询拒绝并提示改查文件。表达式事实用成员内 AST 节点路径定位，**没有独立表达式字节范围**；类型推断、完整初始化效果及运行结果均未证明。

## 验证

```powershell
python -m unittest cj_context.tests.test_context -v
python -m cj_context verify --bundle D:/run/cj-context --source D:/project/cangjie --expected reviewed-expected.json
```

独立预期表包含 `task`、`entry`、`required`、`ranges`，可加 `forbidden`、`mustContain`、`facts`、`references` 和 `gaps`。人工复核范围或完整源码字面量，不得用生产选择器生成预期答案。验证器能识别删 helper 或条件事实后重算哈希的漏项。缺 SDK 的集成测试显示跳过，不能视为验收通过。

复用来源：既有 `tools/project-materials/src/src/pmtool/cj_ast.py` 的 dump 解码与遍历思想，新增独立副本修复泛型 dump 标签；适配器沿用旧 `std.ast` 入口，并增加原始 Token 位置与私有成员导出。旧模块未修改。
