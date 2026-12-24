package threeten4cj.time


/**
 * 表示月中的某一天（日），例如 15 日，不含具体年月。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.DayOfMonth}。本类为不可变值类型，
 * 实现 [TemporalAccessor]、[TemporalAdjuster]，可读写 [ChronoField.DAY_OF_MONTH] 字段，
 * 并提供与月份/年月组合为 [MonthDay]/[LocalDate]、判断在指定年月是否有效等操作。
 */
public class DayOfMonth <: ToString & TemporalAccessor & TemporalAdjuster {

    // 日（1-31）
    var day: Int32

    init(day: Int32) {
        this.day = day
    }

    /**
     * 返回日的数值（1-31）。
     * @return 日
     */
    public func getValue(): Int32 {
        return this.day
    }

    /**
     * 判断是否支持指定字段（仅月内日期）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == ChronoField.DAY_OF_MONTH.name()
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
        if (field.name() == ChronoField.DAY_OF_MONTH.name()) {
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
     * 将目标时间对象的月内日期字段调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.DAY_OF_MONTH, Int64(this.day))
    }

    /**
     * 比较两个日。
     * @param other 比较对象
     * @return 数值差值
     */
    public func compareTo(other: DayOfMonth): Int32 {
        return this.day - other.day
    }

    /**
     * 判断两个日是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: DayOfMonth): Bool {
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
        return "DayOfMonth:" + this.day.toString()
    }

    /**
     * 按日（1-31）创建。
     * @param dayOfMonth 日
     * @return 对应的日
     * @throws DateTimeException 当日越界时
     */
    public static func of(dayOfMonth: Int32): DayOfMonth {
        if (dayOfMonth < 1 || dayOfMonth > 31) {
            throw DateTimeException("Invalid value for DayOfMonth: " + dayOfMonth.toString())
        }
        return DayOfMonth(dayOfMonth)
    }

    /**
     * 返回当前日期对应的日。
     * @return 日
     */
    public static func now(): DayOfMonth {
        return DayOfMonth.from(LocalDate.now())
    }

    /**
     * 以指定时区的当前月内日期创建。
     * @param zone 时区
     * @return 日
     */
    public static func now(zone: ZoneId): DayOfMonth {
        return DayOfMonth.from(LocalDate.now(zone))
    }

    /**
     * 从时间访问对象读取月内日期构造。
     * @param temporal 时间访问对象
     * @return 对应的日
     * @throws DateTimeException 当缺少月内日期字段时
     */
    public static func from(temporal: TemporalAccessor): DayOfMonth {
        let same = temporal as DayOfMonth
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.DAY_OF_MONTH)) {
            return DayOfMonth.of(Int32(temporal.getLong(ChronoField.DAY_OF_MONTH)))
        }
        throw DateTimeException("Unable to obtain DayOfMonth from TemporalAccessor")
    }

    /**
     * 判断本日在指定年月是否有效（不超过该月天数）。
     * @param yearMonth 年月
     * @return 有效返回 true
     */
    public func isValidYearMonth(yearMonth: YearMonth): Bool {
        return this.day <= yearMonth.lengthOfMonth()
    }

    /**
     * 与月份组合为 [MonthDay]。
     * @param month 月份
     * @return 月-日
     */
    public func atMonth(month: Month): MonthDay {
        let resolved = if (this.day < month.maxLength()) { this.day } else { month.maxLength() }
        return MonthDay.of(month.getValue(), resolved)
    }

    /**
     * 与月份数值组合为 [MonthDay]。
     * @param month 月份数值
     * @return 月-日
     */
    public func atMonth(month: Int32): MonthDay {
        return this.atMonth(Month.of(month))
    }

    /**
     * 与年月组合为 [LocalDate]。
     * @param yearMonth 年月
     * @return 对应的日期
     */
    public func atYearMonth(yearMonth: YearMonth): LocalDate {
        let len = yearMonth.lengthOfMonth()
        let resolved = if (this.day < len) { this.day } else { len }
        return yearMonth.atDay(resolved)
    }
}
