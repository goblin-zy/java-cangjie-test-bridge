# JTCC

JTCC 为骨架 Agent 和片段 Agent 提供 Java 测试工程的静态上下文材料。

提供工程源码、分析环境和片段目录后，JTCC 会生成默认阅读材料，并保留可按需查询的完整源码和静态事实。材料导出、查询和打包由工具完成，翻译与执行由外部流程负责。

## 环境准备

- Python 3.11、完整 JDK 17。
- 项目使用的本地依赖 JAR，按实际 classpath 顺序提供。

在源码包根目录安装工具依赖：

```powershell
python -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
python -m r06 --help
```

## 生成材料

新建 `input.json`，填写工程和 JDK 的路径、待分析的测试文件及依赖：

```json
{
  "project": "../example-java",
  "output": "context",
  "files": ["src/test/java/demo/ExampleTest.java"],
  "environment": {"javaHome": "C:/Program Files/Java/jdk-17"},
  "analysis": {
    "mode": "STATIC_ONLY",
    "release": 8,
    "source_encoding": "UTF-8",
    "classpath": [
      "tools/jtcc/prototypes/jtcc/vendor/test-libs/junit-4.11.jar",
      "tools/jtcc/prototypes/jtcc/vendor/test-libs/hamcrest-core-1.3.jar"
    ]
  }
}
```

```powershell
python -m r06 generate --config input.json
```

相对路径以配置文件所在目录为基准。请按工程实际情况填写 `release` 和编码，并在 classpath 中列出完整依赖。输出目录须为新目录。

工具默认生成原生片段目录。接入已有目录时使用 `--external catalog.json`，工具会核对源码身份、范围和完整性。目前支持完整成员正文、字段初始化等已有划分边界，任意语句切分尚未支持。若已有冻结索引，可通过 `--index` 直接生成材料。

## 阅读与查询

```text
context/
├─ primary/
│  ├─ skeleton/       # 声明结构、类型及成员角色
│  └─ fragments/      # 当前片段、支撑源码、额外语义、未知及查询入口
├─ lookup/
│  ├─ source/         # 完整原始源码
│  ├─ facts/          # 详细静态事实与证据
│  └─ tasks/          # 任务关系及缺口详情
├─ context-index.json # 程序使用的查询索引
└─ manifest.json      # 文件完整性清单
```

从当前任务的 Markdown 开始阅读。片段正文分为 `Source`、`Required source context`、`Additional semantics`、`Gaps and lookup` 四部分，Agent 可直接使用其中的查询入口，无需先读大型索引。

两个 Agent 的材料分工如下：

| 消费者 | 默认读取 | 按需补查 |
|---|---|---|
| 骨架 Agent | 当前测试文件对应的 `primary/skeleton/<fileId>.md`，包含声明结构、真实类型、泛型、注解及成员角色；正文和初始化表达式保留占位 | 完整测试源码、成员原文和相关静态事实 |
| 片段翻译 Agent | 当前源片段对应的 `primary/fragments/<fragmentId>.md`，包含完整当前片段、必要字段/helper/fixture 等支撑源码、额外语义、未知及查询入口 | 完整成员源码、片段契约、事件、值来源和证据 |

`context-index.json` 由调度程序或查询接口读取，用于定位当前文件、片段和资源。Agent 无需默认阅读整个索引或全部 `lookup/facts/`。片段 Agent 默认处理当前任务，完整测试文件保留为按需查询材料。

在工具根目录查询一个已生成的片段：

```powershell
$fragment = Get-ChildItem context/primary/fragments/*.md | Select-Object -First 1
$primary = 'primary/fragments/' + $fragment.Name
python -m r06 read --output context --primary $primary --lookup source-file
python -m r06 read --output context --primary $primary --lookup contract --max-bytes 64000000
```

对应 Markdown 还列出了成员、事件、值来源和证据的查询入口。单独解压上下文包后，将 `PYTHONPATH` 设为工具目录即可查询，无需原编译索引。

看到 `MUST QUERY` 时，先获取列出的必读材料。`WITH_GAPS` 表示仍有未知；取得源码后，其运行效果也可能尚未得到证明。查询超过大小限制时会报错，工具会保留完整内容，不静默截断。

## 与骨架和片段翻译流程对接

指定测试文件用于确定分析范围，完整工程和环境用于解析业务实现、继承成员及其他依赖。仅有一个测试文件时，JTCC 可能无法取得所需支撑源码。

源片段目录应先确定，骨架槽位沿用同一划分。外部翻译流程按以下顺序组织任务：

1. 向 JTCC 提供完整 Java 工程、分析环境、指定测试文件及原生或受限外部片段目录，生成两类默认视图和查询材料。
2. 骨架 Agent 读取当前文件的声明材料，生成目标骨架及槽位。
3. 外部流程维护“源测试文件、源片段 ID、目标槽位 ID、片段材料路径”的对应关系，再按当前槽位取得相应上下文。
4. 每次向片段 Agent 提供当前片段材料、目标槽位及所属类的必要骨架声明，包括已确定的目标字段名、方法签名和相关导入。
5. 外部流程将译文回填槽位，并负责后续翻译验证与执行。

JTCC 按源片段准备上下文，不读取目标骨架来猜测槽位，也不负责目标槽位生成和译文回填。片段材料选择应核对源文件身份、源码版本及片段范围，不能只按同名方法或槽位顺序匹配。接入外部目录时，工具会保留其 `consumerFragmentId`；目标槽位 ID 及其对应关系仍由外部流程维护。

所选测试文件中需要翻译的 helper、fixture、构造器和字段初始化，也应有明确的任务或槽位。`Required source context` 中的业务实现用于辅助理解，不自动成为当前翻译目标。目标侧的骨架和命名信息由外部流程提供，不属于 JTCC 新增的材料层。

当前 MVP 已验收材料导出、源片段目录接入及查询。“目标骨架槽位到源片段”的自动派发和译文回填尚未作为完整翻译链路验收。

## 验证与打包

工程分析产生的编译索引通常位于输出目录旁的 `context.work/compiler`：

```powershell
python -m r06 verify --index context.work/compiler --output context
python -m r06 package --index context.work/compiler --output context --archive context.zip
```

使用既有索引生成材料时，验证和打包也应传入该索引的路径。独立验证需要索引及其声明的环境，日常查询只需材料包和工具代码。

## 源码结构

| 位置 | 内容 |
|---|---|
| `r06/` | Python 控制入口、两层材料导出、已有上下文选择和查询 |
| `tools/jtcc/prototypes/` | 保留的环境识别、JavaParser、javac 及静态处理底座 |
| `docs/r06/` | 控制调用链与命令行、算法与材料结构、配置与片段接口三份说明 |
| `r06/tests/` | 现有黄金样例、兼容测试和负例 |
| `R06_DEVELOPMENT_STATE.md` | 冻结检查点、支持范围及已知限制 |

仓库保留运行代码和说明，历史实验记录与大型实验产物另行保存。

## MVP 支持范围

MVP 使用固定的 DiffTest、Levenshtein 和已有 helper/fixture 夹具验收。初始化、动态调用和副作用仍可能存在静态分析无法确定的情况。jmustache 的模块环境问题标记为 `BLOCKED`，未纳入本次支持范围。

`MVP_READY` 表示上述支持范围内的材料生成、读取、查询与交付已通过验收。其他 Java 工程仍需单独验证，真实模型翻译效果标记为 `NOT_RUN`。
