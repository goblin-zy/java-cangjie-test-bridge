package threeten4cj.time


/**
 * 表示一年中的四个季度（Q1-Q4）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Quarter}。仓颉无原生枚举，本类以
 * class 加静态常量模拟类型安全枚举，取值为 1-4。实现 [TemporalAccessor]、[TemporalAdjuster]，
 * 可读写年中季度字段，并提供季度首末月、季度天数、按月份换算与循环加减等操作。
 */
public class Quarter <: ToString & TemporalAccessor & TemporalAdjuster {

    /** 第一季度（1-3 月）。 */
    public static let Q1: Quarter = Quarter("Q1", 1)
    /** 第二季度（4-6 月）。 */
    public static let Q2: Quarter = Quarter("Q2", 2)
    /** 第三季度（7-9 月）。 */
    public static let Q3: Quarter = Quarter("Q3", 3)
    /** 第四季度（10-12 月）。 */
    public static let Q4: Quarter = Quarter("Q4", 4)

    /** 全部取值，按数值顺序排列。 */
    public static let VALUES: Array<Quarter> = [Q1, Q2, Q3, Q4]

    // 名称与数值
    var quarterName: String
    var quarterValue: Int32

    init(name: String, value: Int32) {
        this.quarterName = name
        this.quarterValue = value
    }

    /**
     * 返回数值（1-4）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.quarterValue
    }

    /**
     * 返回季度的第一个月份。
     * @return 首月
     */
    public func firstMonth(): Month {
        return Month.of((this.quarterValue - 1) * 3 + 1)
    }

    /**
     * 返回季度的最后一个月份。
     * @return 末月
     */
    public func lastMonth(): Month {
        return Month.of(this.quarterValue * 3)
    }

    /**
     * 返回加上指定季度数后的结果（按 4 循环）。
     * @param quarters 季度数，可为负
     * @return 调整后的季度
     */
    public func plus(quarters: Int64): Quarter {
        let amount = Int32(quarters % 4)
        let idx = (this.quarterValue - 1 + amount + 4) % 4
        return VALUES[Int64(idx)]
    }

    /**
     * 返回减去指定季度数后的结果（按 4 循环）。
     * @param quarters 季度数
     * @return 调整后的季度
     */
    public func minus(quarters: Int64): Quarter {
        return this.plus(-(quarters % 4))
    }

    /**
     * 返回季度在指定闰年状态下的总天数。
     * @param leapYear 是否为闰年
     * @return 天数
     */
    public func length(leapYear: Bool): Int32 {
        var total: Int32 = 0
        var m = this.firstMonth().getValue()
        while (m <= this.lastMonth().getValue()) {
            total = total + Month.of(m).length(leapYear)
            m = m + 1
        }
        return total
    }

    /**
     * 判断是否支持指定字段（仅年中季度）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == "QUARTER_OF_YEAR"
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
        if (field.name() == "QUARTER_OF_YEAR") {
            return this.quarterValue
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
     * 比较两个季度。
     * @param other 比较对象
     * @return 数值差值
     */
    public func compareTo(other: Quarter): Int32 {
        return this.quarterValue - other.quarterValue
    }

    /**
     * 判断两个季度是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Quarter): Bool {
        return this.quarterValue == other.quarterValue
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.quarterValue)
    }

    /**
     * 返回名称文本（Q1-Q4）。
     * @return 名称
     */
    public func toString(): String {
        return this.quarterName
    }

    /**
     * 按数值（1-4）返回对应常量。
     * @param quarter 数值
     * @return 对应的季度
     * @throws DateTimeException 当数值越界时
     */
    public static func of(quarter: Int32): Quarter {
        if (quarter < 1 || quarter > 4) {
            throw DateTimeException("Invalid value for Quarter: " + quarter.toString())
        }
        return VALUES[Int64(quarter - 1)]
    }

    /**
     * 按月份（1-12）返回所属季度。
     * @param month 月份
     * @return 对应的季度
     */
    public static func ofMonth(month: Int32): Quarter {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for MonthOfYear: " + month.toString())
        }
        return Quarter.of((month - 1) / 3 + 1)
    }

    /**
     * 从时间访问对象读取季度（可由 Month 或月份字段换算）。
     * @param temporal 时间访问对象
     * @return 对应的季度
     * @throws DateTimeException 当无法取得季度时
     */
    public static func from(temporal: TemporalAccessor): Quarter {
        let same = temporal as Quarter
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        let mo = temporal as Month
        match (mo) {
            case Some(m) => return Quarter.ofMonth(m.getValue())
            case None => ()
        }
        if (temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
            return Quarter.ofMonth(Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR)))
        }
        throw DateTimeException("Unable to obtain Quarter from TemporalAccessor")
    }

    /**
     * 返回显示名称。
     * @return 名称
     */
    public func getDisplayName(): String {
        return this.quarterName
    }
}
