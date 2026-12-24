package threeten4cj.time

/**
 * ISO-8601 历法下的月与日，例如 {@code --12-03}，不含年，常用于表示每年重复的日期（如生日）。
 *
 * 对应 Java 的 {@code java.time.MonthDay}。本类为不可变值类型，实现 [TemporalAccessor]
 * 与 [TemporalAdjuster]（可把日期的月日调整为本值）。
 */
public class MonthDay <: ToString & TemporalAccessor & TemporalAdjuster {

    // 月（1-12）、日（1-31）
    var mdMonth: Int32
    var mdDay: Int32

    init(month: Int32, day: Int32) {
        this.mdMonth = month
        this.mdDay = day
    }

    /**
     * 按月、日创建。
     * @param month 月（1-12）
     * @param dayOfMonth 日
     * @return 对应的月日
     * @throws DateTimeException 当月或日非法时
     */
    public static func of(month: Int32, dayOfMonth: Int32): MonthDay {
        let m = Month.of(month)
        if (dayOfMonth < 1 || dayOfMonth > m.maxLength()) {
            throw DateTimeException("Illegal value for DayOfMonth field, value " + dayOfMonth.toString() +
                " needs to be in the range [1, " + m.maxLength().toString() + "]")
        }
        return MonthDay(m.getValue(), dayOfMonth)
    }

    /**
     * 返回系统默认时区当前日期的月日。
     * @return 当前月日
     */
    public static func now(): MonthDay {
        return MonthDay.from(LocalDate.now())
    }

    /**
     * 从时间对象中提取月日；若对象本身即 MonthDay 则直接返回。
     * @param temporal 待转换的时间对象
     * @return 对应的月日
     * @throws DateTimeException 当无法提取月、日字段时
     */
    public static func from(temporal: TemporalAccessor): MonthDay {
        let same = temporal as MonthDay
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.MONTH_OF_YEAR) && temporal.isSupported(ChronoField.DAY_OF_MONTH)) {
            return MonthDay.of(Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR)),
                Int32(temporal.getLong(ChronoField.DAY_OF_MONTH)))
        }
        throw DateTimeException("Unable to obtain MonthDay from TemporalAccessor")
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.mdMonth
    }

    /**
     * 返回月份枚举。
     * @return 月
     */
    public func getMonth(): Month {
        return Month.of(this.mdMonth)
    }

    /**
     * 返回日（1-31）。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.mdDay
    }

    /**
     * 判断本月日在指定年是否合法（主要用于 2 月 29 日与闰年判断）。
     * @param year 年
     * @return 合法返回 true
     */
    public func isValidYear(year: Int32): Bool {
        return !(this.mdMonth == 2 && this.mdDay == 29) || LocalDate.isLeapYear(year)
    }

    /**
     * 将本月日与指定年组合为日期。
     * @param year 年
     * @return 对应的日期
     * @throws DateTimeException 当为 2 月 29 日而该年非闰年时
     */
    public func atYear(year: Int32): LocalDate {
        var day = this.mdDay
        if (this.mdMonth == 2 && this.mdDay == 29 && !LocalDate.isLeapYear(year)) {
            day = 28
        }
        return LocalDate.of(year, this.mdMonth, day)
    }

    /**
     * 设置月，返回新月日。
     * @param month 新月
     * @return 调整后的月日
     * @throws DateTimeException 当月份非法时
     */
    public func withMonth(month: Int32): MonthDay {
        let m = Month.of(month)
        let day = if (this.mdDay > m.maxLength()) { m.maxLength() } else { this.mdDay }
        return MonthDay(m.getValue(), day)
    }

    /**
     * 设置日，返回新月日。
     * @param dayOfMonth 新日
     * @return 调整后的月日
     * @throws DateTimeException 当日非法时
     */
    public func withDayOfMonth(dayOfMonth: Int32): MonthDay {
        return MonthDay.of(this.mdMonth, dayOfMonth)
    }

    /**
     * 判断是否支持指定字段（月、日）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == ChronoField.MONTH_OF_YEAR.name() ||
            field.name() == ChronoField.DAY_OF_MONTH.name()
    }

    /**
     * 返回指定字段的合法范围。
     * @param field 字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        let fn = field.name()
        if (fn == ChronoField.DAY_OF_MONTH.name()) {
            let m = Month.of(this.mdMonth)
            return ValueRange.of(1, Int64(m.minLength()), Int64(m.maxLength()))
        }
        if (fn == ChronoField.MONTH_OF_YEAR.name()) {
            return field.range()
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 以 Int32 读取指定字段。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        return Int32(this.getLong(field))
    }

    /**
     * 以 Int64 读取指定字段。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不支持时
     */
    public func getLong(field: TemporalField): Int64 {
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return Int64(this.mdMonth)
        }
        if (field.name() == ChronoField.DAY_OF_MONTH.name()) {
            return Int64(this.mdDay)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 使用指定查询从本月日提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将指定时间对象的月、日调整为本月日。
     * @param temporal 待调整的时间对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.MONTH_OF_YEAR, Int64(this.mdMonth)).withField(ChronoField.DAY_OF_MONTH, Int64(this.mdDay))
    }

    /**
     * 比较两个月日。
     * @param other 比较对象
     * @return 早于返回负，相同返回 0，晚于返回正
     */
    public func compareTo(other: MonthDay): Int32 {
        var cmp = this.mdMonth - other.mdMonth
        if (cmp == 0) {
            cmp = this.mdDay - other.mdDay
        }
        return cmp
    }

    /**
     * 判断两个月日是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: MonthDay): Bool {
        return this.mdMonth == other.mdMonth && this.mdDay == other.mdDay
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.mdMonth) * 32 + Int64(this.mdDay)
    }

    /**
     * 返回 ISO-8601 月日字符串，如 {@code --12-03}。
     * @return 月日文本
     */
    public func toString(): String {
        return "--" + pad2(this.mdMonth) + "-" + pad2(this.mdDay)
    }
}
