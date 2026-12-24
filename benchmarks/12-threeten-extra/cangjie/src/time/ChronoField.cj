package threeten4cj.time

/**
 * ISO 历法下的标准日期时间字段枚举，例如年、月、日、小时等。
 *
 * 对应 Java 的 {@code java.time.temporal.ChronoField}。仓颉无原生枚举，这里以 class 加
 * 一组静态常量的方式模拟类型安全枚举；每个字段记录其序号、名称、基础单位、范围单位与
 * 合法取值范围，并实现 [TemporalField]。
 *
 * 字段通过 [TemporalAccessor.getLong] 等方法读取，通过 [Temporal.withField] 设置。
 */
public class ChronoField <: ToString & TemporalField {

    // —— 秒以下的细分时间 ——
    /** 秒内纳秒（0-999999999）。 */
    public static let NANO_OF_SECOND: ChronoField = ChronoField(0, "NanoOfSecond", ChronoUnit.NANOS, ChronoUnit.SECONDS, ValueRange.of(0, 999999999))
    /** 天内纳秒（0-86399999999999）。 */
    public static let NANO_OF_DAY: ChronoField = ChronoField(1, "NanoOfDay", ChronoUnit.NANOS, ChronoUnit.DAYS, ValueRange.of(0, 99999999999999))
    /** 秒内微秒（0-999999）。 */
    public static let MICRO_OF_SECOND: ChronoField = ChronoField(2, "MicroOfSecond", ChronoUnit.MICROS, ChronoUnit.SECONDS, ValueRange.of(0, 999999))
    /** 天内微秒（0-86399999999）。 */
    public static let MICRO_OF_DAY: ChronoField = ChronoField(3, "MicroOfDay", ChronoUnit.MICROS, ChronoUnit.DAYS, ValueRange.of(0, 99999999999))
    /** 秒内毫秒（0-999）。 */
    public static let MILLI_OF_SECOND: ChronoField = ChronoField(4, "MilliOfSecond", ChronoUnit.MILLIS, ChronoUnit.SECONDS, ValueRange.of(0, 999))
    /** 天内毫秒（0-86399999）。 */
    public static let MILLI_OF_DAY: ChronoField = ChronoField(5, "MilliOfDay", ChronoUnit.MILLIS, ChronoUnit.DAYS, ValueRange.of(0, 99999999))
    // —— 秒、分、时 ——
    /** 分钟内秒（0-59）。 */
    public static let SECOND_OF_MINUTE: ChronoField = ChronoField(6, "SecondOfMinute", ChronoUnit.SECONDS, ChronoUnit.MINUTES, ValueRange.of(0, 59))
    /** 天内秒（0-86399）。 */
    public static let SECOND_OF_DAY: ChronoField = ChronoField(7, "SecondOfDay", ChronoUnit.SECONDS, ChronoUnit.DAYS, ValueRange.of(0, 86399))
    /** 小时内分钟（0-59）。 */
    public static let MINUTE_OF_HOUR: ChronoField = ChronoField(8, "MinuteOfHour", ChronoUnit.MINUTES, ChronoUnit.HOURS, ValueRange.of(0, 59))
    /** 天内分钟（0-1439）。 */
    public static let MINUTE_OF_DAY: ChronoField = ChronoField(9, "MinuteOfDay", ChronoUnit.MINUTES, ChronoUnit.DAYS, ValueRange.of(0, 1439))
    /** 半天内小时（0-11，对应 AM/PM）。 */
    public static let HOUR_OF_AMPM: ChronoField = ChronoField(10, "HourOfAmPm", ChronoUnit.HOURS, ChronoUnit.HALF_DAYS, ValueRange.of(0, 11))
    /** 半天内钟表小时（1-12）。 */
    public static let CLOCK_HOUR_OF_AMPM: ChronoField = ChronoField(11, "ClockHourOfAmPm", ChronoUnit.HOURS, ChronoUnit.HALF_DAYS, ValueRange.of(1, 12))
    /** 天内小时（0-23）。 */
    public static let HOUR_OF_DAY: ChronoField = ChronoField(12, "HourOfDay", ChronoUnit.HOURS, ChronoUnit.DAYS, ValueRange.of(0, 23))
    /** 天内钟表小时（1-24）。 */
    public static let CLOCK_HOUR_OF_DAY: ChronoField = ChronoField(13, "ClockHourOfDay", ChronoUnit.HOURS, ChronoUnit.DAYS, ValueRange.of(1, 24))
    /** 上午/下午（0=AM，1=PM）。 */
    public static let AMPM_OF_DAY: ChronoField = ChronoField(14, "AmPmOfDay", ChronoUnit.HALF_DAYS, ChronoUnit.DAYS, ValueRange.of(0, 1))
    // —— 星期、日 ——
    /** 星期几（1=周一 到 7=周日）。 */
    public static let DAY_OF_WEEK: ChronoField = ChronoField(15, "DayOfWeek", ChronoUnit.DAYS, ChronoUnit.WEEKS, ValueRange.of(1, 7))
    /** 对齐周内的星期（月内，1-7）。 */
    public static let ALIGNED_DAY_OF_WEEK_IN_MONTH: ChronoField = ChronoField(16, "AlignedDayOfWeekInMonth", ChronoUnit.DAYS, ChronoUnit.WEEKS, ValueRange.of(1, 7))
    /** 对齐周内的星期（年内，1-7）。 */
    public static let ALIGNED_DAY_OF_WEEK_IN_YEAR: ChronoField = ChronoField(17, "AlignedDayOfWeekInYear", ChronoUnit.DAYS, ChronoUnit.WEEKS, ValueRange.of(1, 7))
    /** 月内日（1-31）。 */
    public static let DAY_OF_MONTH: ChronoField = ChronoField(18, "DayOfMonth", ChronoUnit.DAYS, ChronoUnit.MONTHS, ValueRange.of(1, 28, 31))
    /** 年内日（1-366）。 */
    public static let DAY_OF_YEAR: ChronoField = ChronoField(19, "DayOfYear", ChronoUnit.DAYS, ChronoUnit.YEARS, ValueRange.of(1, 365, 366))
    /** 纪元日（自 1970-01-01 起的天数，可为负）。 */
    public static let EPOCH_DAY: ChronoField = ChronoField(20, "EpochDay", ChronoUnit.DAYS, ChronoUnit.FOREVER, ValueRange.of(-365243219162, 365241780471))
    // —— 周、月、年 ——
    /** 月内对齐周（1-5）。 */
    public static let ALIGNED_WEEK_OF_MONTH: ChronoField = ChronoField(21, "AlignedWeekOfMonth", ChronoUnit.WEEKS, ChronoUnit.MONTHS, ValueRange.of(1, 4, 5))
    /** 年内对齐周（1-53）。 */
    public static let ALIGNED_WEEK_OF_YEAR: ChronoField = ChronoField(22, "AlignedWeekOfYear", ChronoUnit.WEEKS, ChronoUnit.YEARS, ValueRange.of(1, 52, 53))
    /** 年内月（1-12）。 */
    public static let MONTH_OF_YEAR: ChronoField = ChronoField(23, "MonthOfYear", ChronoUnit.MONTHS, ChronoUnit.YEARS, ValueRange.of(1, 12))
    /** 推演月（自纪元起的月数，可为负）。 */
    public static let PROLEPTIC_MONTH: ChronoField = ChronoField(24, "ProlepticMonth", ChronoUnit.MONTHS, ChronoUnit.FOREVER, ValueRange.of(-11999999988, 11999999999))
    /** 纪年内年（1-1000000000）。 */
    public static let YEAR_OF_ERA: ChronoField = ChronoField(25, "YearOfEra", ChronoUnit.YEARS, ChronoUnit.ERAS, ValueRange.of(1, 999999999, 1000000000))
    /** 推演年（-999999999 到 999999999）。 */
    public static let YEAR: ChronoField = ChronoField(26, "Year", ChronoUnit.YEARS, ChronoUnit.FOREVER, ValueRange.of(-999999999, 999999999))
    /** 纪元（0=公元前，1=公元后）。 */
    public static let ERA: ChronoField = ChronoField(27, "Era", ChronoUnit.ERAS, ChronoUnit.FOREVER, ValueRange.of(0, 1))
    // —— 时刻、偏移 ——
    /** 纪元秒（自 1970-01-01T00:00:00Z 起的秒数）。 */
    public static let INSTANT_SECONDS: ChronoField = ChronoField(28, "InstantSeconds", ChronoUnit.SECONDS, ChronoUnit.FOREVER, ValueRange.of(-31557014167219200, 31556889864403199))
    /** UTC 偏移秒（-64800 到 64800）。 */
    public static let OFFSET_SECONDS: ChronoField = ChronoField(29, "OffsetSeconds", ChronoUnit.SECONDS, ChronoUnit.FOREVER, ValueRange.of(-64800, 64800))

    // 字段序号、名称、基础单位、范围单位、合法范围
    var tag: Int32
    var fieldName: String
    var fieldBaseUnit: TemporalUnit
    var fieldRangeUnit: TemporalUnit
    var fieldRange: ValueRange

    init(tag: Int32, name: String, baseUnit: TemporalUnit, rangeUnit: TemporalUnit, range: ValueRange) {
        this.tag = tag
        this.fieldName = name
        this.fieldBaseUnit = baseUnit
        this.fieldRangeUnit = rangeUnit
        this.fieldRange = range
    }

    /**
     * 返回字段序号。
     * @return 序号
     */
    public func getTag(): Int32 {
        return this.tag
    }

    /**
     * 返回字段名称。
     * @return 名称
     */
    public func name(): String {
        return this.fieldName
    }

    /**
     * 返回字段的合法取值范围。
     * @return 范围
     */
    public func range(): ValueRange {
        return this.fieldRange
    }

    /**
     * 判断指定时间对象是否支持本字段。
     * @param temporal 时间对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(this)
    }

    /**
     * 从指定时间对象读取本字段值。
     * @param temporal 时间对象
     * @return 字段值
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        return temporal.getLong(this)
    }

    /**
     * 返回字段的基础单位（如 DAY_OF_MONTH 的基础单位为天）。
     * @return 基础单位
     */
    public func getBaseUnit(): TemporalUnit {
        return this.fieldBaseUnit
    }

    /**
     * 返回字段的范围单位（如 DAY_OF_MONTH 的范围单位为月）。
     * @return 范围单位
     */
    public func getRangeUnit(): TemporalUnit {
        return this.fieldRangeUnit
    }

    /**
     * 将指定时间对象的本字段设置为新值。
     * @param temporal 待调整的时间对象
     * @param newValue 新值
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        if (temporal.isSupported(this)) {
            return temporal.withField(this, newValue)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + this.name())
    }

    /**
     * 返回字段名称。
     * @return 名称
     */
    public func toString(): String {
        return this.fieldName
    }
}
