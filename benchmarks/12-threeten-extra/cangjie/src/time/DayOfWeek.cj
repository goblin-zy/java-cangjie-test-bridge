package threeten4cj.time

/**
 * 表示一周中的星期，遵循 ISO-8601，周一为 1、周日为 7。
 *
 * 对应 Java {@code java.time.DayOfWeek}。仓颉无原生枚举，本类以 class 加静态常量模拟
 * 类型安全枚举。实现 [TemporalAccessor]、[TemporalAdjuster]，可读写 [ChronoField.DAY_OF_WEEK]
 * 字段，并提供按 7 循环的加减与数值/名称换算等操作。
 */
public class DayOfWeek <: ToString & TemporalAccessor & TemporalAdjuster {

    /** 周一（数值 1）。 */
    public static let MONDAY: DayOfWeek = DayOfWeek("MONDAY", 1)
    /** 周二（数值 2）。 */
    public static let TUESDAY: DayOfWeek = DayOfWeek("TUESDAY", 2)
    /** 周三（数值 3）。 */
    public static let WEDNESDAY: DayOfWeek = DayOfWeek("WEDNESDAY", 3)
    /** 周四（数值 4）。 */
    public static let THURSDAY: DayOfWeek = DayOfWeek("THURSDAY", 4)
    /** 周五（数值 5）。 */
    public static let FRIDAY: DayOfWeek = DayOfWeek("FRIDAY", 5)
    /** 周六（数值 6）。 */
    public static let SATURDAY: DayOfWeek = DayOfWeek("SATURDAY", 6)
    /** 周日（数值 7）。 */
    public static let SUNDAY: DayOfWeek = DayOfWeek("SUNDAY", 7)

    /** 全部取值，按周一到周日顺序排列。 */
    public static let VALUES: Array<DayOfWeek> = [MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY]

    // 名称与数值
    var dayName: String
    var dayValue: Int32

    init(name: String, value: Int32) {
        this.dayName = name
        this.dayValue = value
    }

    /**
     * 返回数值（周一为 1、周日为 7）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.dayValue
    }

    /**
     * 返回显示名称。
     * @return 名称
     */
    public func getDisplayName(): String {
        return this.dayName
    }

    /**
     * 返回加上指定天数后的星期（按 7 循环）。
     * @param days 天数，可为负
     * @return 调整后的星期
     */
    public func plus(days: Int64): DayOfWeek {
        let amount = Int32(days % 7)
        let idx = (this.dayValue - 1 + amount + 7) % 7
        return VALUES[Int64(idx)]
    }

    /**
     * 返回减去指定天数后的星期（按 7 循环）。
     * @param days 天数
     * @return 调整后的星期
     */
    public func minus(days: Int64): DayOfWeek {
        return this.plus(-(days % 7))
    }

    /**
     * 判断是否支持指定字段（仅星期 DAY_OF_WEEK）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        if (field.name() == ChronoField.DAY_OF_WEEK.name()) {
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
        if (field.name() == ChronoField.DAY_OF_WEEK.name()) {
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
        if (field.name() == ChronoField.DAY_OF_WEEK.name()) {
            return this.dayValue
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
        if (field.name() == ChronoField.DAY_OF_WEEK.name()) {
            return Int64(this.dayValue)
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
     * 将目标时间对象的星期字段调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.DAY_OF_WEEK, Int64(this.dayValue))
    }

    /**
     * 返回名称文本。
     * @return 名称
     */
    public func toString(): String {
        return this.dayName
    }

    /**
     * 按数值（1-7）返回对应常量。
     * @param dayOfWeek 数值
     * @return 对应的星期
     * @throws DateTimeException 当数值越界时
     */
    public static func of(dayOfWeek: Int32): DayOfWeek {
        if (dayOfWeek < 1 || dayOfWeek > 7) {
            throw DateTimeException("Invalid value for DayOfWeek: " + dayOfWeek.toString())
        }
        return VALUES[Int64(dayOfWeek - 1)]
    }
}
