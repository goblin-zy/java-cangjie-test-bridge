<div align="center">
<h1>dd-plist</h1>
</div>

<p align="center">
<img alt="" src="https://img.shields.io/badge/release-v0.1.0-brightgreen" style="display: inline-block;" />
<img alt="" src="https://img.shields.io/badge/cjc-v1.1.0-brightgreen" style="display: inline-block;" />
<img alt="" src="https://img.shields.io/badge/cjcov-87.1%25-brightgreen" style="display: inline-block;" />
<img alt="" src="https://img.shields.io/badge/state-孵化-brightgreen" style="display: inline-block;" />
<img alt="" src="https://img.shields.io/badge/domain-HOS-brightgreen" style="display: inline-block;" />
<img alt="" src="https://img.shields.io/badge/points-%3F%2F100-brightgreen" style="display: inline-block;" />
</p>

- points 将由官方团队给出

## 介绍

`dd-plist` 是上游 [dd-plist](https://github.com/3breadt/dd-plist)（Java，Maven 坐标 `com.googlecode.plist:dd-plist`，MIT License，作者 Daniel Dreibrodt）的 Cangjie 移植版，仓颉实现的 Apple plist 解析 / 生成库，支持 XML、Binary、ASCII 三种格式。

适用于配置解析、iOS 应用包（IPA）元数据分析、跨端配置格式转换等场景。

### 项目特性

- 支持读取 / 写入 XML、Binary、ASCII 格式的 plist
- 支持 `parseAny` 自动识别格式（依据 BOM 与首字节特征）
- 支持 UTF-8 / UTF-16 / UTF-32（含 BOM 与无 BOM）
- 提供 NSObject 类型树：`NSString`、`NSNumber`、`NSData`、`NSDate`、`NSArray`、`NSDictionary`、`NSSet`、`NSNull`、`UID`
- 解析时记录 LocationInfo（行号 / 列号 / XPath / 对象 ID / 偏移），便于定位格式错误
- 零第三方依赖，仅使用仓颉标准库

### 支持格式

- Cocoa XML
- Cocoa Binary (v0)
- Cocoa / NeXTSTEP / GNUstep ASCII

### 项目计划

- 保持与仓颉编程语言版本演进同步（当前基线 1.1.0），跟进上游 dd-plist 的版本与接口变更
- 补齐 plist 边界与异常场景（损坏的 Binary 对象表、超深嵌套、畸形 ASCII 转义等）
- 持续提升单元测试覆盖率与文档完备度

## 项目架构

### 源码目录

```text
|---- dd-plist
|     |---- src
|     |     |---- plist.cj                      # 门面：顶层解析 / 写入函数
|     |     |---- ns_object_ext.cj              # NSObject 扩展方法
|     |     |---- lib_ns_types                  # plist 语义类型（对象树）
|     |     |---- lib_encoding                  # 字节流编码识别与解码
|     |     |---- lib_xml_parse                 # XML -> 对象树
|     |     |---- lib_xml_write                 # 对象树 -> XML
|     |     |---- lib_binary_parse              # Binary(v0) -> 对象树
|     |     |---- lib_binary_write              # 对象树 -> Binary(v0)
|     |     |---- lib_ascii_parse               # ASCII -> 对象树
|     |     |---- lib_ascii_write               # 对象树 -> ASCII
|     |     |---- test                          # 单元测试
|     |---- example
|     |     |---- src
|     |     |     |---- main.cj                 # 可运行功能示例
|     |     |---- cjpm.toml                     # 示例工程配置（以路径依赖引用根工程）
|     |---- doc
|     |     |---- design.md                     # 设计文档
|     |     |---- feature_api.md                # 特性接口文档
|     |---- test-files                          # 解析用例数据（含上游回归用例）
|     |---- cjpm.toml
|     |---- README.md
|     |---- README.OpenSource
|     |---- CHANGELOG.md
|     |---- LICENSE
```

### 接口说明

主要类和函数接口说明详见 [doc/feature_api.md](./doc/feature_api.md)，设计说明详见 [doc/design.md](./doc/design.md)。

| API | 说明 |
| :---: | :--- |
| `parseAny` | 自动识别输入格式（XML / Binary / ASCII）并解析为对象树。 |
| `parseXml` / `parseXmlString` | 解析 XML 格式 plist（字节流 / 文本）。 |
| `toXml` / `writeXmlFile` | 将对象树序列化为 XML 文本 / 写入文件。 |
| `parseBinary` / `parseBinaryFile` | 解析 Binary(v0) 格式 plist（字节流 / 文件）。 |
| `toBinary` / `writeBinaryFile` | 将对象树序列化为 Binary 字节流 / 写入文件。 |
| `parseAscii` / `parseAsciiFile` | 解析 ASCII 格式 plist（文本 / 文件）。 |
| `toAscii` / `toAsciiGnuStep` | 将对象树序列化为 Cocoa / GNUstep 风格 ASCII 文本。 |
| `writeAsciiFile` / `writeAsciiGnuStepFile` | 将对象树以 ASCII 格式写入文件。 |

## 使用说明

### 编译构建

本项目为 Cangjie 项目，使用 `cjpm` 构建与测试：

```shell
source <CANGJIE_HOME>/envsetup.sh
cjpm build
cjpm test
```

### Import 说明

- `dd_plist.*`：提供 `parseXml`、`toXml`、`parseBinary`、`toBinary`、`parseAscii`、`toAscii`、`parseAny` 等顶层函数
- `dd_plist.lib_ns_types.*`：提供 `NSDictionary`、`NSArray`、`NSString`、`NSNumber` 等类型

使用时通常两个都要 import。

### 快速开始

#### 读取

```cangjie
import std.fs.*
import dd_plist.*
import dd_plist.lib_ns_types.*

let dict = (parseXml(File.readFrom("Info.plist")) as NSDictionary).getOrThrow()
let name = (dict.objectForKey("Name") as NSString).getOrThrow().getContent()
```

也支持：

```cangjie
parseXmlString(text)
parseBinary(bytes)
parseBinaryFile(path)
parseAscii(text)
parseAsciiFile(path)
parseAny(data)
```

#### 写入

```cangjie
import dd_plist.*
import dd_plist.lib_ns_types.*

let root = NSDictionary()
root.put("Name", NSString("Peter"))

let xml = toXml(root)
let bin = toBinary(root)
let ascii = toAscii(root)
let gs = toAsciiGnuStep(root)
```

保存到文件：

```cangjie
writeXmlFile("out.xml", root)
writeBinaryFile("out.bin", root)
writeAsciiFile("out.txt", root)
writeAsciiGnuStepFile("out-gs.txt", root)
```

### 运行示例

示例工程位于 `example/`，以路径依赖方式引用根工程，可独立构建运行：

```shell
cd example
cjpm build
cjpm run
```

### 功能示例

示例代码见 [`example/src/main.cj`](./example/src/main.cj)，覆盖「解析 → 三种格式生成 → 自动识别往返 → 错误定位」完整链路：

```cangjie
package example

import dd_plist.*
import dd_plist.lib_ns_types.*

// ===== 示例：plist 解析 / 生成 / 自动识别 / 错误定位 =====

func get(d: NSDictionary, k: String): NSObject {
    match (d.objectForKey(k)) {
        case Some(v) => v
        case None => throw Exception("missing key: " + k)
    }
}

main(): Int64 {
    let sampleXml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>" +
        "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">" +
        "<plist version=\"1.0\"><dict>" +
        "<key>Name</key><string>Peter</string>" +
        "<key>Age</key><integer>30</integer>" +
        "<key>Tags</key><array><string>cangjie</string><string>plist</string></array>" +
        "</dict></plist>"

    // ① XML 文本 -> 对象树
    let root = (parseXmlString(sampleXml) as NSDictionary).getOrThrow()
    let name = (get(root, "Name") as NSString).getOrThrow().getContent()
    let age = (get(root, "Age") as NSNumber).getOrThrow().intValue()
    let tags = (get(root, "Tags") as NSArray).getOrThrow()
    println("① 解析 XML     : keys=" + root.count().toString() +
        ", Name=" + name +
        ", Age=" + age.toString() +
        ", Tags=" + tags.count().toString())

    // ② 对象树 -> XML 文本
    let xml = toXml(root)
    println("② 生成 XML     : " + xml.size.toString() + " 字符")

    // ③ 对象树 -> Binary 字节流
    let bin = toBinary(root)
    println("③ 生成 Binary  : " + bin.size.toString() + " 字节")

    // ④ 对象树 -> ASCII 文本
    let ascii = toAscii(root)
    println("④ 生成 ASCII   : " + ascii.size.toString() + " 字符")

    // ⑤ Binary 字节流 -> parseAny 自动识别 -> 对象树（往返一致性）
    let back = (parseAny(bin) as NSDictionary).getOrThrow()
    let roundTrip = (get(back, "Name") as NSString).getOrThrow().getContent() == name
    println("⑤ parseAny 往返: keys=" + back.count().toString() +
        ", Name 一致=" + roundTrip.toString())

    // ⑥ 格式错误时抛 PropertyListFormatException
    try {
        let _ = parseXmlString("<plist version=\"1.0\"><dict><key>broken</key>")
    } catch (e: PropertyListFormatException) {
        println("⑥ 错误定位     : " + e.message)
    }

    return 0
}
```

执行结果如下：

```shell
① 解析 XML     : keys=3, Name=Peter, Age=30, Tags=2
② 生成 XML     : 366 字符
③ 生成 Binary  : 95 字节
④ 生成 ASCII   : 69 字符
⑤ parseAny 往返: keys=3, Name 一致=true
⑥ 错误定位     : Expected an XML element
```

## 约束与限制

- 仓颉 SDK 版本：1.1.0
- 本项目不依赖任何第三方 Cangjie 库，根工程 `[dependencies]` 为空；`example/` 仅以路径依赖引用根工程本身
- 示例工程 `example/` 已验证：`cjpm build` 构建通过、`cjpm run` 输出与上文「执行结果」一致

### 平台支持

本项目实现仅使用仓颉标准库、不含平台相关代码，适用于仓颉 SDK 支持的各平台：HarmonyOS NEXT / Linux / Windows / macOS。

- 已知限制：`toXMLPropertyList()`、`toBinaryPropertyList()`、`toASCIIPropertyList()`、`toGnuStepASCIIPropertyList()` 由 `extend NSObject` 提供。按仓颉语言规则，扩展成员仅在其声明包内可见，且当前版本尚不支持 `public extend`，因此这 4 个实例方法只能在本库包内使用。外部调用请使用等价的顶层函数 `toXml` / `toBinary` / `toAscii` / `toAsciiGnuStep`

## 开源协议

本仓库是上游 [dd-plist](https://github.com/3breadt/dd-plist)（MIT License，`Copyright (C) 2016 Daniel Dreibrodt`）的 Cangjie 移植版。

- [LICENSE](./LICENSE) 为上游原始许可证文件，**逐字保留、未作任何修改**，上游版权声明与许可条款完整保留。
- 本次移植新增的代码沿用上游相同的许可条款（MIT License），移植方为 dd-plist Cangjie 移植项目贡献者。
- 上游软件名、版本号、许可文件位置、维护 Owner 与上游社区地址见 [README.OpenSource](./README.OpenSource)。

## 参与贡献

- 维护单位：南京大学
- Committer：Beyond_Butler / gcw_osctHP0P / Alice__
- 开源协议：[MIT License](./LICENSE)

欢迎给我们提交 PR，欢迎给我们提交 Issue，欢迎参与任何形式的贡献。
