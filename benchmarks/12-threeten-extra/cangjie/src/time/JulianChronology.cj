package threeten4cj.time

/**
 * 儒略历（Julian Calendar）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.JulianChronology}。
 * 闰年规则为每 4 年一闰，历元比 ISO 历元早 719164 天。单例实现。
 */
public class JulianChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: JulianChronology = JulianChronology()

    public init() {
    }

    /**
     * 返回历法标识 "Julian"。
     * @return 标识
     */
    public func getId(): String {
        return "Julian"
    }

    /**
     * 返回日历类型 "julian"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "julian"
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return JulianDate(year, month, day)
    }

    /**
     * 按历元日反推儒略历日期，以 4 年（1461 天）为周期计算。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        let julianEpochDay = epochDay + 719164
        let cycle = floorDiv(julianEpochDay, 1461)
        let daysInCycle = floorMod(julianEpochDay, 1461)
        // 周期最后一天为闰年第 366 天
        if (daysInCycle == 1460) {
            let y = Int32(cycle * 4 + 3 + 1)
            return JulianDate.ofYearDay(y, 366)
        }
        let y = Int32(cycle * 4 + daysInCycle / 365 + 1)
        let doy = Int32(daysInCycle % 365 + 1)
        return JulianDate.ofYearDay(y, doy)
    }

    /**
     * 判断指定年份是否为闰年（每 4 年一闰）。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        return (prolepticYear % 4) == 0
    }

    /**
     * 按纪元值返回纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return JulianEra.of(eraValue)
    }

    /**
     * 返回两个纪元（公元前、公元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [JulianEra.BC, JulianEra.AD]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 JulianEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as JulianEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be JulianEra")
    }
}

/**
 * 儒略历日期。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.JulianDate}。
 */
public class JulianDate <: AbstractDate {

    // 年、月、日
    var prolepticYear: Int32
    var month: Int32
    var day: Int32

    init(year: Int32, month: Int32, day: Int32) {
        this.prolepticYear = year
        this.month = month
        this.day = day
    }

    /**
     * 按年月日创建。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public static func of(year: Int32, month: Int32, day: Int32): JulianDate {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for Month: " + month.toString())
        }
        let maxDay = Month.of(month).length(JulianChronology.INSTANCE.isLeapYear(Int64(year)))
        if (day < 1 || day > maxDay) {
            throw DateTimeException("Invalid value for DayOfMonth: " + day.toString())
        }
        return JulianDate(year, month, day)
    }

    /**
     * 按年与年内第几天创建，逐月扣除天数定位。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当日内序号无效时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): JulianDate {
        var doy = dayOfYear
        var m: Int32 = 1
        while (m <= 12) {
            let monthLen = Month.of(m).length(JulianChronology.INSTANCE.isLeapYear(Int64(year)))
            if (doy <= monthLen) {
                return JulianDate(year, m, doy)
            }
            doy = doy - monthLen
            m = m + 1
        }
        throw DateTimeException("Invalid day-of-year: " + dayOfYear.toString())
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return JulianChronology.INSTANCE
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear > 0) { JulianEra.AD } else { JulianEra.BC }
    }

    /**
     * 返回年份。
     * @return 年
     */
    override public func getProlepticYear(): Int32 {
        return this.prolepticYear
    }

    /**
     * 返回月份。
     * @return 月
     */
    public func getMonth(): Int32 {
        return this.month
    }

    /**
     * 返回日。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.day
    }

    /**
     * 返回年内第几天，累加当前月之前各月天数。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        var dayOfYear = this.day
        var m: Int32 = 1
        while (m < this.month) {
            dayOfYear = dayOfYear + Month.of(m).length(this.isLeapYear())
            m = m + 1
        }
        return dayOfYear
    }

    /**
     * 返回全年天数。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return (this.prolepticYear % 4) == 0
    }

    /**
     * 返回历元日，按整年天数加年内天数并减去儒略历元差值。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let y = Int64(this.prolepticYear)
        let julianEpochDay = (y - 1) * 365 + floorDiv(y - 1, 4) + Int64(this.getDayOfYear() - 1)
        return julianEpochDay - 719164
    }

    /**
     * 返回当月天数。
     * @return 天数
     */
    public func lengthOfMonth(): Int32 {
        return Month.of(this.month).length(this.isLeapYear())
    }

    /**
     * 按年月日解析，日超出当月有效范围时回退到最后有效日。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        var d = day
        if (month == 2) {
            let maxD: Int32 = if (JulianChronology.INSTANCE.isLeapYear(Int64(year))) { 29 } else { 28 }
            if (d > maxD) {
                d = maxD
            }
        } else if (month == 4 || month == 6 || month == 9 || month == 11) {
            if (d > 30) {
                d = 30
            }
        }
        return JulianDate.of(year, month, d)
    }

    /**
     * 返回当前儒略历日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): JulianDate {
        let t = JulianChronology.INSTANCE.dateNow()
        match (t as JulianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain JulianDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return JulianDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): JulianDate {
        let t = JulianChronology.INSTANCE.dateNow(zone)
        match (t as JulianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain JulianDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): JulianDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = JulianChronology.INSTANCE.dateEpochDay(ed)
        match (t as JulianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain JulianDate")
    }
}

/**
 * 儒略历纪元：公元前（BCE，值 0）与公元（CE，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.JulianEra}。
 */
public class JulianEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 公元前（纪元值 0）。 */
    public static let BC: JulianEra = JulianEra(0, "BC")
    /** 公元（纪元值 1）。 */
    public static let AD: JulianEra = JulianEra(1, "AD")

    // 纪元值与名称
    var eraValue: Int32
    var eraName: String

    init(value: Int32, name: String) {
        this.eraValue = value
        this.eraName = name
    }

    /**
     * 返回纪元值。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.eraValue
    }

    /**
     * 返回纪元名称。
     * @return 名称
     */
    public func name(): String {
        return this.eraName
    }

    /**
     * 按纪元值返回对应常量。
     * @param value 纪元值
     * @return 纪元
     * @throws DateTimeException 当值不是 0 或 1 时
     */
    public static func of(value: Int32): JulianEra {
        if (value == 0) { return JulianEra.BC }
        if (value == 1) { return JulianEra.AD }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
