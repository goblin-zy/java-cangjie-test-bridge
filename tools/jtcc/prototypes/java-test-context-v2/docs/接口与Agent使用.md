# 接口与 Agent 使用

本文说明实际命令、文件格式和交付时机，供流程负责人及翻译 Agent 对接。底层算法见 [核心流程与函数](核心流程与函数.md)，不需要一次性把全部源码和索引内容填进提示词。

## 1. 构建：输入完整项目，任务范围单独指定

```powershell
python context_tool.py build --project 'D:/projects/account' --test-scope '**/AccountTest.java' --output 'D:/runs/account-index'
```

| 参数 | 要求和含义 |
| --- | --- |
| `--project` | 必需，本地完整 Java 项目目录；包含业务、测试、辅助源码及资源 |
| `--output` | 必需，尚不存在的新目录；与项目不能互相包含 |
| `--business-root` / `--test-root` / `--support-root` | 可重复，项目内相对目录；提供某角色参数时替换该角色的自动根目录 |
| `--resource-root` | 可重复，项目内相对目录；声明为资源的 `.java` 不参与源码解析 |
| `--test-scope` | 可重复，测试文件相对路径 glob；不改变其他源码的分析范围 |
| `--exclude` | 可重复，按项目相对路径排除材料；会记录排除情况 |
| `--classpath` | 可重复，仅接受已存在的本地 JAR；本轮复制并登记摘要，不下载依赖 |
| `--java` / `--javac` | 本地可执行文件位置，默认从 PATH 读取 |
| `--timeout` | 每个 Java 子进程的超时秒数，默认 300 |
| `--syntax-only` | 仍运行 JavaParser 提取结构及调用位置，不安装类型求解器；不宣称引用已绑定 |
| `--materials` / `--rules` / `--member-map` | 可选，其他部分已生成的本地 JSON，复制到本轮供 lookup 查询 |

非标准目录示例：

```powershell
python context_tool.py build --project 'D:/projects/custom' --business-root business --test-root tests --support-root support --resource-root fixtures --test-scope '**/AccountTest.java' --output 'D:/runs/custom-index'
```

只有普通平铺测试源码时可用 `--test-root '.'`。路径和运行选项集中在命令参数，不需要修改 Python/Java 源码，也没有额外配置文件必填项。

## 2. 构建输出：字段含义

| 文件 | 主要内容 | 使用时机 |
| --- | --- | --- |
| `source/` | 输入工程的原字节副本，保留相对目录 | 所有原文读取和复核 |
| `source_manifest.json` | `inventory` 路径/摘要/大小/角色/是否解析，`scope` 根目录与测试文件，`issues` 缺项，`origin` 原来源 | 构建后校验；Agent 需要了解项目组织或缺项时查看 |
| `project_schema.json` | 结构、身份、引用关系、角色、任务范围及分析边界 | 查询命令自动读取；通常不给 Agent 整份阅读 |
| `context_manifest.json` | `index_id`、schema 摘要、快照身份 | 每次打开索引自动校验 |
| `backend/job.json` | 实际交给解析程序的源码文件、根目录、JAR 和模式 | 排查分析入口是否正确 |
| `backend/semantic.json` | JavaParser 提取的结构、解析问题和 SymbolSolver 引用证据 | 排查具体绑定问题 |
| `backend/command-*.stderr.log` | 编译/运行本工具解析代码的诊断 | Java 子进程失败时 |
| `artifacts/*.json` | 可选规则、公共材料、成员映射原件副本 | lookup 或 Agent 直接查看 |
| `query_log.jsonl` | 操作、索引身份、请求和数量 | 回看 Agent 补查过程 |
| `FAILED.json` | 本轮构建错误；存在即拒绝查询 | 构建失败时 |

`source_manifest.json` 使用 `context-source-2.0`，主要索引使用 `java-test-context-2.1`。旧 0.1.1 索引不兼容，要从源码重建。

索引四张表都是以身份或路径为 key 的 JSON 对象：

- `files`：解析文件的包、import、来源角色和解析状态。
- `types`：类型位置、注解、父类型、已绑定父类或歧义。
- `members`：方法、构造器、字段和初始化块的位置、参数、注解、测试角色及签名；不重复保存完整方法体。
- `references`：调用者、表达式位置、解析状态、目标 key、候选、签名和派发边界。

显示名如 `study.translation.Account#withdraw(int)`；构造器使用 `study.translation.Account#<init>(int)`。显示名不唯一时，先 search，再使用返回的 key。源码位置是 UTF-16 码元，结束位置不含，行号从 1 开始。

## 3. 导出：选择整类或单条使用方式

推荐先执行：

```powershell
python context_tool.py suite --index 'D:/runs/account-index/project_schema.json' --target 'study.translation.AccountTest' --output 'D:/runs/AccountTest'
```

`suite` 输出：

| 文件 | 负责内容 | 何时给 Agent |
| --- | --- | --- |
| `tasks.json` | 所选测试及对应文件、共享文件、摘要、阅读入口 | 开始任务时确认范围；定位某条测试时 |
| `shared.json` | 类型头、字段、初始化、构造器、有效生命周期及其依赖 | 阅读任何逐条测试材料时一起提供 |
| `tests/<方法名>-<key前缀>.json` | 一条测试正文、其辅助方法正文、相关业务接口、资源和缺项 | 聚焦该条测试的理解或翻译时 |
| `agent_context.json` | 整类源码及依赖的精简阅读视图 | 整体翻译的默认初始输入 |
| `initial_context.json` | 整类完整位置、图和诊断证据 | 精简视图不足或需复核时 |
| `initial_context.md` | 精简内容的可读展示 | 人工阅读时 |

`tests/*.json` 中的 `shared_ref` 是相对**该测试 JSON 所在目录**的引用，例如 `../shared.json`；包含 SHA-256 和 `index_id`。`PROVIDED_BY_SHARED_CONTEXT` 表示原文已在该共享文件中交付，不能把空的 `content` 理解为此内容无关。

完整初始上下文延续 `initial-context-1.0`，新增 `scope` 区分 combined/shared/test；整类精简视图延续 `agent-context-1.0`。逐条上下文集合的协议是 `test-context-suite-2.0`。本版 CLI 查询只接受新的项目索引协议。

如果只需一个阅读包：

```powershell
python context_tool.py initial --index 'D:/runs/account-index/project_schema.json' --target 'study.translation.AccountTest' --profile whole --output 'D:/runs/account-whole'
python context_tool.py initial --index 'D:/runs/account-index/project_schema.json' --target 'study.translation.AccountTest#testSequence()' --profile fragment --output 'D:/runs/account-sequence'
```

`initial --profile fragment` 是单条测试的独立上下文，自己带所需共享材料，不依赖 suite 文件。其他 profile：`materials` 辅助公共材料分析，`skeleton` 提供结构与签名；它们不替其他团队生成公共材料或 Java 骨架。

预算参数 `--max-depth`、`--max-members`、`--max-chars` 默认 6、200、30000，均非负。`suite` 对每个独立阅读视图分别应用预算，不是全目录所有文件共用 30000 字符。`required_not_included`、`unresolved` 和 `boundaries` 必须继续交付。没有缺项也不等于语义完整，`semantic_completeness` 始终不宣称已建立。

## 4. 查询：按当前问题返回证据

以下命令中的 `--index` 都指向同一 `project_schema.json`：

| 命令 | 作用及关键参数 |
| --- | --- |
| `overview` | 范围、计数、缺项和能力边界 |
| `search --name 'Account#withdraw' --kind method` | 找到候选和 key；可按 type/constructor/field/initializer/file/resource/config 查询 |
| `read --id 'study.translation.Account#withdraw(int)'` | 获取业务方法原文；`--mode signature` 只读签名 |
| `references --id 'study.translation.AccountTest#testSequence()'` | 查看该测试的直接依赖；`--direction incoming` 查看指向成员的已绑定引用 |
| `resolve --reference <reference_key>` | 查看一条引用的真实表达式、绑定、候选及原因 |
| `resources --reference <reference_key> --target-type 'study.translation.AccountTest'` | 尝试按资源 API 和包锚点定位文件 |
| `file --path 'src/main/java/study/translation/Account.java' --start-line 1 --end-line 20` | 补查文件行；不提供行号则读整个文件 |
| `lookup --kind materials --query Account` | 查已登记的附加材料，其他 kind 为 rules/member_map |

`search`、`references` 支持 `--offset`、`--limit`，返回 `next_offset`。读取默认不截断源码，预算不够则返回缺项。完整 `file` 读取的预算按原始字节控制，成员读取和按行读取按字符控制；二进制文件返回 base64 并标明编码。

lookup 只适配顶层数组，或含 `items` / `rules` 数组的对象；其他模块的任意 JSON 不能自动假定适配。没有交付该材料返回 `NOT_PROVIDED`；结构不支持会报告错误，Agent 可直接查原文件并另行明确适配需求。

## 5. 交给当前 Agent 的提示词片段

下面只需要把路径替换成本轮实际入口。转换规则、公共材料、Java/仓颉骨架和真实仓颉业务源码继续按整体翻译任务提供，本模块不重新定义它们。

```text
当前任务：依据已有规则与实际仓颉业务代码，将指定 Java 测试类翻译为仓颉测试。

上下文工具：<工具目录>/context_tool.py
项目索引：<本轮索引目录>/project_schema.json
初始材料：<本轮suite目录>/agent_context.json
测试清单：<本轮suite目录>/tasks.json

先确认索引身份和任务范围，阅读 agent_context.json 开始整类翻译。
需要聚焦一条测试时，根据 tasks.json 读取对应 tests/*.json，并同时读取
shared_ref 指向的 shared.json，核对 index_id 和摘要。不能只读差异文件。

不确定某接口行为时，用 read 查询完整原文；不知道具体成员时先 search；
需要调用关系时用 references/resolve；需要资源或配置时用 resources/file。
分页结果有 next_offset 时按需继续。精简视图中的证据指针指向完整上下文。

保留辅助方法中的中间断言、生命周期和异常顺序。未解析或歧义状态不能
当作已确认事实，预算缺项不能忽略；补查后仍不确定时明确记录。

Java 静态绑定只说明 Java 声明，不自动证明其对应哪个仓颉接口。
写入仓颉调用前还要核对实际仓颉源码的包名、成员、参数和返回值。
```

不需要交付整个索引正文给模型，不需要额外接入 API 或服务。当前 Agent 运行本地命令、读取返回 JSON，并决定后续补查。

## 阶段定版新增接口

```powershell
python context_tool.py analyze --index 'D:/runs/account-index/project_schema.json' --id 'study.translation.AccountTest#testSequence()'
python context_tool.py analyze --index 'D:/runs/account-index/project_schema.json' --id 'study.translation.AccountTest#prepareSequence()' --include-source --max-chars 12000
python context_tool.py features --index 'D:/runs/account-index/project_schema.json'
```

project_schema 新增 internal_analysis，初始视图新增 test_structure。analyze 的源码顺序、控制区域与断言识别状态不等于实际执行轨迹；同名候选不算已识别框架断言。详细字段、分页和预算见 [内部分析接口](内部分析接口.md)，阶段边界见 [定版说明](阶段定版与预处理取消说明.md)。
