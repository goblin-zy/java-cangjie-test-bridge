package threeten4cj.time


/**
 * 表示一年中的两个半年（H1、H2）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Half}。仓颉无原生枚举，本类以
 * class 加静态常量模拟类型安全枚举，取值为 1-2（H1 为 1-6 月，H2 为 7-12 月）。实现
 * [TemporalAccessor]、[TemporalAdjuster]，可读写年中半年字段，并提供首末月、天数、
 * 按月份换算与循环加减等操作。
 */
public class Half <: ToString & TemporalAccessor & TemporalAdjuster {

    /** 上半年（1-6 月）。 */
    public static let H1: Half = Half("H1", 1)
    /** 下半年（7-12 月）。 */
    public static let H2: Half = Half("H2", 2)

    /** 全部取值，按数值顺序排列。 */
    public static let VALUES: Array<Half> = [H1, H2]

    // 名称与数值
    var halfName: String
    var halfValue: Int32

    init(name: String, value: Int32) {
        this.halfName = name
        this.halfValue = value
    }

    /**
     * 返回数值（1-2）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.halfValue
    }

    /**
     * 返回半年的起始月份。
     * @return 起始月份
     */
    public func startMonth(): Int32 {
        return (this.halfValue - 1) * 6 + 1
    }

    /**
     * 返回半年的结束月份。
     * @return 结束月份
     */
    public func endMonth(): Int32 {
        return this.halfValue * 6
    }

    /**
     * 返回加上指定半年数后的结果（按 2 循环）。
     * @param halves 半年数，可为负
     * @return 调整后的半年
     */
    public func plus(halves: Int64): Half {
        let amount = Int32(halves % 2)
        let idx = (this.halfValue - 1 + amount + 2) % 2
        return VALUES[Int64(idx)]
    }

    /**
     * 返回减去指定半年数后的结果（按 2 循环）。
     * @param halves 半年数
     * @return 调整后的半年
     */
    public func minus(halves: Int64): Half {
        return this.plus(-(halves % 2))
    }

    /**
     * 判断是否支持指定字段（仅年中半年）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == "HALF_OF_YEAR"
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 取值范围
     */
    public func range(field: TemporalField): ValueRange {
        return field.range()
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func get(field: TemporalField): Int32 {
        if (field.name() == "HALF_OF_YEAR") {
            return this.halfValue
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 返回指定字段的 64 位整数值。
     * @param field 字段
     * @return 字段值
     */
    public func getLong(field: TemporalField): Int64 {
        return Int64(this.get(field))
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
     * 调整目标时间对象（当前实现原样返回）。
     * @param temporal 待调整对象
     * @return 调整后的对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal
    }

    /**
     * 比较两个半年。
     * @param other 比较对象
     * @return 数值差值
     */
    public func compareTo(other: Half): Int32 {
        return this.halfValue - other.halfValue
    }

    /**
     * 判断两个半年是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Half): Bool {
        return this.halfValue == other.halfValue
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.halfValue)
    }

    /**
     * 返回名称文本（H1/H2）。
     * @return 名称
     */
    public func toString(): String {
        return this.halfName
    }

    /**
     * 按数值（1-2）返回对应常量。
     * @param half 数值
     * @return 对应的半年
     * @throws DateTimeException 当数值越界时
     */
    public static func of(half: Int32): Half {
        if (half < 1 || half > 2) {
            throw DateTimeException("Invalid value for Half: " + half.toString())
        }
        return VALUES[Int64(half - 1)]
    }

    /**
     * 按月份（1-12）返回所属半年。
     * @param month 月份
     * @return 对应的半年
     * @throws DateTimeException 当月份越界时
     */
    public static func ofMonth(month: Int32): Half {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for MonthOfYear (valid 1 - 12): " + month.toString())
        }
        return Half.of(if (month <= 6) { 1 } else { 2 })
    }

    /**
     * 从时间访问对象读取半年（可由 Month 或月份字段换算）。
     * @param temporal 时间访问对象
     * @return 对应的半年
     * @throws DateTimeException 当无法取得半年时
     */
    public static func from(temporal: TemporalAccessor): Half {
        let same = temporal as Half
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        let mo = temporal as Month
        match (mo) {
            case Some(m) => return Half.ofMonth(m.getValue())
            case None => ()
        }
        if (temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
            return Half.ofMonth(Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR)))
        }
        throw DateTimeException("Unable to obtain Half from TemporalAccessor")
    }

    /**
     * 返回显示名称。
     * @return 名称
     */
    public func getDisplayName(): String {
        return this.halfName
    }

    /**
     * 返回半年在指定闰年状态下的天数。
     * @param leapYear 是否为闰年
     * @return 天数
     */
    public func length(leapYear: Bool): Int32 {
        if (this.halfValue == 1) {
            return if (leapYear) { 182 } else { 181 }
        }
        return 184
    }

    /**
     * 返回半年的第一个月份。
     * @return 首月
     */
    public func firstMonth(): Month {
        return if (this.halfValue == 1) { Month.JANUARY } else { Month.JULY }
    }
}
