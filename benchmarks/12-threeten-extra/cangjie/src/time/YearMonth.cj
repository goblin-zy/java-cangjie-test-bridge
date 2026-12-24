package threeten4cj.time

/**
 * ISO-8601 历法下的年与月，例如 {@code 2026-09}，不含日与时区。
 *
 * 对应 Java 的 {@code java.time.YearMonth}。本类为不可变值类型，实现 [TemporalAccessor]
 * 与 [TemporalAdjuster]（可把日期的年月调整为本值）。
 */
public class YearMonth <: ToString & TemporalAccessor & TemporalAdjuster {

    // 年、月（1-12）
    var ymYear: Int32
    var ymMonth: Int32

    init(year: Int32, month: Int32) {
        this.ymYear = year
        this.ymMonth = month
    }

    /**
     * 按年、月创建。
     * @param year 年
     * @param month 月（1-12）
     * @return 对应的年月
     * @throws DateTimeException 当月份非法时
     */
    public static func of(year: Int32, month: Int32): YearMonth {
        if (year < -999999999 || year > 999999999) {
            throw DateTimeException("Invalid value for Year (valid values -999999999 to 999999999): " + year.toString())
        }
        return YearMonth(year, Month.of(month).getValue())
    }

    /**
     * 返回系统默认时区当前日期所在的年月。
     * @return 当前年月
     */
    public static func now(): YearMonth {
        return YearMonth.from(LocalDate.now())
    }

    /**
     * 从时间对象中提取年月；若对象本身即 YearMonth 则直接返回。
     * @param temporal 待转换的时间对象
     * @return 对应的年月
     * @throws DateTimeException 当无法提取年、月字段时
     */
    public static func from(temporal: TemporalAccessor): YearMonth {
        let same = temporal as YearMonth
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.YEAR) && temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
            return YearMonth.of(Int32(temporal.getLong(ChronoField.YEAR)),
                Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR)))
        }
        throw DateTimeException("Unable to obtain YearMonth from TemporalAccessor")
    }

    /**
     * 返回年。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.ymYear
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.ymMonth
    }

    /**
     * 返回月份枚举。
     * @return 月
     */
    public func getMonth(): Month {
        return Month.of(this.ymMonth)
    }

    /**
     * 判断本年月所在年是否为闰年。
     * @return 闰年返回 true
     */
    public func isLeapYear(): Bool {
        return LocalDate.isLeapYear(this.ymYear)
    }

    /**
     * 返回本年月的天数（28-31）。
     * @return 当月天数
     */
    public func lengthOfMonth(): Int32 {
        return this.getMonth().length(this.isLeapYear())
    }

    /**
     * 返回本年月所在年的天数（365 或 366）。
     * @return 当年天数
     */
    public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 判断给定日在本年月是否合法。
     * @param dayOfMonth 日
     * @return 合法返回 true
     */
    public func isValidDay(dayOfMonth: Int32): Bool {
        return dayOfMonth >= 1 && dayOfMonth <= this.lengthOfMonth()
    }

    /**
     * 将本年月与指定日组合为日期。
     * @param dayOfMonth 日
     * @return 对应的日期
     * @throws DateTimeException 当日非法时
     */
    public func atDay(dayOfMonth: Int32): LocalDate {
        return LocalDate.of(this.ymYear, this.ymMonth, dayOfMonth)
    }

    /**
     * 返回本年月最后一天的日期。
     * @return 当月最后一天
     */
    public func atEndOfMonth(): LocalDate {
        return this.atDay(this.lengthOfMonth())
    }

    /**
     * 设置年，返回新年月。
     * @param year 新年
     * @return 调整后的年月
     */
    public func withYear(year: Int32): YearMonth {
        return YearMonth.of(year, this.ymMonth)
    }

    /**
     * 设置月，返回新年月。
     * @param month 新月
     * @return 调整后的年月
     * @throws DateTimeException 当月份非法时
     */
    public func withMonth(month: Int32): YearMonth {
        return YearMonth.of(this.ymYear, month)
    }

    /**
     * 返回加上指定月数后的年月。
     * @param months 月数，可为负
     * @return 调整后的年月
     */
    public func plusMonths(months: Int64): YearMonth {
        if (months == 0) {
            return this
        }
        let total = Int64(this.ymYear) * 12 + Int64(this.ymMonth - 1) + months
        let newYear = Int32(floorDiv(total, 12))
        let newMonth = Int32(floorMod(total, 12)) + 1
        return YearMonth.of(newYear, newMonth)
    }

    /**
     * 返回减去指定月数后的年月。
     * @param months 月数，可为负
     * @return 调整后的年月
     */
    public func minusMonths(months: Int64): YearMonth {
        return this.plusMonths(-months)
    }

    /**
     * 返回加上指定年数后的年月。
     * @param years 年数，可为负
     * @return 调整后的年月
     */
    public func plusYears(years: Int64): YearMonth {
        return this.plusMonths(years * 12)
    }

    /**
     * 返回减去指定年数后的年月。
     * @param years 年数，可为负
     * @return 调整后的年月
     */
    public func minusYears(years: Int64): YearMonth {
        return this.plusYears(-years)
    }

    /**
     * 判断是否支持指定字段（年、月）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == ChronoField.YEAR.name() ||
            field.name() == ChronoField.MONTH_OF_YEAR.name()
    }

    /**
     * 返回指定字段的合法范围。
     * @param field 字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        let fn = field.name()
        if (fn == ChronoField.YEAR.name()) {
            return ValueRange.of(-999999999, 999999999)
        }
        if (fn == ChronoField.MONTH_OF_YEAR.name()) {
            return field.range()
        }
        if (fn == ChronoField.PROLEPTIC_MONTH.name()) {
            return ValueRange.of(-11999999988, 11999999999)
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
        if (field.name() == ChronoField.YEAR.name()) {
            return Int64(this.ymYear)
        }
        if (field.name() == ChronoField.MONTH_OF_YEAR.name()) {
            return Int64(this.ymMonth)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 使用指定查询从本年月提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将指定时间对象的年、月调整为本年月。
     * @param temporal 待调整的时间对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.YEAR, Int64(this.ymYear)).withField(ChronoField.MONTH_OF_YEAR, Int64(this.ymMonth))
    }

    /**
     * 比较两个年月。
     * @param other 比较对象
     * @return 早于返回负，相同返回 0，晚于返回正
     */
    public func compareTo(other: YearMonth): Int32 {
        var cmp = this.ymYear - other.ymYear
        if (cmp == 0) {
            cmp = this.ymMonth - other.ymMonth
        }
        return cmp
    }

    /**
     * 判断两个年月是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: YearMonth): Bool {
        return this.ymYear == other.ymYear && this.ymMonth == other.ymMonth
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.ymYear) * 12 + Int64(this.ymMonth - 1)
    }

    /**
     * 返回 ISO-8601 年月字符串，如 {@code 2026-09}。
     * @return 年月文本
     */
    public func toString(): String {
        var s = ""
        if (this.ymYear < 0) {
            s = "-" + pad4(-this.ymYear)
        } else {
            s = pad4(this.ymYear)
        }
        return s + "-" + pad2(this.ymMonth)
    }
}

/** 将数值补足为至少 2 位（前补 0）。 */
func pad2(v: Int32): String {
    let s = v.toString()
    return if (s.size < 2) { "0" + s } else { s }
}

/** 将非负数值补足为至少 4 位（前补 0）。 */
func pad4(v: Int32): String {
    var s = v.toString()
    while (s.size < 4) {
        s = "0" + s
    }
    return s
}
