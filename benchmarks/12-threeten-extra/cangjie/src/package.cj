package threeten4cj

/**
 * threeten4cj — ThreeTen-Extra v1.10.0 的仓颉语言全量适配库
 * 许可证：BSD-3-Clause
 *
 * 全部能力位于 threeten4cj.time 包，包括：
 * - 自包含的日期时间基础层（cj.time 值类型与 Temporal 框架）
 * - 日期时间量（Days/Weeks/Months/Years/Hours/Minutes/Seconds）
 * - 区间类型（Interval/LocalDateRange/PeriodDuration 等）
 * - 扩展日期类型（YearQuarter/YearWeek/YearHalf 等）
 * - 11 种历法系统
 * - UTC/TAI 高精度时间尺度与闰秒处理
 */
public class Threeten4cj {

    /**
     * 返回本库（threeten4cj）的包版本号。
     *
     * 注意这是本适配库自身的发布版本，与所适配的上游 ThreeTen-Extra 版本
     * （v1.10.0）是两个不同的概念；1.10.1 起两者不再相同。
     * @return 版本字符串
     */
    public static func version(): String {
        return "1.10.1"
    }
}
