# JTCC

将 Java 测试工程转换为供骨架 Agent 和片段 Agent 阅读的静态上下文材料。

输入工程源码、分析环境及片段目录，输出两种材料：默认阅读材料，以及按需查询的完整源码和静态事实。工具完成材料导出、查询与打包后结束，翻译和执行由外部流程负责。

## 环境准备

- Python 3.11、完整 JDK 17。
- 项目所需的本地依赖 JAR，按实际 classpath 顺序提供。

在源码包根目录安装工具依赖：

```powershell
python -m pip install --target tools/jtcc/prototypes/jtcc/.deps -r tools/jtcc/prototypes/jtcc/requirements.txt
python -m r06 --help
```

## 生成材料

新建 `input.json`，替换工程路径、JDK 路径、测试文件及依赖：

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

配置中的相对路径以配置文件所在目录为基准。`release` 和编码应符合实际工程；classpath 应包含完整依赖。输出目录必须是新目录。

默认采用工具的原生片段目录。已有目录可通过 `--external catalog.json` 接入，工具会核对源码身份、范围和完整性；当前支持完整成员正文、字段初始化等已有划分边界，不支持任意语句切分。已有冻结索引可用 `--index` 替代工程分析。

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

先读当前任务的 Markdown。片段正文包含 `Source`、`Required source context`、`Additional semantics`、`Gaps and lookup` 四部分。Agent 无需默认阅读大型索引。

在工具根目录查询一个已生成的片段：

```powershell
$fragment = Get-ChildItem context/primary/fragments/*.md | Select-Object -First 1
$primary = 'primary/fragments/' + $fragment.Name
python -m r06 read --output context --primary $primary --lookup source-file
python -m r06 read --output context --primary $primary --lookup contract --max-bytes 64000000
```

具体成员、事件、值来源和证据的查询入口已写在对应 Markdown 中。独立解压的上下文包可在设置工具的 `PYTHONPATH` 后直接查询，不需要原编译索引。

若正文标记 `MUST QUERY`，应先获取列出的必读材料。`WITH_GAPS` 表示仍有未知，查询到源码不代表运行效果已被证明。超限查询会明确报错，不静默截断。

## 验证与打包

工程分析产生的编译索引通常位于输出目录旁的 `context.work/compiler`：

```powershell
python -m r06 verify --index context.work/compiler --output context
python -m r06 package --index context.work/compiler --output context --archive context.zip
```

使用既有索引生成时，传入对应的原索引路径。独立验证需要索引及其声明的环境；日常查询只需要材料包和工具代码。

## 源码结构

| 位置 | 内容 |
|---|---|
| `r06/` | Python 控制入口、两层材料导出、已有上下文选择和查询 |
| `tools/jtcc/prototypes/` | 保留的环境识别、JavaParser、javac 及静态处理底座 |
| `docs/r06/` | 控制调用链与命令行、算法与材料结构、配置与片段接口三份说明 |
| `r06/tests/` | 现有黄金样例、兼容测试和负例 |
| `R06_DEVELOPMENT_STATE.md` | 冻结检查点、支持范围及已知限制 |

MVP 发布源码仅整理运行所需代码和说明。历史实验记录与大型实验产物不作为 GitHub 源码提交内容。

## MVP 支持范围

固定 DiffTest、Levenshtein 及已有 helper/fixture 夹具用于验收；初始化、动态调用和副作用仍可能保留静态未知。jmustache 的模块环境问题继续标记 `BLOCKED`，不纳入本次支持范围。

`MVP_READY` 仅表示上述支持范围内的材料生成、读取、查询与交付通过，不表示支持所有 Java 工程。真实模型翻译效果为 `NOT_RUN`。
