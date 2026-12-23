# 仓颉使用指南

仓颉端可以独立提取业务源码，也可以分析本地测试及其来源。只使用这些功能时，需要 Python 3.11+ 和仓颉 SDK 1.2.0，无需 JDK 或 Java 材料。下列命令从仓库根目录执行，以 Windows PowerShell 为例。

## 1. 配置环境

先加载本机 SDK 的环境脚本，再检查版本。路径按实际安装位置修改。

```powershell
. E:/cangjie/envsetup.ps1
python --version
E:/cangjie/bin/cjc.exe --version
```

SDK 的编译器和运行库需来自同一版本。工具会编译并运行自己的 AST 提取桥接程序，读取输入源码；它不会执行输入项目的测试。已有上下文包的普通查询不需要重新调用 SDK。

建议使用 ASCII 输出及临时目录。需要指定临时目录时，先创建目录，再在当前会话设置：

```powershell
New-Item -ItemType Directory -Force D:/jtcc-temp | Out-Null
$env:TMP = 'D:/jtcc-temp'
$env:TEMP = 'D:/jtcc-temp'
```

## 2. 提取业务源码

业务目录可以使用下面的最小结构。将已有工程放在仓库之外，或像示例一样放在独立的 `demo-cj` 目录；所有输出使用新目录。

```text
demo-cj/
├─ src/math.cj
└─ test/math_test.cj
```

`src/math.cj`：

```cangjie
package demo
public func add(left: Int64, right: Int64): Int64 {
    return left + right
}
```

```powershell
python -m cj_context index --project ./demo-cj --output run/cj-index --cjc E:/cangjie/bin/cjc.exe
```

默认扫描 `src/` 下的业务 `.cj` 文件，排除文件名以 `_test.cj` 结尾的文件。自定义布局可重复传入 `--file`，路径相对项目根；例如 `--file custom/math.cj`。业务提取不要求工程存在测试。

`run/cj-index/index.json` 是声明目录，包含真实成员 ID、所属类型、签名和来源。用它选择本次需要的业务入口：

```powershell
$index = Get-Content ./run/cj-index/index.json -Raw | ConvertFrom-Json
$index.members.PSObject.Properties.Value | Select-Object id, owner, signature, file
$entry = $index.members.PSObject.Properties.Value | Where-Object { $_.signature -eq 'add(Int64,Int64)' }
python -m cj_context context --index run/cj-index --output run/cj-business --task math-context --member $entry.id
```

`math-context` 是这份业务上下文的任务名称，可以自行命名。成员 ID 必须来自刚生成的目录。签名存在多个匹配时，先按所属类型和文件消歧，不能任取一项。

## 3. 阅读业务上下文

```text
run/cj-business/
├─ primary/skeleton.md     默认结构视图
├─ primary/fragment.md     默认业务源码及必要上下文
├─ lookup/index/           完整业务源码、声明和事实
├─ context-index.json      查询范围与缺口
└─ material-manifest.json  完整性清单
```

```powershell
python -m jtcc query --root run/cj-business
python -m jtcc query --root run/cj-business --member $entry.id
python -m jtcc query --root run/cj-business --member $entry.id --view facts
python -m jtcc query --root run/cj-business --file src/math.cj
```

结构视图供需要类型和声明信息的消费者阅读；业务视图提供默认源码上下文。第二层保留全文、引用和详细事实。同名引用只是候选，不代表已经证明类型、重载或运行分派。

## 4. 分析仓颉测试

将下面内容保存为 `demo-cj/test/math_test.cj`。它只用于展示提取和来源查询的输入，不在本流程中运行。

```cangjie
package demo
import std.unittest.*
import std.unittest.testmacro.*

@Test
class MathTest {
    @TestCase
    func adds(): Unit {
        @Assert(add(1, 2), 3)
    }
}
```

```powershell
python -m cj_native generate --project ./demo-cj --output run/cj-tests --tests test/math_test.cj --cjc E:/cangjie/bin/cjc.exe
python -m jtcc query --root run/cj-tests
```

从查询结果的 `tests` 列表取得本次测试 ID，再查询测试原文、断言和成员。

```powershell
$catalog = python -m jtcc query --root run/cj-tests | ConvertFrom-Json
$test = $catalog.tests | Where-Object { $_.name -eq 'adds' }
python -m jtcc query --root run/cj-tests --task $test.id --view source
python -m jtcc query --root run/cj-tests --task $test.id --view assertions
python -m jtcc query --root run/cj-tests --task $test.id --assertion A0
```

`A0` 是当前测试的第一条断言。查询保留两侧参数及其来源，不默认把其中一侧当作 Java 的 expected 或 actual。原生读取器还支持只查询某一个参数：

```powershell
python -m cj_native read --bundle run/cj-tests --test $test.id --assertion A0 --argument 0
```

第一层位于 `primary/tests/<ID>.md`，包含完整当前测试、必要业务源码、额外语义与未知。第二层的 `lookup/test-source` 保存原测试，`lookup/index` 保存业务声明，`lookup/tests` 保存调用、值来源和断言事实，`lookup/ast` 保存提取证据。

## 5. 需要共同详细协议时

普通源码查询可跳过这一节。需要让程序按共同 schema 读取详细事实时，安装依赖并导出到原包之外的新目录。

```powershell
python -m pip install jsonschema==4.25.1
python -m jtcc_detail export --language CANGJIE --input run/cj-tests --output run/cj-detail
python -m jtcc query --root run/cj-detail
```

详细包的 ID 以导出后的目录为准，不能将原生测试 ID 或原生 `A0` 直接当作详细包 ID。取得详细任务 ID 后，可以用 `--view assertions`、`--view values` 和 `--node` 查询。共同格式属于第二层，没有新增默认阅读层。

## 6. 常见问题和支持边界

成功退出码为 0，错误为 2。默认公共查询响应上限为 2 MB，超限时使用更具体的选择器，或显式调整 `--max-bytes`。

| 现象 | 处理方式 |
|---|---|
| SDK 或动态库不可用 | 加载当前 SDK 的环境脚本，核对版本与路径 |
| 临时路径不支持 | 设置已存在的 ASCII `TMP`、`TEMP` 目录 |
| 找不到业务文件 | 核对 `src/` 布局，或用 `--file` 显式指定 |
| 成员或测试有重名 | 从本次目录取得精确 ID，并核对文件、类型与签名 |
| 源码没有精确成员范围 | 保留完整文件回退和缺口，按文件查询 |
| 来源或调用无法确定 | 保留 UNKNOWN；不要按名字猜测绑定 |

目前保留有限直线赋值、局部变量、调用链、集合数量和下标等来源分析。完整编译器绑定、任意继承分派、fixture 效果和运行语义仍未全面支持。

将仓颉业务补充给 Java 翻译任务属于可选的跨语言映射流程，需要已有审核映射。纯仓颉使用无需配置该流程；需要时再读 [映射兼容说明](../cj_context/README.md)。已有 SDK 桥接、原生 CLI 和独立验证器继续保留。
