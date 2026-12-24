# threeten4cj - 仓颉语言适配

> **共建理念**：能写文档的写文档，能写代码的写代码，一起共建仓颉生态！

本项目是 [ThreeTen-Extra](https://github.com/ThreeTen/threeten-extra) 的仓颉语言适配版本，基于原库 **v1.10.0** 开发。

ThreeTen-Extra 为 Java SE 8 及更高版本内置的日期时间 API 提供了额外的日期时间类。本项目将该库——包括其历法系统与高精度时间尺度支持——移植到仓颉编程语言，使相同的能力在仓颉生态中可用。

## 📋 项目信息

- **原始库**：[ThreeTen-Extra](https://github.com/ThreeTen/threeten-extra) v1.10.0
- **适配版本**：包版本 **1.10.1**（基于上游 v1.10.0；自 1.10.1 起包版本与上游版本号不再相同）
- **维护状态**：🟢 积极维护中
- **适配人员**：时仓队
- **仓颉版本**：STS Cangjie **1.1.3**
- **开源协议**：BSD-3-Clause
- **更新日志**：[CHANGELOG.md](CHANGELOG.md)

## 为什么需要基础层

仓颉标准库（`std.time`）尚未提供 ThreeTen-Extra 所依赖的日期时间值类型（如 `LocalDate`、`Instant`、`Period`）以及 Temporal 字段/单位框架。为了实现忠实的适配，本项目先实现了一套自包含的日期时间基础层，再在其上构建 ThreeTen-Extra 的功能。

## 🚀 快速开始

### 安装

本库是 `cjpm` 静态库（`output-type = "static"`），**零第三方依赖**，不需要配置 `stdx` 等扩展库。

在项目的 `cjpm.toml` 中添加依赖，三种方式任选其一：

```toml
[dependencies]
# 方式一：中心仓（发布后可用）
threeten4cj = "1.10.1"

# 方式二：Git 依赖
threeten4cj = { git = "https://atomgit.com/jfyygtmff/threeten4cj.git", branch = "main" }

# 方式三：本地路径依赖
threeten4cj = { path = "../threeten4cj" }
```

然后构建：

```bash
cjpm build
```

### 基本使用

```cangjie
package demo

import threeten4cj.time.*

main(): Int64 {
    let q = YearQuarter.of(2026, Quarter.Q3)
    println("${q} -> ${q.plusQuarters(1)}")
    return 0
}
```

### 完整示例

见 [`examples/demo`](examples/demo)，一条 `cjpm run` 即可演示七类功能。

## 📱 运行示例

`examples/demo` 是一个独立可执行工程，通过相对路径依赖主库：

```bash
cd examples/demo
cjpm run
```

依次输出基础值类型、扩展日期类型、日期时间量、日期区间、非 ISO 历法、UTC/TAI 时间尺度与异常处理七段结果，最后以 `===== all done =====` 结束。

## 🔧 环境要求

### 支持的版本

| 组件 | 版本信息 | 状态 |
| --- | --- | --- |
| 仓颉语言 | STS Cangjie 1.1.3 | ✅ 已验证 |
| cjpm | 随 SDK 1.1.3 提供 | ✅ 已验证 |
| 第三方依赖 | 无 | ✅ 零依赖 |

### 平台兼容性

| 平台 | 支持状态 | 备注 |
| --- | --- | --- |
| Windows x86_64 (mingw32) | ✅ 已验证 | 本项目的开发与验证平台，对应 `[target.x86_64-w64-mingw32]` |
| Linux / macOS | ⚠️ 未验证 | 实现不使用平台专有 API，理论上可直接编译，但未实测 |

> 说明：本库基于 `cjpm` 构建，**不是** ohpm / 鸿蒙三方库，不提供 `oh-package.json5`。

## 📚 API 文档

> 💡 **使用说明**：API 使用方法与原库一致，行为对齐上游 ThreeTen-Extra v1.10.0；差异见 [已知限制](#-已知限制)。

全部能力位于 `threeten4cj.time` 包：

| 分类 | 内容 |
| --- | --- |
| 基础层值类型 | `LocalDate`、`LocalTime`、`LocalDateTime`、`Instant`、`TimeDuration`、`Period`、`YearMonth`、`MonthDay`、`OffsetTime`、`ZoneOffset`、`ZoneId`、`ZonedDateTime` |
| Temporal 框架 | `Temporal`、`TemporalAccessor`、`TemporalField`、`TemporalUnit`、`TemporalAmount`、`TemporalAdjuster`、`TemporalQuery`、`ChronoField`、`ChronoUnit`、`ValueRange`、`DateTimeFormatter` |
| 日期时间量 | `Days`、`Weeks`、`Months`、`Years`、`Hours`、`Minutes`、`Seconds`（`of`/`between`/`parse`/算术/互转） |
| 区间与范围 | `Interval`、`LocalDateRange`、`PeriodDuration`（另含仓颉侧新增的 `LocalDateTimeRange`、`LocalTimeRange`） |
| 扩展日期类型 | `YearQuarter`、`YearWeek`、`YearHalf`、`HourMinute`、`OffsetDate` |
| 枚举 | `AmPm`、`Quarter`、`Half`、`DayOfWeek`、`Month` |
| 工具类与字段值类型 | `Temporals`、`TemporalFields`、`PackedFields`、`AmountFormats`、`MutableClock`、`DayOfMonth`、`DayOfYear` |
| 历法系统 | ISO、科普特、埃塞俄比亚、儒略、英国切换、Discordian、国际固定、Pax、Symmetry 010、Symmetry 454、会计历——每种均含纪年、日期与年代 |
| 时间尺度 | `UtcRules`、`SystemUtcRules`、`UtcInstant`、`TaiInstant`、`TimeSource`、`SystemTimeSource` |

规模：**101 个类 / 10 个接口**，主源码约 **2.14 万行**，配套 **682 个单元测试**，
库代码行覆盖率 **70.7%**。

### 支持状态说明

- ✅ **完全支持**：功能完整，与原库行为一致
- ⚠️ **部分支持**：核心功能可用，但有限制（详见「已知限制」）
- ❌ **暂不支持**：当前版本不支持，见「待实现功能」

## 💡 使用示例

### 基础用法

```cangjie
package demo

import threeten4cj.time.*

main(): Int64 {
    // 扩展日期类型：季度
    let q = YearQuarter.of(2026, Quarter.Q3)
    println("quarter   = ${q} -> ${q.plusQuarters(1)}")

    // 日期时间量：两个日期相差多少天
    let days = Days.between(LocalDate.of(2026, 1, 1), LocalDate.of(2026, 10, 7))
    println("days      = ${days.getAmount()}")

    // 日期区间：重叠与交集
    let r1 = LocalDateRange.of(LocalDate.of(2026, 9, 1), LocalDate.of(2026, 9, 30))
    let r2 = LocalDateRange.of(LocalDate.of(2026, 9, 20), LocalDate.of(2026, 10, 10))
    println("overlaps  = ${r1.overlaps(r2)}")
    println("intersect = ${r1.intersection(r2)}")
    return 0
}
```

### 高级用法

```cangjie
package demo

import threeten4cj.time.*

main(): Int64 {
    // 1. 非 ISO 历法：科普特历与公历互转（1743 是科普特闰年，第 13 月有 6 天）
    let coptic = CopticDate.of(1743, 13, 6)
    println("coptic    = ${coptic}")
    println("iso       = ${LocalDate.ofEpochDay(coptic.toEpochDay())}")

    // 2. UTC / TAI 高精度时间尺度与闰秒
    println("utc       = ${UtcInstant.ofModifiedJulianDay(40587, 0)}")
    println("tai       = ${TaiInstant.ofTaiSeconds(100, 0)}")

    // 3. 异常体系：非法日期会抛出语义明确的异常
    try {
        let _ = LocalDate.of(2023, 2, 29)
    } catch (e: DateTimeException) {
        println("exception = ${e.message}")
    }
    return 0
}
```

## ⚠️ 已知限制

本适配尽量对齐上游行为。以下差异均已核实并如实列出。

### 当前版本限制

- **时区规则为简化实现**：不内置时区数据库，`ZoneRules` 固定按 UTC 计算偏移，不支持夏令时；`ZoneId.of` 对区域形式标识（如 `America/New_York`）不做有效性校验，偏移形式（如 `+08:00`）仍会校验。需要真实时区或夏令时支持的场景暂不适用。
- **`DateTimeFormatter` 的能力范围**：格式化支持通用模式字母与字面量；解析目前仅支持 ISO 本地日期、本地时间、本地日期时间三类模式，并严格校验分隔符与尾部字符。
- **`parse(text, formatter)` 重载**：文本会先交由传入的 `formatter` 解析，再从其字段构造结果（与上游一致）。但本库的 `DateTimeFormatter` 尚不能表达「季度」「半年」「基于周的年份/周」等扩展字段，因此 `YearQuarter` / `YearHalf` / `YearWeek` 的该重载目前只在 `formatter` 能解析出所需字段时才成功。
- **不同历法之间的月数、年数运算不保证结果**（上游对不同年表间的此类运算直接抛异常）；天、周单位基于纪元日换算，结果可靠。
- **`MutableClock`** 仅支持时间尺度的加减与设置，不支持按月等日期单位调整。
- **依赖 `TextStyle`、`Locale` 的本地化显示名称**（如月份、星期的本地全称）未移植，相关字段以数值或英文缩写表示。
- **未提供 `Clock` 抽象**，因此上游基于 `Clock` 的 `now(Clock)` 系列重载不可用；无参 `now()` 与 `now(ZoneId)` 均已提供。
- **各历法 `Chronology` 未提供 `resolveDate(Map, ResolverStyle)`**（仓颉侧无 `ResolverStyle` 等价类型）；`date(Era,…)`、`date(TemporalAccessor)`、`dateNow(ZoneId)` 等默认方法已补齐。
- **历法纪元常量命名与上游略有差异**：儒略历 `BC/AD` 为 `BCE/CE`，科普特历 `BEFORE_AM` 为 `BAM`，埃塞俄比亚历 `BEFORE_INCARNATION/INCARNATION` 为 `BAM/AM`（取值 0/1 一致）。
- **Symmetry 010 / Symmetry 454 历法的闰年规则**采用向下取整模运算，以保证负数纪年年份下的自洽性；正数年份的结果与上游库完全一致。
- **`java.math.BigDecimal` 以 `Float64` 表示**；需要精确十进制运算的调用方请注意精度差异。
- **本适配中没有独立的 `Year` 类型**，基础层提供了 `YearMonth` 与 `MonthDay`。
- **`LocalDateTimeRange` 与 `LocalTimeRange` 为新增的支撑类型**，不对应上游 ThreeTen-Extra 根包中的类。

### 破坏性变更（升级须知）

- **时长类型 `Duration` 改名为 `TimeDuration`**：仓颉标准库 `std.core` 已占用 `Duration` 一名，通配符导入与单类型导入均无法消除歧义，下游无法以原名使用。迁移方式：把代码中本库的时长类型 `Duration` 统一替换为 `TimeDuration`，方法与字段保持不变。
- **`TemporalUnit.getDuration()` 的返回类型**由以纳秒计的 `Int64` 改为 `TimeDuration`，与上游返回时长对象的语义一致。

### 待实现功能

- [ ] 完整时区数据库与夏令时支持（等待仓颉生态的时区数据设施）
- [ ] `Clock` 抽象与 `now(Clock)` 系列重载
- [ ] `java.time.temporal` 的 `TemporalQueries`、`TemporalAdjusters`、`IsoFields`
- [ ] `resolveDate(Map, ResolverStyle)` 与 `ResolverStyle` 等价类型
- [ ] `java.util.concurrent.TimeUnit`、Java 9 Stream API 相关接口
- [ ] `DateTimeFormatter` 的季度 / 半年 / 基于周的年份等扩展模式字母

## 🔧 开发与贡献

### 本地开发

```bash
# 克隆仓库
git clone https://atomgit.com/jfyygtmff/threeten4cj.git
cd threeten4cj

# 构建
cjpm build

# 运行全部单元测试
cjpm test

# 运行示例
cd examples/demo && cjpm run
```

### 测试

测试使用仓颉原生 unittest 框架（`@Test` + `@Expect`）。

当前共 **18 个测试文件、682 个用例，全部通过**；库代码（`src/time/*.cj`）行覆盖率 **70.7%**
（5,450 / 7,707），68 个文件**无一为 0% 覆盖**。测试的期望值均以 JDK 17 与上游
ThreeTen-Extra 的实跑输出为基准。

📊 **完整覆盖率报告（含逐文件明细与复现步骤）见 [`docs/coverage/`](docs/coverage/)。**

```bash
cjpm test                # 运行全部单元测试
cjpm test --coverage     # 带覆盖率插桩运行（报告可用 cjcov 生成）
```

> 📌 按 `cjpm` 规范，测试文件以 `_test.cj` 结尾并位于 `src/` 目录下；`cjpm test` 会在 `src` 包源码目录中发现并执行它们。因此本仓库**没有**独立的 `test/` 目录。

### 贡献指南

我们欢迎所有形式的贡献！

- **🐛 报告 Bug**：[提交 Issue](https://atomgit.com/jfyygtmff/threeten4cj/issues)
- **💡 功能建议**：[功能请求](https://atomgit.com/jfyygtmff/threeten4cj/issues)
- **📝 完善文档**：改进 README、添加示例、翻译文档
- **🔧 代码贡献**：修复 Bug、实现新功能、优化性能
- **🧪 测试验证**：补充测试用例、提供更多平台的验证结果

> 💡 **记住**：能写文档的写文档，能写代码的写代码，一起共建生态！

### 开发者

- **主要维护者**：时仓队（[@jfyygtmff](https://atomgit.com/jfyygtmff)）

## 📋 更新日志

### v1.10.1 (2026-10-06)

- ✅ 修复 `cjpm bundle` 的 MANDATORY 级检查问题，打包通过
- ✅ 修复 Discordian / Symmetry010 / InternationalFixed 三个历法的对齐周字段
- ✅ 补齐 `ALIGNED_WEEK_OF_MONTH` 在 Discordian / Pax / 尼罗河系历法下的取值范围
- ✅ 修复 `TimeDuration.parse` 对 `"P1DT"` 的宽松接受
- ✅ 单元测试由 285 个扩充到 **682 个**，库代码行覆盖率由 36.1% 提升到 **70.7%**，无 0% 覆盖文件

### v1.10.0 (2026-09-25)

- ✅ 完成 ThreeTen-Extra v1.10.0 的仓颉语言全量适配
- ✅ 自建 `cj.time` 基础层（值类型 + Temporal 框架 + 异常体系）
- ✅ 11 种历法系统与 UTC/TAI 高精度时间尺度

详见 [CHANGELOG.md](CHANGELOG.md)。

## 📄 开源协议

本项目基于 [BSD 3-Clause License](LICENSE) 开源，与上游 ThreeTen-Extra 项目相同。详见 [LICENSE](LICENSE) 与 [README.OpenSource](README.OpenSource)。

上游：Copyright (c) 2007-present, Stephen Colebourne & Michael Nascimento Santos.

## 📸 效果展示

### 运行示例

```text
===== 1. 基础值类型 =====
date = 2026-09-26, time = 14:30
next day = 2026-09-27
===== 2. 扩展日期类型 =====
quarter = 2026-Q3, +1 = 2026-Q4
week = 2026-W39
half = 2026-H2
===== 3. 日期时间量 =====
days = 279
parsed P5D = 5
===== 4. 日期区间 =====
r1 = 2026-09-01/2026-09-30
overlaps = true
intersection = 2026-09-20/2026-09-30
===== 5. 非 ISO 历法 =====
chronology = Coptic
coptic = Coptic AM 1743-13-06 -> iso = 2027-09-11
era = AM
===== 6. UTC/TAI 时间尺度 =====
utc = 1970-01-01T00:00:00Z
tai = 100.000000000s(TAI)
===== 7. 异常信息 =====
exception = Exception: invalid date value
exception2 = Exception: unsupported field
===== all done =====
```

### 运行视频

> 🎥 **演示视频（3 分 19 秒）**：<https://atomgit.com/jfyygtmff/threeten4cj/blob/main/videos/threeten4cj%E6%BC%94%E7%A4%BA%E8%A7%86%E9%A2%91.mp4>
>
> 内容依次为：`cjpm build` 构建 → `cjpm test` 682 项测试全部通过 → `examples/demo` 七段核心功能演示 → `cjpm bundle` 打包。
>
> 视频文件同时保存在仓库的 [`videos/`](videos/) 目录下。

## 🙋‍♀️ 常见问题

### Q: 为什么时长类型叫 `TimeDuration` 而不是 `Duration`？

A: 仓颉标准库 `std.core` 已经占用了 `Duration` 这个名字。无论是通配符导入还是单类型导入，都无法消除两者之间的歧义，下游无法以原名使用，因此改名为 `TimeDuration`。方法与字段与上游 `Duration` 保持一致。

### Q: 支持哪些时区？能做夏令时换算吗？

A: 目前不支持。时区规则是简化实现，`ZoneRules` 固定按 UTC 计算偏移，也不内置时区数据库。需要真实时区或夏令时的场景暂不适用。`now()` 系列已按系统本地时区取值。

### Q: 可以直接用在鸿蒙 / ohpm 工程里吗？

A: 本库是 `cjpm` 静态库，不是 ohpm 三方库，不提供 `oh-package.json5`。可编译到 `x86_64-w64-mingw32`；其他平台理论可行但未实测。

### Q: 遇到编译错误怎么办？

A: 请先确认使用 STS Cangjie 1.1.3（`cjc-version = "1.1.3"`）。本库零第三方依赖，不需要配置 `stdx`。若使用了 `Duration`，请改为 `TimeDuration`（见「破坏性变更」）。

### Q: 某个功能在仓颉语言上不工作？

A: 请先查看「已知限制」。如果确实属于未适配范围，欢迎提交 Issue 或 PR。

---

## 📞 联系我们

- 🐛 **问题反馈**：[AtomGit Issues](https://atomgit.com/jfyygtmff/threeten4cj/issues)
- 📧 **邮件联系**：见仓库提交材料

**一起建设仓颉生态！** 🚀
