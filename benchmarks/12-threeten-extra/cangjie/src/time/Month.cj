package threeten4cj.time

/**
 * 表示一年中的十二个月份，一月为 1、十二月为 12。
 *
 * 对应 Java {@code java.time.Month}。仓颉无原生枚举，本类以 class 加静态常量模拟类型
 * 安全枚举。实现 [TemporalAccessor]、[TemporalAdjuster]，可读写 [ChronoField.MONTH_OF_YEAR]
 * 字段，并提供月份天数（含闰年）、季度首月、按 12 循环加减与数值/名称换算等操作。
 */
public class Month <: ToString & TemporalAccessor & TemporalAdjuster {

    /** 一月（数值 1，31 天）。 */
    public static let JANUARY: Month = Month("JANUARY", 1, 31)
    /** 二月（数值 2，平年 28 天）。 */
    public static let FEBRUARY: Month = Month("FEBRUARY", 2, 28)
    /** 三月（数值 3，31 天）。 */
    public static let MARCH: Month = Month("MARCH", 3, 31)
    /** 四月（数值 4，30 天）。 */
    public static let APRIL: Month = Month("APRIL", 4, 30)
    /** 五月（数值 5，31 天）。 */
    public static let MAY: Month = Month("MAY", 5, 31)
    /** 六月（数值 6，30 天）。 */
    public static let JUNE: Month = Month("JUNE", 6, 30)
    /** 七月（数值 7，31 天）。 */
    public static let JULY: Month = Month("JULY", 7, 31)
    /** 八月（数值 8，31 天）。 */
    public static let AUGUST: Month = Month("AUGUST", 8, 31)
    /** 九月（数值 9，30 天）。 */
    public static let SEPTEMBER: Month = Month("SEPTEMBER", 9, 30)
    /** 十月（数值 10，31 天）。 */
    public static let OCTOBER: Month = Month("OCTOBER", 10, 31)
    /** 十一月（数值 11，30 天）。 */
    public static let NOVEMBER: Month = Month("NOVEMBER", 11, 30)
    /** 十二月（数值 12，31 天）。 */
    public static let DECEMBER: Month = Month("DECEMBER", 12, 31)

    /** 全部取值，按一月到十二月顺序排列。 */
    public static let VALUES: Array<Month> = [JANUARY, FEBRUARY, MARCH, APRIL, MAY, JUNE, JULY, AUGUST, SEPTEMBER, OCTOBER, NOVEMBER, DECEMBER]

    // 名称、数值与平年天数
    var monthName: String
    var monthValue: Int32
    var monthLength: Int32

    init(name: String, value: Int32, length: Int32) {
        this.monthName = name
        this.monthValue = value
        this.monthLength = length
    }

    /**
     * 返回数值（1-12）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.monthValue
    }

    /**
     * 返回显示名称。
     * @return 名称
     */
    public func getDisplayName(): String {
        return this.monthName
    }

    /**
     * 返回月份在指定闰年状态下的天数（二月闰年为 29）。
     * @param leapYear 是否为闰年
     * @return 天数
     */
    public func length(leapYear: Bool): Int32 {
        if (this.monthValue == 2 && leapYear) {
            return 29
        }
        return this.monthLength
    }

    /**
     * 返回月份的最小天数（二月为 28）。
     * @return 天数
     */
    public func minLength(): Int32 {
        if (this.monthValue == 2) {
            return 28
        }
        return this.monthLength
    }

    /**
     * 返回月份的最大天数（二月为 29）。
     * @return 天数
     */
    public func maxLength(): Int32 {
        if (this.monthValue == 2) {
            return 29
        }
        return this.monthLength
    }

    /**
     * 返回本月份所在季度的第一个月份。
     * @return 季度首月
     */
    public func firstMonthOfQuarter(): Month {
        let idx = ((this.monthValue - 1) / 3) * 3
        return VALUES[Int64(idx)]
    }

    /**
     * 返回加上指定月数后的月份（按 12 循环）。
     * @param months 月数，可为负
     * @return 调整后的月份
     */
    public func plus(months: Int64): Month {
        let amount = Int32(months % 12)
        let idx = (this.monthValue - 1 + amount + 12) % 12
        return VALUES[Int64(idx)]
    }

    /**
     * 返回减去指定月数后的月份（按 12 循环）。
     * @param months 月数
     * @return 调整后的月份
     */
    public func minus(months: Int64): Month {
        return this.plus(-(months % 12))
    }

    /**
     * 判断是否支持指定字段（仅年中月份）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return true
        }
        return false
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 取值范围
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func range(field: TemporalField): ValueRange {
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return field.range()
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func get(field: TemporalField): Int32 {
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return this.monthValue
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 返回指定字段的 64 位整数值。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func getLong(field: TemporalField): Int64 {
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return Int64(this.monthValue)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 按指定查询对象查询。
     * @param query 查询对象
     * @return 查询结果
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将目标时间对象的月份字段调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.MONTH_OF_YEAR, Int64(this.monthValue))
    }

    /**
     * 返回名称文本。
     * @return 名称
     */
    public func toString(): String {
        return this.monthName
    }

    /**
     * 按数值（1-12）返回对应常量。
     * @param month 数值
     * @return 对应的月份
     * @throws DateTimeException 当数值越界时
     */
    public static func of(month: Int32): Month {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for Month: " + month.toString())
        }
        return VALUES[Int64(month - 1)]
    }
}
