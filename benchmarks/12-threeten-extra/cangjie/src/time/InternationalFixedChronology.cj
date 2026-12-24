package threeten4cj.time

/**
 * 国际固定历（International Fixed Calendar，又称十三月历）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.InternationalFixedChronology}。
 * 全年含 13 个月、每月固定 28 天；闰年在 6 月末插入闰日（年内第 169 天），并在年末
 * （第 13 月 29 日）再加一天。单例实现。
 */
public class InternationalFixedChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: InternationalFixedChronology = InternationalFixedChronology()

    /** 每月天数。 */
    public static let DAYS_IN_MONTH: Int32 = 28
    /** 平年天数。 */
    public static let DAYS_IN_YEAR: Int32 = 365
    /** 闰日在年内的序号。 */
    public static let LEAP_DAY_AS_DAY_OF_YEAR: Int32 = 169

    public init() {
    }

    /**
     * 返回历法标识 "InternationalFixed"。
     * @return 标识
     */
    public func getId(): String {
        return "InternationalFixed"
    }

    /**
     * 返回日历类型 "international-fixed"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "international-fixed"
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return InternationalFixedDate.of(year, month, day)
    }

    /**
     * 按历元日创建日期（先取 ISO 年月日，再按本历年内日期换算）。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        let isoDate = LocalDate.ofEpochDay(epochDay)
        return InternationalFixedDate.ofYearDay(isoDate.getYear(), isoDate.getDayOfYear())
    }

    /**
     * 判断指定年份是否为闰年（公历规则）。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        return (prolepticYear % 4 == 0) && (prolepticYear % 100 != 0 || prolepticYear % 400 == 0)
    }

    /**
     * 按纪元值返回纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return InternationalFixedEra.of(eraValue)
    }

    /**
     * 返回唯一纪元（公元 CE）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [InternationalFixedEra.CE]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 InternationalFixedEra 或年份越界时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as InternationalFixedEra) {
            case Some(x) =>
                if (x.getValue() == 1) {
                    if (yearOfEra < 1 || yearOfEra > 1000000) {
                        throw DateTimeException("Invalid value for YearOfEra (valid values 1 - 1000000): " + yearOfEra.toString())
                    }
                    return yearOfEra
                }
            case None => ()
        }
        throw DateTimeException("Invalid era")
    }
}

/**
 * 国际固定历日期，由年、月（1-13）、日定位，普通日为 1-28，闰日/年末日为 29。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.InternationalFixedDate}。
 */
public class InternationalFixedDate <: AbstractDate {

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
     * 校验并创建日期：6 月 29 日仅闰年有效，13 月 29 日为年末日。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     * @throws DateTimeException 当非闰年给出 6 月闰日，或月日越界时
     */
    public static func of(year: Int32, month: Int32, day: Int32): InternationalFixedDate {
        let leap = InternationalFixedChronology.INSTANCE.isLeapYear(Int64(year))
        if (month == 6 && day == 29) {
            if (!leap) {
                throw DateTimeException("Invalid Leap Day as " + year.toString() + " is not a leap year")
            }
            return InternationalFixedDate(year, 6, 29)
        }
        if (month == 13 && day == 29) {
            return InternationalFixedDate(year, 13, 29)
        }
        if (month < 1 || month > 13 || day < 1 || day > 28) {
            throw DateTimeException("Invalid InternationalFixed date")
        }
        return InternationalFixedDate(year, month, day)
    }

    /**
     * 按年与年内第几天创建，处理闰日与年末日的特殊位置。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当日内序号超出该年天数时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): InternationalFixedDate {
        let leap = InternationalFixedChronology.INSTANCE.isLeapYear(Int64(year))
        let lastDoy: Int32 = 365 + (if (leap) { 1 } else { 0 })
        if (dayOfYear > lastDoy) {
            throw DateTimeException("Invalid date 'DayOfYear " + dayOfYear.toString() + "' as '" + year.toString() + "' is not a leap year")
        }
        // 最后一天为年末日（13 月 29 日）
        if (dayOfYear == lastDoy) {
            return InternationalFixedDate(year, 13, 29)
        }
        // 第 169 天（闰年）为 6 月闰日
        if (dayOfYear == 169 && leap) {
            return InternationalFixedDate(year, 6, 29)
        }
        var doy0 = dayOfYear - 1
        // 闰年闰日之后的日期，序数减 1 以对齐每月 28 天
        if (dayOfYear >= 169 && leap) {
            doy0 = doy0 - 1
        }
        let month = doy0 / 28 + 1
        let day = doy0 % 28 + 1
        return InternationalFixedDate(year, month, day)
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return InternationalFixedChronology.INSTANCE
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return InternationalFixedEra.CE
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
     * 返回年内第几天；闰年 6 月之后需计入闰日。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        let leap = this.isLeapYear()
        return (this.month - 1) * 28 + this.day + (if (this.month > 6 && leap) { 1 } else { 0 })
    }

    /**
     * 返回当月天数：13 月或闰年 6 月为 29，其余为 28。
     * @return 天数
     */
    override public func lengthOfMonth(): Int32 {
        let leap = this.isLeapYear()
        if (this.month == 13 || (this.month == 6 && leap)) {
            return 29
        }
        return 28
    }

    /**
     * 返回全年月数（恒为 13）。
     * @return 月数
     */
    override public func lengthOfYearInMonths(): Int32 {
        return 13
    }

    /**
     * 按年月日解析，月或日越界时回退到有效范围。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        var monthR = month
        if (monthR > 13) {
            monthR = 13
        }
        var dayR = day
        let longM = monthR == 13 || (monthR == 6 && InternationalFixedChronology.INSTANCE.isLeapYear(Int64(year)))
        let maxD: Int32 = if (longM) { 29 } else { 28 }
        if (dayR > maxD) {
            dayR = maxD
        }
        return this.dateFromTemporal(InternationalFixedChronology.INSTANCE.date(year, monthR, dayR))
    }

    /**
     * 返回全年天数。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return 365 + (if (this.isLeapYear()) { 1 } else { 0 })
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return InternationalFixedChronology.INSTANCE.isLeapYear(Int64(this.prolepticYear))
    }

    /**
     * 返回历元日。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        return LocalDate.of(this.prolepticYear, 1, 1).toEpochDay() + Int64(this.getDayOfYear() - 1)
    }

    /**
     * 判断是否为特殊日（闰日或年末日，即某月 29 日）。
     * @return 特殊日返回 true
     */
    func isSpecialDay(): Bool {
        return this.day == 29
    }

    /**
     * 返回星期序号；特殊日为 0，其余按 7 天周（特殊日不打断循环）。
     * @return 星期序号（0-7）
     */
    public override func getDayOfWeekValue(): Int32 {
        if (this.isSpecialDay()) {
            return 0
        }
        return (this.day - 1) % 7 + 1
    }

    /**
     * 返回月内对齐周中的星期序号；特殊日（闰日 / 年末日）为 0。
     *
     * 国际固定历中每个月都是整齐的 4 周，因此月内对齐星期序号与星期序号一致。
     * @return 星期序号（0-7）
     */
    public override func getAlignedDayOfWeekInMonth(): Int32 {
        return this.getDayOfWeekValue()
    }

    /**
     * 返回年内对齐周中的星期序号；特殊日（闰日 / 年末日）为 0。
     *
     * 国际固定历的周不在月之间延续，因此年内对齐星期序号同样与星期序号一致。
     * @return 星期序号（0-7）
     */
    public override func getAlignedDayOfWeekInYear(): Int32 {
        return this.getDayOfWeekValue()
    }

    /**
     * 返回月内对齐周序号；特殊日为 0。
     * @return 周序号
     */
    public override func getAlignedWeekOfMonth(): Int32 {
        if (this.isSpecialDay()) {
            return 0
        }
        return (this.day - 1) / 7 + 1
    }

    /**
     * 返回年内对齐周序号；特殊日为 0，闰年闰日后需扣除闰日。
     * @return 周序号
     */
    public override func getAlignedWeekOfYear(): Int32 {
        if (this.isSpecialDay()) {
            return 0
        }
        let d = this.getDayOfYear()
        let adjusted = if (this.isLeapYear() && d > 169) { d - 1 } else { d }
        return (adjusted - 1) / 7 + 1
    }

    /**
     * 返回标准字段在国际固定历下的取值范围。
     * @param field 字段
     * @return 范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(f) =>
                let sp = this.isSpecialDay()
                match (f.getTag()) {
                    case 15 => return if (sp) { ValueRange.of(0, 0) } else { ValueRange.of(1, 7) }
                    case 16 => return if (sp) { ValueRange.of(0, 0) } else { ValueRange.of(1, 7) }
                    case 17 => return if (sp) { ValueRange.of(0, 0) } else { ValueRange.of(1, 7) }
                    case 21 => return if (sp) { ValueRange.of(0, 0) } else { ValueRange.of(1, 4) }
                    case 22 => return if (sp) { ValueRange.of(0, 0) } else { ValueRange.of(1, 52) }
                    case _ => return super.range(field)
                }
            case None => return super.range(field)
        }
    }

    /**
     * 返回文本表示。
     * @return 文本
     */
    public override func toString(): String {
        var s = "InternationalFixed " + this.getEra().name() + " " + this.getYearOfEra().toString()
        s += if (this.month < 10 && this.month > 0) { "/0" } else { "/" }
        s += this.month.toString()
        s += if (this.day < 10) { "/0" } else { "/" }
        s += this.day.toString()
        return s
    }

    /**
     * 返回当前国际固定历日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): InternationalFixedDate {
        let t = InternationalFixedChronology.INSTANCE.dateNow()
        match (t as InternationalFixedDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain InternationalFixedDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return InternationalFixedDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): InternationalFixedDate {
        let t = InternationalFixedChronology.INSTANCE.dateNow(zone)
        match (t as InternationalFixedDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain InternationalFixedDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): InternationalFixedDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = InternationalFixedChronology.INSTANCE.dateEpochDay(ed)
        match (t as InternationalFixedDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain InternationalFixedDate")
    }
}

/**
 * 国际固定历纪元：仅有公元（CE，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.InternationalFixedEra}。
 */
public class InternationalFixedEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 公元（纪元值 1）。 */
    public static let CE: InternationalFixedEra = InternationalFixedEra(1, "CE")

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
     * @throws DateTimeException 当值不是 1 时
     */
    public static func of(value: Int32): InternationalFixedEra {
        if (value == 1) { return InternationalFixedEra.CE }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
