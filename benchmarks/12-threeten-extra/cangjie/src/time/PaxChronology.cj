package threeten4cj.time

/**
 * 返回 64 位整数的绝对值。
 * @param x 输入值
 * @return 绝对值
 */
func abs64(x: Int64): Int64 {
    return if (x < 0) { -x } else { x }
}

/**
 * Pax 历法（Pax Calendar）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.PaxChronology}。
 * 平年含 13 个月、每月 28 天（共 364 天）；闰年在年末插入一个仅 7 天的第 14 月。
 * 闰年规则为：年份末两位为 99，或（非 400 的倍数且末两位能被 6 整除）。单例实现。
 */
public class PaxChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: PaxChronology = PaxChronology()

    /** 每周天数。 */
    public static let DAYS_IN_WEEK: Int64 = 7
    /** 每月周数。 */
    public static let WEEKS_IN_MONTH: Int64 = 4
    /** 平年月数。 */
    public static let MONTHS_IN_YEAR: Int64 = 13
    /** 每月天数。 */
    public static let DAYS_IN_MONTH: Int64 = 28
    /** 平年天数。 */
    public static let DAYS_IN_YEAR: Int64 = 364
    /** Pax 历元年到 ISO 1970 年的天数。 */
    public static let PAX_0001_TO_ISO_1970: Int64 = 719163
    /** 400 年大周期天数。 */
    public static let DAYS_PER_LONG_CYCLE: Int64 = 146097
    /** 100 年周期天数。 */
    public static let DAYS_PER_CYCLE: Int64 = 36526
    /** 6 年周期天数。 */
    public static let DAYS_PER_SIX_CYCLE: Int64 = 2191

    public init() {
    }

    /**
     * 返回历法标识 "Pax"。
     * @return 标识
     */
    public func getId(): String {
        return "Pax"
    }

    /**
     * 返回日历类型 "pax"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "pax"
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return PaxDate.of(year, month, day)
    }

    /**
     * 按历元日创建日期。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        return PaxDate.ofEpochDay(epochDay)
    }

    /**
     * 判断指定年份是否为闰年。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        let lastTwoDigits = prolepticYear % 100
        return abs64(lastTwoDigits) == 99 || (prolepticYear % 400 != 0 && lastTwoDigits % 6 == 0)
    }

    /**
     * 返回指定年份之前的闰年总数，按 100 年与 400 年周期及 6 年规则分段计算。
     * @param prolepticYear 推定年份
     * @return 闰年数
     */
    public static func getLeapYearsBefore(prolepticYear: Int64): Int64 {
        let m = floorMod(prolepticYear - 1, 100)
        let neg = prolepticYear <= 0
        return 18 * floorDiv(prolepticYear - 1, 100) - floorDiv(prolepticYear - 1, 400) +
            (m - (if (neg) { 99 } else { 0 })) / 99 + (if (neg) { 1 } else { 0 }) +
            (m + (if (neg) { 2 } else { 0 })) / 6
    }

    /**
     * 按纪元值返回纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return PaxEra.of(eraValue)
    }

    /**
     * 返回两个纪元（公元前、公元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [PaxEra.BCE, PaxEra.CE]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 PaxEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as PaxEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be PaxEra")
    }
}

/**
 * Pax 历日期，由年、月、日定位；闰年第 14 月仅 7 天，其余月为 28 天。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.PaxDate}。
 */
public class PaxDate <: AbstractDate {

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
     * 校验并创建日期：第 14 月仅闰年有效，闰年第 13 月仅前 7 天。
     * @param year 年
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     * @throws DateTimeException 当月日不合法时
     */
    public static func of(year: Int32, month: Int32, dayOfMonth: Int32): PaxDate {
        let leap = PaxChronology.INSTANCE.isLeapYear(Int64(year))
        if (month == 14 && !leap) {
            throw DateTimeException("Invalid month 14 as " + year.toString() + " is not a leap year")
        }
        if (dayOfMonth > 7 && month == 13 && leap) {
            throw DateTimeException("Invalid date during Pax as " + year.toString() + " is a leap year")
        }
        if (month < 1 || month > 14 || dayOfMonth < 1 || dayOfMonth > 28) {
            throw DateTimeException("Invalid Pax date")
        }
        return PaxDate(year, month, dayOfMonth)
    }

    /**
     * 按年与年内第几天创建，处理闰年第 14 月的位置。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当序号超出平年天数且非闰年时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): PaxDate {
        let leap = PaxChronology.INSTANCE.isLeapYear(Int64(year))
        if (dayOfYear > 364 && !leap) {
            throw DateTimeException("Invalid date 'DayOfYear " + dayOfYear.toString() + "' as '" + year.toString() + "' is not a leap year")
        }
        var month = (Int64(dayOfYear) - 1) / 28 + 1
        // 闰年第 13 月之后（年内第 344 天起）归入第 14 月
        if (leap && month == 13 && Int64(dayOfYear) >= 344) {
            month = month + 1
        }
        var dayOfMonth = Int64(dayOfYear) - (month - 1) * 28
        // 第 14 月接在第 13 月之后，需补回第 13 月少算的 21 天
        if (month == 14) {
            dayOfMonth = dayOfMonth + 21
        }
        return PaxDate(year, Int32(month), Int32(dayOfMonth))
    }

    /**
     * 按历元日反推 Pax 日期，按 400 年、100 年、6 年周期逐层换算。
     * @param epochDay 历元日
     * @return 日期
     */
    public static func ofEpochDay(epochDay: Int64): PaxDate {
        let paxEpochDay = epochDay + PaxChronology.PAX_0001_TO_ISO_1970
        let longCycle = floorDiv(paxEpochDay, PaxChronology.DAYS_PER_LONG_CYCLE)
        let rem1 = paxEpochDay - longCycle * PaxChronology.DAYS_PER_LONG_CYCLE
        let cycle = rem1 / PaxChronology.DAYS_PER_CYCLE
        let dayOfCycle = floorMod(rem1, PaxChronology.DAYS_PER_CYCLE)
        let base = longCycle * 400 + cycle * 100
        // 周期最后一年（第 100 年）的闰月部分
        if (dayOfCycle >= 36155) {
            let dayOfYear = dayOfCycle - 36155 + 1
            return PaxDate.ofYearDay(Int32(base + 100), Int32(dayOfYear))
        }
        if (paxEpochDay >= 0) {
            // 第 99 年的闰月部分
            if (dayOfCycle >= 35784) {
                let dayOfYear = dayOfCycle - 35784 + 1
                return PaxDate.ofYearDay(Int32(base + 99), Int32(dayOfYear))
            }
            let sixCycle = dayOfCycle / PaxChronology.DAYS_PER_SIX_CYCLE
            let dayOfSixCycle = dayOfCycle % PaxChronology.DAYS_PER_SIX_CYCLE
            var year = dayOfSixCycle / PaxChronology.DAYS_IN_YEAR + 1
            var dayOfYear = dayOfSixCycle % PaxChronology.DAYS_IN_YEAR + 1
            // 6 年周期内的第 7 个"年"实为前一年的闰月
            if (year == 7) {
                year = year - 1
                dayOfYear = dayOfYear + PaxChronology.DAYS_IN_YEAR
            }
            return PaxDate.ofYearDay(Int32(base + sixCycle * 6 + year), Int32(dayOfYear))
        } else {
            if (dayOfCycle < 371) {
                return PaxDate.ofYearDay(Int32(base + 1), Int32(dayOfCycle + 1))
            }
            let offsetCycle = dayOfCycle + 721
            let sixCycle = offsetCycle / PaxChronology.DAYS_PER_SIX_CYCLE
            let dayOfSixCycle = offsetCycle % PaxChronology.DAYS_PER_SIX_CYCLE
            var year = dayOfSixCycle / PaxChronology.DAYS_IN_YEAR + 1
            var dayOfYear = dayOfSixCycle % PaxChronology.DAYS_IN_YEAR + 1
            if (year == 7) {
                year = year - 1
                dayOfYear = dayOfYear + PaxChronology.DAYS_IN_YEAR
            }
            return PaxDate.ofYearDay(Int32(base - 2 + sixCycle * 6 + year), Int32(dayOfYear))
        }
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return PaxChronology.INSTANCE
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear >= 1) { PaxEra.CE } else { PaxEra.BCE }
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
     * 返回年内第几天；第 14 月需扣除其相对第 13 月的 21 天偏移。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        let adj: Int32 = if (this.month == 14) { 21 } else { 0 }
        return (this.month - 1) * 28 - adj + this.day
    }

    /**
     * 返回当月天数：闰年第 13 月为 7，其余为 28。
     * @return 天数
     */
    override public func lengthOfMonth(): Int32 {
        if (this.month == 13) {
            return if (this.isLeapYear()) { 7 } else { 28 }
        }
        return 28
    }

    /**
     * 返回全年月数（闰年 14、平年 13）。
     * @return 月数
     */
    override public func lengthOfYearInMonths(): Int32 {
        return 13 + (if (this.isLeapYear()) { 1 } else { 0 })
    }

    /**
     * 按年月日解析，月或日越界时回退到有效范围。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        let leap = PaxChronology.INSTANCE.isLeapYear(Int64(year))
        var monthR = month
        let maxMonth: Int32 = 13 + (if (leap) { 1 } else { 0 })
        if (monthR > maxMonth) {
            monthR = maxMonth
        }
        var dayR = day
        let maxDay: Int32 = if (month == 13 && leap) { 7 } else { 28 }
        if (dayR > maxDay) {
            dayR = maxDay
        }
        return PaxDate.of(year, monthR, dayR)
    }

    /**
     * 返回推定月份，计入此前闰月（闰年多一个月）。
     * @return 推定月份
     */
    override public func getProlepticMonth(): Int64 {
        return Int64(this.prolepticYear) * 13 +
            PaxChronology.getLeapYearsBefore(Int64(this.prolepticYear)) + Int64(this.month) - 1
    }

    /**
     * 返回指定推定月份之前的闰月数，按长周期分段计算。
     * @param prolepticMonth 推定月份
     * @return 闰月数
     */
    static func getLeapMonthsBefore(prolepticMonth: Int64): Int64 {
        let nonPos = prolepticMonth <= 0
        let offsetMonth = prolepticMonth - (if (nonPos) { 13 } else { 12 })
        let fm = floorMod(offsetMonth, 1318)
        return 18 * floorDiv(offsetMonth, 1318) -
            floorDiv(offsetMonth, 5272) +
            ((fm - (if (nonPos) { 1317 } else { 0 })) / 1304 + (if (nonPos) { 1 } else { 0 })) +
            (fm + (if (nonPos) { 25 } else { 0 })) / 79
    }

    /**
     * 返回加上指定月数后的日期，扣除途经闰月的影响。
     * @param months 月数
     * @return 日期
     */
    override public func plusMonths(months: Int64): AbstractDate {
        if (months == 0) {
            return this
        }
        let calcMonths = this.getProlepticMonth() + months
        let monthsRegularized = calcMonths - PaxDate.getLeapMonthsBefore(calcMonths)
        let newYear = floorDiv(monthsRegularized, 13)
        let newMonth = calcMonths - (newYear * 13 +
            PaxChronology.getLeapYearsBefore(newYear)) + 1
        return this.resolvePrevious(Int32(newYear), Int32(newMonth), this.getDayOfMonth())
    }

    /**
     * 返回全年天数（闰年多 7 天）。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return 364 + (if (this.isLeapYear()) { 7 } else { 0 })
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return PaxChronology.INSTANCE.isLeapYear(Int64(this.prolepticYear))
    }

    /**
     * 返回历元日，计入闰年多出的周。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let y = Int64(this.prolepticYear)
        let paxEpochDay = (y - 1) * PaxChronology.DAYS_IN_YEAR +
            PaxChronology.getLeapYearsBefore(y) * PaxChronology.DAYS_IN_WEEK +
            Int64(this.getDayOfYear() - 1)
        return paxEpochDay - PaxChronology.PAX_0001_TO_ISO_1970
    }

    /**
     * 返回标准字段在 Pax 历下的取值范围。
     * @param field 字段
     * @return 范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(f) =>
                match (f.getTag()) {
                    // 第 13 月为闰月时只有 1 个对齐周，其余月份各 4 个。
                    case 21 => return ValueRange.of(1, if (this.getMonth() == 13 && this.isLeapYear()) { 1 } else { 4 })
                    case 22 => return ValueRange.of(1, 52 + (if (this.isLeapYear()) { 1 } else { 0 }))
                    case 23 => return ValueRange.of(1, 13 + (if (this.isLeapYear()) { 1 } else { 0 }))
                    case _ => return super.range(field)
                }
            case None => return super.range(field)
        }
    }

    /**
     * 返回当前 Pax 日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): PaxDate {
        let t = PaxChronology.INSTANCE.dateNow()
        match (t as PaxDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain PaxDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return PaxDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): PaxDate {
        let t = PaxChronology.INSTANCE.dateNow(zone)
        match (t as PaxDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain PaxDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): PaxDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = PaxChronology.INSTANCE.dateEpochDay(ed)
        match (t as PaxDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain PaxDate")
    }
}

/**
 * Pax 历纪元：公元前（BCE，值 0）与公元（CE，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.PaxEra}。
 */
public class PaxEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 公元前（纪元值 0）。 */
    public static let BCE: PaxEra = PaxEra(0, "BCE")
    /** 公元（纪元值 1）。 */
    public static let CE: PaxEra = PaxEra(1, "CE")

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
    public static func of(value: Int32): PaxEra {
        if (value == 0) { return PaxEra.BCE }
        if (value == 1) { return PaxEra.CE }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
