# Java 使用指南

本指南覆盖 Java 源码输入、材料生成、查询和两类 Agent 的交接。单独使用这些功能，只需 Python 3.11+ 和完整 JDK 17，无需安装仓颉 SDK，也无需阅读仓颉分析指南。下列命令从仓库根目录执行，以 Windows PowerShell 为例。

## 1. 准备环境与工程

先检查 Python 和 JDK。`javaHome` 应指向包含 `bin/java.exe`、`bin/javac.exe` 的 JDK 根目录。

```powershell
python --version
java -version
javac -version
```

工程可以使用 Maven、Gradle 的常规源码布局，也可以在请求中指定自定义根。工具扫描源码，不自动执行工程构建脚本。输出目录必须新建，并放在输入工程之外。

首次使用建议选择 `light`。下面的两个文件足以验证源码提取与交接；LIGHT 只识别 JUnit 的源码写法，示例不要求先安装 JUnit。完整分析需要工程实际依赖。

```text
仓库根目录/
├─ demo-java/
│  └─ src/
│     ├─ main/java/demo/Counter.java
│     └─ test/java/demo/CounterTest.java
└─ prepare.json
```

`Counter.java`：

```java
package demo;
public class Counter {
    public int add(int left, int right) { return left + right; }
}
```

`CounterTest.java`：

```java
package demo;
import org.junit.Test;
public class CounterTest {
    @Test public void add() {
        org.junit.Assert.assertEquals(3, new Counter().add(1, 2));
    }
}
```

## 2. 生成材料

将下面内容保存为仓库根目录的 `prepare.json`，修改 `javaHome` 为本机路径。`release` 是输入工程的 Java 语言级别，分析器本身仍使用 JDK 17。

```json
{
  "project": "./demo-java",
  "strategy": "light",
  "files": ["src/test/java/demo/CounterTest.java"],
  "analysis": {
    "javaHome": "C:/Program Files/Java/jdk-17",
    "release": 8,
    "encoding": "UTF-8"
  }
}
```

```powershell
python -m orchestrator.prepare_java --request prepare.json --output run/java
```

`project`、`javaHome` 和 `classpath` 路径相对请求文件解析；`files` 相对工程根解析。自定义根、编码覆盖和外部选测清单见 [Java 配置说明](general_java.md)。首次试用只需上面的字段。

```text
run/java/
├─ primary/tests/<ID>.md   默认材料：当前测试全文、必要支撑与未知
├─ lookup/source/...      按需查询的原始源码
├─ context-index.json     声明、位置与候选索引
├─ requests/<ID>.json     单测试装配请求
├─ preparation.json       任务列表和就绪状态
└─ source-manifest.json   文件完整性清单
```

总控读取 `preparation.json`，选择 `skeletonReady=true` 的任务。保留未知项的任务可以继续交付；`BLOCKED` 项需要先处理其 `reasonCodes`。Agent 默认阅读 Markdown，无需先读整个索引。

## 3. 查询当前测试和支撑源码

先从本次输出取得任务 ID。不要复用旧快照的 ID，也不要将方法名填进要求精确 ID 的位置。

```powershell
$prepared = Get-Content ./run/java/preparation.json -Raw | ConvertFrom-Json
$task = $prepared.tasks | Where-Object { $_.skeletonReady } | Select-Object -First 1
python -m jtcc query --root ./run/java --task $task.id --view source
python -m jtcc query --root ./run/java --task $task.id --view contract
python -m jtcc query --root ./run/java --task $task.id --view gaps
```

`source` 返回当前方法及支撑源码；`contract` 返回当前任务可查的源码与候选事实；`gaps` 返回重要未知和延后成员。对支撑列表中的具体成员使用 `--member`，完整文件使用 `--file`。默认最终响应上限为 2 MB，超限返回错误，不截断源码。

```powershell
python -m jtcc query --root ./run/java --task $task.id --file src/main/java/demo/Counter.java
```

LIGHT 的调用关系是语法候选，尚未证明断言参数角色、真实重载或运行效果。对它请求完整值来源、可信断言等内容会明确报不可用。

## 4. 交给骨架 Agent，再装配片段输入

第一次装配只提供 Java 材料，不要求目标业务工程或仓颉 SDK。

```powershell
$request = Join-Path ./run/java $task.request
python -m orchestrator.review_task --request $request --output run/skeleton
```

骨架 Agent 读取 `run/skeleton/inputs/skeleton-agent-input.md`，据此生成目标测试的声明结构和正文槽位。同一文件的测试可复用骨架材料。`run/skeleton/handoff-source.json` 记录当前源成员 ID 与位置。

外部骨架 Agent 需要返回目标骨架和 `slotMap.json`。下面仅示意槽位格式，不是已经完成的译文，也未执行编译或测试。

```cangjie
package demo_test
class CounterTest {
    func add(): Unit {
        /* FRAGMENT_BEGIN:TEST_1 */ @Fail("PENDING") /* FRAGMENT_END:TEST_1 */
    }
}
```

将该格式的实际骨架保存为仓库根目录的 `target-skeleton.cj`。LIGHT 示例中的映射可以这样构造；源身份直接取自交接文件，避免手填位置。

```powershell
$identity = Get-Content ./run/skeleton/handoff-source.json -Raw | ConvertFrom-Json
$map = @{
    source_member_id = $identity.id
    source_location = $identity.source_location
    source_members_file = 'members.json'
    status = 'mapped'
    fill_slot = 'body'
    target_class = 'CounterTest'
    target_member = 'add'
    target_signature = 'func add(): Unit'
    slot_id = 'TEST_1'
}
ConvertTo-Json -InputObject @($map) -Depth 20 | Set-Content ./slotMap.json -Encoding utf8
```

在仓库根目录保存 `fragment-request.json`。`task` 的值从 `$task.id` 复制，保持为 JSON 字符串。

```json
{
  "mode": "java_before",
  "java": "./run/java",
  "task": "替换为本次实际任务ID",
  "skeleton": "./target-skeleton.cj",
  "slotMap": "./slotMap.json"
}
```

```powershell
python -m orchestrator.review_task --request fragment-request.json --output run/fragment
```

片段 Agent 读取 `run/fragment/inputs/fragment-agent-input.md`。文件包含完整当前测试、必要支撑、额外语义与未知，以及经过校验的目标骨架和当前槽位。成员、位置、目标签名或槽位不一致时，本次装配会失败；已生成的 Java 材料仍保留。

工具先按 Java 源成员选择上下文，再校验目标槽位。外部总控负责调用 Agent、回填译文和运行编译测试。

## 5. 没有测试的业务工程

业务模式允许测试清单为空。将请求保存为 `business.json`，沿用前面的 `demo-java` 即可。

```json
{
  "project": "./demo-java",
  "mode": "business",
  "strategy": "light",
  "sourceRoots": [{"path": "src/main/java", "module": "core", "set": "main"}],
  "analysis": {"javaHome": "C:/Program Files/Java/jdk-17", "release": 8}
}
```

```powershell
python -m orchestrator.prepare_java --request business.json --output run/business
python -m jtcc query --root run/business --owner demo.Counter --module core
python -m jtcc query --root run/business --owner demo.Counter --module core --member "add(int,int)"
```

业务模式提供声明和原文，不生成虚假测试或槽位。出现同名类、同名方法时，通过模块、类名和签名消歧。

## 6. 完整分析和常见错误

| 策略 | 适用情况 |
|---|---|
| `source` | 只需要源码和声明目录 |
| `light` | 需要当前测试及有界支撑候选，适合首次接入 |
| `full` | 需要原完整静态事实；配置实际依赖和显式选测文件 |
| `auto` | 先生成轻量材料，再在预算内尝试一次完整增强 |

FULL 先用同一个 Python 安装依赖，再在 `analysis.classpath` 列出工程需要的 JAR。FULL 的公开 Java 材料位于输出的 `java/`，装配请求指向相应目录；按其输出继续操作。完整分析说明见 [Java 完整流程](../r06/README.md)。不填 `strategy` 会沿用 FULL，首次使用请显式填写 `light`。

```powershell
python -m pip install -r tools/jtcc/prototypes/jtcc/requirements.txt
```

成功退出码为 0；阻断或无效查询为 2。部分任务成功时，CLI 可以返回 0，仍需检查每个任务的状态。

| 现象 | 处理方式 |
|---|---|
| 输出目录已存在 | 换一个新目录，保留原结果 |
| JDK 不可用 | 检查 `javaHome` 和 `javac`，不要只安装 JRE |
| 文件缺失或根重叠 | 核对项目相对路径和 `sourceRoots` |
| BOM/编码冲突 | 核对工程编码，必要时配置文件级覆盖 |
| SOURCE/LIGHT 语义不可用 | 先查源码；需要可信事实时另跑 FULL |
| AUTO 超时 | 查看 `enhancement-log.json`；轻量材料可继续读取 |
| 清理状态为 `RETAINED` | 按日志检查占用路径，不将其当作清理成功 |

旧的 `source_context`、`r06` 和 `orchestrator.lookup` 静态入口继续可用；统一查询的完整参数见 [查询说明](unified_query.md)。
