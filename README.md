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

在工具根目录查询一个已生成的片段：

```powershell
$fragment = Get-ChildItem context/primary/fragments/*.md | Select-Object -First 1
$primary = 'primary/fragments/' + $fragment.Name
python -m r06 read --output context --primary $primary --lookup source-file
python -m r06 read --output context --primary $primary --lookup contract --max-bytes 64000000
```

对应 Markdown 还列出了成员、事件、值来源和证据的查询入口。单独解压上下文包后，将 `PYTHONPATH` 设为工具目录即可查询，无需原编译索引。

看到 `MUST QUERY` 时，先获取列出的必读材料。`WITH_GAPS` 表示仍有未知；取得源码后，其运行效果也可能尚未得到证明。查询超过大小限制时会报错，工具会保留完整内容，不静默截断。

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
