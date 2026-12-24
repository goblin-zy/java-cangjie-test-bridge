package threeten4cj.time


/**
 * 表示年中的某一天，例如第 100 天，不含具体年份。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.DayOfYear}。本类为不可变值类型，
 * 实现 [TemporalAccessor]、[TemporalAdjuster]，可读写 [ChronoField.DAY_OF_YEAR] 字段，
 * 并提供与年份组合为 [LocalDate]、判断在指定年份（含闰年）是否有效等操作。
 */
public class DayOfYear <: ToString & TemporalAccessor & TemporalAdjuster {

    // 年内第几天（1-366）
    var day: Int32

    init(day: Int32) {
        this.day = day
    }

    /**
     * 返回年内第几天（1-366）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.day
    }

    /**
     * 判断是否支持指定字段（仅年内日期）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == ChronoField.DAY_OF_YEAR.name()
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
        if (field.name() == ChronoField.DAY_OF_YEAR.name()) {
            return this.day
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
     * 将目标时间对象的年内日期字段调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.DAY_OF_YEAR, Int64(this.day))
    }

    /**
     * 比较两个年内日期。
     * @param other 比较对象
     * @return 数值差值
     */
    public func compareTo(other: DayOfYear): Int32 {
        return this.day - other.day
    }

    /**
     * 判断两个年内日期是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: DayOfYear): Bool {
        return this.day == other.day
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.day)
    }

    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "DayOfYear:" + this.day.toString()
    }

    /**
     * 按年内第几天（1-366）创建。
     * @param dayOfYear 数值
     * @return 对应的年内日期
     * @throws DateTimeException 当数值越界时
     */
    public static func of(dayOfYear: Int32): DayOfYear {
        if (dayOfYear < 1 || dayOfYear > 366) {
            throw DateTimeException("Invalid value for DayOfYear: " + dayOfYear.toString())
        }
        return DayOfYear(dayOfYear)
    }

    /**
     * 返回当前日期对应的年内第几天。
     * @return 年内日期
     */
    public static func now(): DayOfYear {
        return DayOfYear.from(LocalDate.now())
    }

    /**
     * 以指定时区的当前年内日期创建。
     * @param zone 时区
     * @return 年内日期
     */
    public static func now(zone: ZoneId): DayOfYear {
        return DayOfYear.from(LocalDate.now(zone))
    }

    /**
     * 从时间访问对象读取年内日期构造。
     * @param temporal 时间访问对象
     * @return 对应的年内日期
     * @throws DateTimeException 当缺少年内日期字段时
     */
    public static func from(temporal: TemporalAccessor): DayOfYear {
        let same = temporal as DayOfYear
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.DAY_OF_YEAR)) {
            return DayOfYear.of(Int32(temporal.getLong(ChronoField.DAY_OF_YEAR)))
        }
        throw DateTimeException("Unable to obtain DayOfYear from TemporalAccessor")
    }

    /**
     *判断本年内日期在指定年份是否有效（闰年最多 366）。
     * @param year 年份
     * @return 有效返回 true
     */
    public func isValidYear(year: Int32): Bool {
        let max: Int32 = if (LocalDate.isLeapYear(year)) { 366 } else { 365 }
        return this.day <= max
    }

    /**
     * 与年份组合为 [LocalDate]。
     * @param year 年份
     * @return 对应的日期
     */
    public func atYear(year: Int32): LocalDate {
        return LocalDate.ofYearDay(year, this.day)
    }
}
