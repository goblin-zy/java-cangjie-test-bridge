package threeten4cj.time

/**
 * 会计历日期，属于某个 [AccountingChronology]，由推定年、月、日定位。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AccountingDate}。日期的基本量
 * （月长、年长、历元日等）均依据所属会计历的周划分与闰年规则计算。
 */
public class AccountingDate <: AbstractDate {

    // 所属历法
    var chronology: AccountingChronology
    // 推定年
    var prolepticYear: Int32
    // 月
    var month: Int32
    // 日
    var day: Int32

    init(chronology: AccountingChronology, prolepticYear: Int32, month: Int32, day: Int32) {
        this.chronology = chronology
        this.prolepticYear = prolepticYear
        this.month = month
        this.day = day
    }

    /**
     * 计算指定年月的天数（按周数乘以 7，闰年含闰周）。
     * @param chronology 历法
     * @param year 年
     * @param month 月
     * @return 天数
     */
    static func lengthOfMonthFor(chronology: AccountingChronology, year: Int32, month: Int32): Int32 {
        if (chronology.isLeapYear(Int64(year))) {
            return chronology.getDivision().getWeeksInMonth(month, chronology.getLeapWeekInMonth()) * 7
        }
        return chronology.getDivision().getWeeksInMonth(month, 0) * 7
    }

    /**
     * 校验年月日并创建会计历日期。
     * @param chronology 历法
     * @param prolepticYear 年
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     * @throws DateTimeException 当月或日越界时
     */
    public static func create(chronology: AccountingChronology, prolepticYear: Int32,
        month: Int32, dayOfMonth: Int32): AccountingDate {
        if (month < 1 || month > chronology.getDivision().lengthOfYearInMonths()) {
            throw DateTimeException("Invalid month: " + month.toString())
        }
        let maxDay = AccountingDate.lengthOfMonthFor(chronology, prolepticYear, month)
        if (dayOfMonth < 1 || dayOfMonth > maxDay) {
            throw DateTimeException("Invalid date '" + month.toString() + "/" + dayOfMonth.toString() + "'")
        }
        return AccountingDate(chronology, prolepticYear, month, dayOfMonth)
    }

    /**
     * 按推定年与年内第几天创建日期。
     * @param chronology 历法
     * @param prolepticYear 年
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当非闰年却给出超过 364 的年内日期时
     */
    public static func ofYearDay(chronology: AccountingChronology, prolepticYear: Int32,
        dayOfYear: Int32): AccountingDate {
        let leap = chronology.isLeapYear(Int64(prolepticYear))
        if (dayOfYear > 364 && !leap) {
            throw DateTimeException("Invalid date 'DayOfYear " + dayOfYear.toString() + "' as '" +
                prolepticYear.toString() + "' is not a leap year")
        }
        let lwm: Int32 = if (leap) { chronology.getLeapWeekInMonth() } else { 0 }
        // 由已过周数反查月份，再确定月内日期
        let m = chronology.getDivision().getMonthFromElapsedWeeks((dayOfYear - 1) / 7, lwm)
        let d = dayOfYear - chronology.getDivision().getWeeksAtStartOfMonth(m, lwm) * 7
        return AccountingDate(chronology, prolepticYear, m, d)
    }

    /**
     * 按历元日创建会计历日期，先换算到 400 年周期内再估算年份并修正。
     * @param chronology 历法
     * @param epochDay 历元日
     * @return 日期
     */
    public static func ofEpochDay(chronology: AccountingChronology, epochDay: Int64): AccountingDate {
        let accountingEpochDay = epochDay + Int64(chronology.getDays0001ToIso1970())
        // 400 年（146097 天）为一个长周期
        let longCycle = floorDiv(accountingEpochDay, 146097)
        let daysInLongCycle = floorMod(accountingEpochDay, 146097)
        let d = Int32(daysInLongCycle)
        // 估算年份
        var yearEst = (d - (d / 365 + d / 1461 - d / 36524) / 7) / 364
        var yearStart = (52 * Int64(yearEst - 1) + chronology.previousLeapYears(Int64(yearEst))) * 7
        // 根据年初与年末边界修正估算年份
        if (yearStart > daysInLongCycle) {
            yearEst = yearEst - 1
            yearStart = yearStart - (52 + (if (chronology.isLeapYear(Int64(yearEst))) { 1 } else { 0 })) * 7
        } else if (daysInLongCycle - yearStart >=
            (52 + (if (chronology.isLeapYear(Int64(yearEst))) { 1 } else { 0 })) * 7) {
            yearStart = yearStart + (52 + (if (chronology.isLeapYear(Int64(yearEst))) { 1 } else { 0 })) * 7
            yearEst = yearEst + 1
        }
        let finalYear = yearEst + Int32(400 * longCycle)
        let doy = Int32(daysInLongCycle - yearStart + 1)
        return AccountingDate.ofYearDay(chronology, finalYear, doy)
    }

    /**
     * 返回所属会计历。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return this.chronology
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear >= 1) { AccountingEra.CE } else { AccountingEra.BCE }
    }

    /**
     * 返回推定年。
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
     * 返回年内第几天（月初累计周数换算为天，再加日）。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        let lwm: Int32 = if (this.isLeapYear()) { this.chronology.getLeapWeekInMonth() } else { 0 }
        return this.chronology.getDivision().getWeeksAtStartOfMonth(this.month, lwm) * 7 + this.day
    }

    /**
     * 返回当月天数。
     * @return 天数
     */
    override public func lengthOfMonth(): Int32 {
        return AccountingDate.lengthOfMonthFor(this.chronology, this.prolepticYear, this.month)
    }

    /**
     * 返回全年月数。
     * @return 月数
     */
    override public func lengthOfYearInMonths(): Int32 {
        return this.chronology.getDivision().lengthOfYearInMonths()
    }

    /**
     * 按年月日解析，日超出当月天数时回退到最后一个有效日。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        var d = day
        let maxD = AccountingDate.lengthOfMonthFor(this.chronology, year, month)
        if (d > maxD) {
            d = maxD
        }
        return AccountingDate.create(this.chronology, year, month, d)
    }

    /**
     * 返回全年天数（闰年 371、平年 364）。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        let len: Int32 = if (this.isLeapYear()) { 371 } else { 364 }
        return len
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return this.chronology.isLeapYear(Int64(this.prolepticYear))
    }

    /**
     * 返回历元日。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let y = Int64(this.prolepticYear)
        let accountingEpochDay =
            ((y - 1) * 52 + this.chronology.previousLeapYears(y)) * 7 + Int64(this.getDayOfYear() - 1)
        return accountingEpochDay - Int64(chronology.getDays0001ToIso1970())
    }

    /**
     * 返回指定会计历的当前日期。
     * @param chronology 历法
     * @return 日期
     */
    public static func now(chronology: AccountingChronology): AccountingDate {
        return AccountingDate.ofEpochDay(chronology, LocalDate.now().toEpochDay())
    }

    /**
     * 以指定时区的当前日期创建会计历日期。
     * @param chronology 历法
     * @param zone 时区
     * @return 会计历日期
     */
    public static func now(chronology: AccountingChronology, zone: ZoneId): AccountingDate {
        return AccountingDate.ofEpochDay(chronology, LocalDate.now(zone).toEpochDay())
    }

    /**
     * 从时间访问对象按历元日转换为会计历日期。
     * @param chronology 历法
     * @param temporal 时间访问对象
     * @return 日期
     */
    public static func from(chronology: AccountingChronology, temporal: TemporalAccessor): AccountingDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        return AccountingDate.ofEpochDay(chronology, ed)
    }

    /**
     * 按年月日创建会计历日期。
     * @param chronology 历法
     * @param prolepticYear 年
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     */
    public static func of(chronology: AccountingChronology, prolepticYear: Int32,
        month: Int32, dayOfMonth: Int32): AccountingDate {
        return AccountingDate.create(chronology, prolepticYear, month, dayOfMonth)
    }
}
