package threeten4cj.time

/**
 * ISO 历法下的标准日期时间单位枚举，例如纳秒、秒、天、年等。
 *
 * 对应 Java 的 {@code java.time.temporal.ChronoUnit}。仓颉无原生枚举，这里以 class 加一组
 * 静态常量模拟；每个单位记录其序号、名称、估计时长（纳秒）、时长是否为估计值，以及
 * 是否为基于日期/基于时间的单位，并实现 [TemporalUnit]。
 */
public class ChronoUnit <: ToString & TemporalUnit {

    // —— 基于时间的单位（时长精确） ——
    /** 纳秒，时长 1 纳秒。 */
    public static let NANOS: ChronoUnit = ChronoUnit(0, "Nanos", TimeDuration.ofNanos(1), false, false, true)
    /** 微秒，时长 1000 纳秒。 */
    public static let MICROS: ChronoUnit = ChronoUnit(1, "Micros", TimeDuration.ofNanos(1000), false, false, true)
    /** 毫秒，时长 1 毫秒。 */
    public static let MILLIS: ChronoUnit = ChronoUnit(2, "Millis", TimeDuration.ofMillis(1), false, false, true)
    /** 秒，时长 1 秒。 */
    public static let SECONDS: ChronoUnit = ChronoUnit(3, "Seconds", TimeDuration.ofSeconds(1), false, false, true)
    /** 分钟，时长 60 秒。 */
    public static let MINUTES: ChronoUnit = ChronoUnit(4, "Minutes", TimeDuration.ofSeconds(60), false, false, true)
    /** 小时，时长 60 分钟。 */
    public static let HOURS: ChronoUnit = ChronoUnit(5, "Hours", TimeDuration.ofSeconds(3600), false, false, true)
    /** 半天，时长 12 小时。 */
    public static let HALF_DAYS: ChronoUnit = ChronoUnit(6, "HalfDays", TimeDuration.ofHours(12), false, false, true)
    // —— 基于日期的单位（时长为估计值） ——
    /** 天，估计时长 24 小时。 */
    public static let DAYS: ChronoUnit = ChronoUnit(7, "Days", TimeDuration.ofHours(24), true, true, false)
    /** 周，估计时长 7 天。 */
    public static let WEEKS: ChronoUnit = ChronoUnit(8, "Weeks", TimeDuration.ofDays(7), true, true, false)
    /** 月，估计时长约 30.44 天。 */
    public static let MONTHS: ChronoUnit = ChronoUnit(9, "Months", TimeDuration.ofSeconds(2629746), true, true, false)
    /** 年，估计时长约 365.2425 天。 */
    public static let YEARS: ChronoUnit = ChronoUnit(10, "Years", TimeDuration.ofSeconds(31556952), true, true, false)
    /** 十年，估计时长 10 年。 */
    public static let DECADES: ChronoUnit = ChronoUnit(11, "Decades", TimeDuration.ofSeconds(315569520), true, true, false)
    /** 世纪，估计时长 100 年。 */
    public static let CENTURIES: ChronoUnit = ChronoUnit(12, "Centuries", TimeDuration.ofSeconds(3155695200), true, true, false)
    /** 千年，估计时长 1000 年。 */
    public static let MILLENNIA: ChronoUnit = ChronoUnit(13, "Millennia", TimeDuration.ofSeconds(31556952000), true, true, false)
    /** 纪元，时长为估计值。 */
    public static let ERAS: ChronoUnit = ChronoUnit(14, "Eras", TimeDuration.ofSeconds(31556952000000000), true, true, false)
    /** 表示无限时长的人工单位，仅用于表示无边界范围。 */
    public static let FOREVER: ChronoUnit = ChronoUnit(15, "Forever", TimeDuration.ofSeconds(9223372036854775807, 999999999), true, true, false)

    // 序号、名称、估计时长、时长是否估计、是否基于日期、是否基于时间
    var tag: Int32
    var unitName: String
    var unitDuration: TimeDuration
    var unitDurationEstimated: Bool
    var unitDateBased: Bool
    var unitTimeBased: Bool

    init(tag: Int32, name: String, duration: TimeDuration, durationEstimated: Bool, dateBased: Bool, timeBased: Bool) {
        this.tag = tag
        this.unitName = name
        this.unitDuration = duration
        this.unitDurationEstimated = durationEstimated
        this.unitDateBased = dateBased
        this.unitTimeBased = timeBased
    }

    /**
     * 返回单位序号。
     * @return 序号
     */
    public func getTag(): Int32 {
        return this.tag
    }

    /**
     * 返回单位名称。
     * @return 名称
     */
    public func name(): String {
        return this.unitName
    }

    /**
     * 返回本单位的估计时长。
     * @return 时长（[TimeDuration]）
     */
    public func getDuration(): TimeDuration {
        return this.unitDuration
    }

    /**
     * 返回时长是否为估计值（基于日期的单位为 true）。
     * @return 估计返回 true
     */
    public func isDurationEstimated(): Bool {
        return this.unitDurationEstimated
    }

    /**
     * 返回是否为基于日期的单位。
     * @return 基于日期返回 true
     */
    public func isDateBased(): Bool {
        return this.unitDateBased
    }

    /**
     * 返回是否为基于时间的单位。
     * @return 基于时间返回 true
     */
    public func isTimeBased(): Bool {
        return this.unitTimeBased
    }

    /**
     * 判断指定时间对象是否支持本单位。
     * @param temporal 时间对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: Temporal): Bool {
        return temporal.isSupportedUnit(this)
    }

    /**
     * 将指定数量的本单位加到时间对象上。
     * @param temporal 时间对象
     * @param amount 数量
     * @return 调整后的时间对象
     */
    public func addTo(temporal: Temporal, amount: Int64): Temporal {
        if (temporal.isSupportedUnit(this)) {
            return temporal.plusUnit(amount, this)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + this.name())
    }

    /**
     * 计算两个时间对象之间本单位的数量。
     * @param temporal1 起始时间
     * @param temporal2 结束时间
     * @return 单位数量
     */
    public func between(temporal1: Temporal, temporal2: Temporal): Int64 {
        return temporal1.until(temporal2, this)
    }

    /**
     * 返回单位名称。
     * @return 名称
     */
    public func toString(): String {
        return this.unitName
    }
}
