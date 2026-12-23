# 仓颉独立测试上下文

首次操作请读[仓颉使用指南](../docs/cangjie_usage.md)，可直接完成业务提取、测试发现和来源查询，无需阅读Java说明。仓颉独立分析及既有接口继续保留，统一查询见[公共入口](../docs/unified_query.md)。原件7/22、扩展24/35/101属于历史验收范围；历史日志见[归档说明](../docs/legacy_migration.md)。

只输入仓颉业务源码、明确选择的原生测试文件及 SDK1.2.0。generate 不读取 Java 事实、跨语言注册表、断言配对、覆盖率或旧 AST。沿用两层材料，静态工具不执行项目测试。需 Python3.11+，建议新的 ASCII 输出目录。

```powershell
python -m cj_native generate --project D:/project --output D:/native-context --tests test/example.cj --cjc E:/cangjie/bin/cjc.exe
python -m cj_native list --bundle D:/native-context
python -m cj_native read --bundle D:/native-context --test 精确测试ID --view source
python -m cj_native read --bundle D:/native-context --test 精确测试ID --assertion A2 --argument 0
python -m cj_native read --bundle D:/native-context --test 精确测试ID --call C0
python -m cj_native read --bundle D:/native-context --test 精确测试ID --member 成员ID
python -m cj_native verify --bundle D:/native-context --project D:/project --expected reviewed-expected.json
```

list 提供真实 ID；名称唯一时可用方法名，重名必须用 ID。断言参数从0编号，A0 是第一条断言；保留两侧，不假设实际值固定在右侧。read 的 --max-bytes 检查包含末尾换行的完整UTF-8响应，超限拒绝。verify 的预期是独立人工审核的用例数、断言数、来源链和下标要求，属于验收输入，不参与 generate 选材。

第一层 `primary/tests/测试ID.md` 包含一次完整当前方法、业务依赖源码、必要语义、未知及查询。第二层 `lookup/index` 保存一次业务源码/原始事实，`lookup/test-source` 保存原测试，`lookup/ast` 保存本次SDK原始证据，`lookup/tests` 保存各测试的调用、值图和断言。context-index 是机器目录，Agent无需默认阅读。

源码身份由文件、源哈希和声明范围构成；同名类和相同正文不会合并。支持直线单次局部赋值、数组/ArrayList构造、数量、任意保留的下标、get/Option unwrap、类型谓词及可确定候选的业务调用链。未实现编译器可信绑定、通用重载/继承分派、完整fixture和副作用证明；未知和歧义显式保留。第二层保留保守候选闭包；最新第一层展示直接声明及必要支撑，历史展示规则见归档中的docs/night。不按覆盖率删除源码。

`orchestrator.compare_native` 是外部、可选的双端比较入口；独立工具不导入它。比较需要已审核API源码哈希、测试/断言一一对应表和Java事实，只报告来源结构及明确适配，不证明完整等价。

```powershell
python -m orchestrator.compare_native --java D:/java-material --native D:/translated-native --review reviewed-comparison.json --output D:/comparison.json
python -m unittest cj_native.tests.test_native -v
```

原diff01四文件仍为4/19，源码派生回归7/22单列。此前缺失的原件现已取得，包含parseUnifiedDiff_02，已SDK新验7/22，不与派生夹具混算。上述计数属于历史验收，原评估在外部归档的docs/native和docs/night中；当前能力见仓颉指南和开发状态文件。
