package threeten4cj.time

// ===================== Era =====================
/**
 * 会计历纪元：公元前（BCE，值 0）与公元（CE，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AccountingEra}。
 */
public class AccountingEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 公元前（纪元值 0）。 */
    public static let BCE: AccountingEra = AccountingEra(0, "BCE")
    /** 公元（纪元值 1）。 */
    public static let CE: AccountingEra = AccountingEra(1, "CE")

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
     * @param era 纪元值
     * @return 纪元
     * @throws DateTimeException 当值不是 0 或 1 时
     */
    public static func of(era: Int32): AccountingEra {
        if (era == 0) {
            return BCE
        }
        if (era == 1) {
            return CE
        }
        throw DateTimeException("Invalid era: " + era.toString())
    }
}

// ===================== YearDivision =====================
/**
 * 会计历的年度划分方式，规定各月包含的周数及月初累计周数。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AccountingYearDivision}。
 * 提供 4-4-5、4-5-4、5-4-4 三种季度模式与 13 个等长 4 周月模式，并支持按月换算周数、
 * 按累计周数反查月份等。
 */
public class AccountingYearDivision <: ToString {
    /** 季度按 4-4-5 周循环的划分。 */
    public static let QUARTERS_OF_PATTERN_4_4_5_WEEKS: AccountingYearDivision = AccountingYearDivision(
        [4, 4, 5, 4, 4, 5, 4, 4, 5, 4, 4, 5],
        [0, 4, 8, 13, 17, 21, 26, 30, 34, 39, 43, 47])
    /** 季度按 4-5-4 周循环的划分。 */
    public static let QUARTERS_OF_PATTERN_4_5_4_WEEKS: AccountingYearDivision = AccountingYearDivision(
        [4, 5, 4, 4, 5, 4, 4, 5, 4, 4, 5, 4],
        [0, 4, 9, 13, 17, 22, 26, 30, 35, 39, 43, 48])
    /** 季度按 5-4-4 周循环的划分。 */
    public static let QUARTERS_OF_PATTERN_5_4_4_WEEKS: AccountingYearDivision = AccountingYearDivision(
        [5, 4, 4, 5, 4, 4, 5, 4, 4, 5, 4, 4],
        [0, 5, 9, 13, 18, 22, 26, 31, 35, 39, 44, 48])
    /** 全年 13 个等长 4 周月的划分。 */
    public static let THIRTEEN_EVEN_MONTHS_OF_4_WEEKS: AccountingYearDivision = AccountingYearDivision(
        [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4],
        [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48])

    // 各月周数
    var weeksInMonths: Array<Int32>
    // 各月月初累计周数
    var elapsedWeeks: Array<Int32>

    init(weeks: Array<Int32>, elapsed: Array<Int32>) {
        this.weeksInMonths = weeks
        this.elapsedWeeks = elapsed
    }

    /**
     * 返回全年月数（12 或 13）。
     * @return 月数
     */
    public func lengthOfYearInMonths(): Int32 {
        return Int32(this.weeksInMonths.size)
    }

    /**
     * 返回指定月份包含的周数，闰周所在月额外加 1。
     * @param month 月份
     * @param leapWeekInMonth 闰周所在月（0 表示无闰周）
     * @return 周数
     * @throws DateTimeException 当月份越界时
     */
    public func getWeeksInMonth(month: Int32, leapWeekInMonth: Int32): Int32 {
        if (month < 1 || month > Int32(this.weeksInMonths.size)) {
            throw DateTimeException("Invalid month: " + month.toString())
        }
        let extra: Int32 = if (month == leapWeekInMonth) { 1 } else { 0 }
        return this.weeksInMonths[Int64(month - 1)] + extra
    }

    /**
     * 返回指定月份月初的累计周数，闰周之后的月份额外加 1。
     * @param month 月份
     * @param leapWeekInMonth 闰周所在月（0 表示无闰周）
     * @return 累计周数
     * @throws DateTimeException 当月份越界时
     */
    public func getWeeksAtStartOfMonth(month: Int32, leapWeekInMonth: Int32): Int32 {
        if (month < 1 || month > Int32(this.elapsedWeeks.size)) {
            throw DateTimeException("Invalid month: " + month.toString())
        }
        let extra: Int32 = if (leapWeekInMonth != 0 && month > leapWeekInMonth) { 1 } else { 0 }
        return this.elapsedWeeks[Int64(month - 1)] + extra
    }

    /**
     * 按年内已过周数反查所属月份（二分查找，语义同 Java Arrays.binarySearch）。
     * @param weeksElapsed 已过周数
     * @param leapWeekInMonth 闰周所在月（0 表示无闰周）
     * @return 月份
     * @throws DateTimeException 当已过周数越界时
     */
    public func getMonthFromElapsedWeeks(weeksElapsed: Int32, leapWeekInMonth: Int32): Int32 {
        let totalWeeks: Int32 = if (leapWeekInMonth == 0) { 52 } else { 53 }
        if (weeksElapsed < 0 || weeksElapsed >= totalWeeks) {
            throw DateTimeException("Elapsed weeks not valid, should be in [0, " + totalWeeks.toString() + ")")
        }
        // 二分查找累计周数所在位置
        var lo: Int64 = 0
        var hi: Int64 = this.elapsedWeeks.size - 1
        var bs: Int64 = 0
        var found = false
        while (lo <= hi) {
            let mid = (lo + hi) / 2
            if (this.elapsedWeeks[mid] == weeksElapsed) {
                bs = mid
                found = true
                lo = hi + 1
            } else if (this.elapsedWeeks[mid] < weeksElapsed) {
                lo = mid + 1
            } else {
                hi = mid - 1
            }
        }
        if (!found) {
            bs = -(lo) - 1
        }
        var month = if (bs >= 0) { Int32(bs) + 1 } else { -Int32(bs) - 1 }
        // 闰周情形下，根据是否越过闰周修正月份
        if (leapWeekInMonth == 0 || month <= leapWeekInMonth ||
            weeksElapsed > this.elapsedWeeks[Int64(month - 1)]) {
            return month
        }
        return month - 1
    }

    /**
     * 判断两个年度划分是否相等。
     * @param rhs 比较对象
     * @return 相等返回 true
     */
    public operator func ==(rhs: Any): Bool {
        match (rhs as AccountingYearDivision) {
            case Some(o) => this.sameWeeks(o)
            case None => false
        }
    }

    /**
     * 逐元素比较各月周数是否一致。
     * @param o 比较对象
     * @return 一致返回 true
     */
    func sameWeeks(o: AccountingYearDivision): Bool {
        if (this.weeksInMonths.size != o.weeksInMonths.size) {
            return false
        }
        var i: Int64 = 0
        while (i < this.weeksInMonths.size) {
            if (this.weeksInMonths[i] != o.weeksInMonths[i]) {
                return false
            }
            i++
        }
        return true
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        var h: Int64 = 0
        var i: Int64 = 0
        while (i < this.weeksInMonths.size) {
            h = 31 * h + Int64(this.weeksInMonths[i])
            i++
        }
        return h
    }

    /**
     * 返回划分方式的描述文本。
     * @return 文本
     */
    public func toString(): String {
        if (this.weeksInMonths.size == 13) {
            return "Thirteen even months of 4 weeks"
        }
        if (this.weeksInMonths[0] == 5) {
            return "Quarters of pattern 5-4-4 weeks"
        }
        if (this.weeksInMonths[1] == 5) {
            return "Quarters of pattern 4-5-4 weeks"
        }
        return "Quarters of pattern 4-4-5 weeks"
    }
}

// ===================== Chronology =====================
/**
 * 会计历（52/53 周历法）体系，广泛用于企业财务核算。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AccountingChronology}。
 * 全年固定为 52 或 53 个整周，通过年末星期、年末月份、是否取该月最后一周、年度划分方式、
 * 闰周所在月等参数确定；推荐使用 [AccountingChronologyBuilder] 构建。
 */
public class AccountingChronology <: ToString & Chronology {
    // 年末固定落在的星期
    var endsOn: DayOfWeek
    // 是否取年末月份的最后一周（否则取最接近月末的一周）
    var inLastWeek: Bool
    // 年末月份
    var end: Month
    // 年度划分方式
    var division: AccountingYearDivision
    // 闰周所在月
    var leapWeekInMonth: Int32
    // 会计年度结束/开始的 ISO 年偏移
    var yearOffset: Int32
    // 第 0 年与 ISO 的差值（内部）
    var yearZeroDifference: Int32
    // 会计历元年首日到 ISO 1970 年的天数（内部）
    var days0001ToIso1970: Int32

    init(endsOn: DayOfWeek, inLastWeek: Bool, end: Month, division: AccountingYearDivision,
        leapWeekInMonth: Int32, yearOffset: Int32, yearZeroDifference: Int32, days0001ToIso1970: Int32) {
        this.endsOn = endsOn
        this.inLastWeek = inLastWeek
        this.end = end
        this.division = division
        this.leapWeekInMonth = leapWeekInMonth
        this.yearOffset = yearOffset
        this.yearZeroDifference = yearZeroDifference
        this.days0001ToIso1970 = days0001ToIso1970
    }

    /**
     * 创建一个构建器。
     * @return 构建器
     */
    public static func builder(): AccountingChronologyBuilder {
        return AccountingChronologyBuilder()
    }

    /**
     * 按参数创建会计历，内部推导第 0 年结束位置与到历元的天数。
     * @param endsOn 年末星期
     * @param end 年末月份
     * @param inLastWeek 是否取该月最后一周
     * @param division 年度划分方式
     * @param leapWeekInMonth 闰周所在月
     * @param yearOffset 年度结束/开始的 ISO 年偏移
     * @return 会计历
     * @throws IllegalStateException 当闰周月份为 0 或超出全年月数时
     */
    public static func create(endsOn: DayOfWeek, end: Month, inLastWeek: Bool,
        division: AccountingYearDivision, leapWeekInMonth: Int32, yearOffset: Int32): AccountingChronology {
        if (leapWeekInMonth == 0) {
            throw IllegalStateException("AccountingChronology leapWeekInMonth cannot be zero")
        }
        if (leapWeekInMonth < 1 || leapWeekInMonth > division.lengthOfYearInMonths()) {
            throw IllegalStateException("Leap week cannot be placed in non-existent month " + leapWeekInMonth.toString())
        }
        // 确定年末的界限日期
        let endLen = end.length(LocalDate.isLeapYear(yearOffset))
        var endingLimit = LocalDate.of(yearOffset, end.getValue(), endLen)
        if (!inLastWeek) {
            endingLimit = endingLimit.plusDays(3)
        }
        // 取界限日期上一个（或同一个）目标星期，作为第 0 年的结束日
        let curDow = Int64(endingLimit.getDayOfWeek().getValue())
        let targetDow = Int64(endsOn.getValue())
        let diff = floorMod(curDow - targetDow, 7)
        let yearZeroEnd = endingLimit.minusDays(diff)
        let yearZeroDifference = Int32(diff)
        let daysToEpoch = Int32(-(yearZeroEnd.plusDays(1).toEpochDay()))

        return AccountingChronology(endsOn, inLastWeek, end, division, leapWeekInMonth,
            yearOffset, yearZeroDifference, daysToEpoch)
    }

    /**
     * 返回历法标识 "Accounting"。
     * @return 标识
     */
    public func getId(): String {
        return "Accounting"
    }

    /**
     * 返回日历类型；会计历存在多种变体、无统一类型，返回空字符串（对应上游 null）。
     * @return 空字符串
     */
    public func getCalendarType(): String {
        return ""
    }

    /**
     * 返回年度划分方式。
     * @return 划分方式
     */
    public func getDivision(): AccountingYearDivision {
        return this.division
    }

    /**
     * 返回闰周所在月。
     * @return 月份
     */
    public func getLeapWeekInMonth(): Int32 {
        return this.leapWeekInMonth
    }

    /**
     * 返回会计历元年首日到 ISO 1970 年的天数。
     * @return 天数
     */
    public func getDays0001ToIso1970(): Int32 {
        return this.days0001ToIso1970
    }

    /**
     * 按年、月、日创建会计历日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return AccountingDate.create(this, year, month, day)
    }

    /**
     * 按年与年内第几天创建会计历日期。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     */
    public func dateYearDay(year: Int32, dayOfYear: Int32): Temporal {
        return AccountingDate.ofYearDay(this, year, dayOfYear)
    }

    /**
     * 按历元日创建会计历日期。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        return AccountingDate.ofEpochDay(this, epochDay)
    }

    /**
     * 计算到指定推定年份为止的 ISO 闰年累计数（内部换算用）。
     * @param prolepticYear 推定年份
     * @return 闰年数
     */
    func getISOLeapYearCount(prolepticYear: Int64): Int64 {
        var offsetYear = prolepticYear - (if (this.end.getValue() == 1) { 1 } else { 0 }) - 1 + Int64(this.yearOffset)
        var count = floorDiv(offsetYear, 4) - floorDiv(offsetYear, 100) + floorDiv(offsetYear, 400)
        if (this.end.getValue() == 1 && this.yearOffset == 0) {
            count = count + 1
        }
        return count
    }

    /**
     * 判断指定推定年份是否为会计历闰年（含 53 周）。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        return floorMod(prolepticYear + this.getISOLeapYearCount(prolepticYear) + Int64(this.yearZeroDifference), 7) == 0 ||
            floorMod(prolepticYear + this.getISOLeapYearCount(prolepticYear + 1) + Int64(this.yearZeroDifference), 7) == 0
    }

    /**
     * 计算指定年份之前的会计历闰年数（内部换算用）。
     * @param prolepticYear 推定年份
     * @return 闰年数
     */
    func previousLeapYears(prolepticYear: Int64): Int64 {
        return floorDiv(prolepticYear - 1 + this.getISOLeapYearCount(prolepticYear) + Int64(this.yearZeroDifference), 7)
    }

    /**
     * 按纪元值返回会计历纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return AccountingEra.of(eraValue)
    }

    /**
     * 返回会计历的两个纪元。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [AccountingEra.BCE, AccountingEra.CE]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 AccountingEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as AccountingEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be AccountingEra")
    }

    /**
     * 判断两个会计历是否相等。
     * @param rhs 比较对象
     * @return 相等返回 true
     */
    public operator func ==(rhs: Any): Bool {
        match (rhs as AccountingChronology) {
            case Some(o) => this.equalsWith(o)
            case None => false
        }
    }

    /**
     * 比较各项配置是否一致。
     * @param o 比较对象
     * @return 一致返回 true
     */
    func equalsWith(o: AccountingChronology): Bool {
        return this.endsOn.getValue() == o.endsOn.getValue() &&
            this.inLastWeek == o.inLastWeek &&
            this.end.getValue() == o.end.getValue() &&
            (this.division == o.division) &&
            this.leapWeekInMonth == o.leapWeekInMonth &&
            this.yearOffset == o.yearOffset
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        var r: Int64 = 0
        r = 31 * r + Int64(this.endsOn.getValue())
        r = 31 * r + (if (this.inLastWeek) { 1231 } else { 1237 })
        r = 31 * r + Int64(this.end.getValue())
        r = 31 * r + Int64(this.leapWeekInMonth)
        r = 31 * r + this.division.hashCode()
        r = 31 * r + Int64(this.yearOffset)
        return r
    }

    /**
     * 返回描述该会计历配置的文本。
     * @return 文本
     */
    public func toString(): String {
        return this.getId() + " calendar ends on " + this.endsOn.toString() +
            (if (this.inLastWeek) { " in last week of " } else { " nearest end of " }) +
            this.end.toString() + ", year divided in " + this.division.toString() +
            " with leap-week in month " + this.leapWeekInMonth.toString() +
            (if (this.yearOffset == 0) { " ending in the given ISO year" } else { " starting in the given ISO year" })
    }
}

// ===================== Builder =====================
/**
 * 会计历的流式构建器，逐项设置年末星期、年末月份、年度划分、闰周月份等参数。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AccountingChronologyBuilder}。
 */
public class AccountingChronologyBuilder {
    var endsOnDay: ?DayOfWeek = None
    var inLastWeek: Bool = false
    var end: ?Month = None
    var division: ?AccountingYearDivision = None
    var leapWeekMonth: Int32 = 0
    var yearOffset: Int32 = 0

    /**
     * 创建一个空的构建器。
     */
    public init() {
    }

    /**
     * 设置年末固定落在的星期。
     * @param dayOfWeek 星期
     * @return 构建器自身
     */
    public func endsOn(dayOfWeek: DayOfWeek): AccountingChronologyBuilder {
        this.endsOnDay = Some(dayOfWeek)
        return this
    }

    /**
     * 设置为取最接近指定月份月末的一周。
     * @param month 年末月份
     * @return 构建器自身
     */
    public func nearestEndOf(month: Month): AccountingChronologyBuilder {
        this.inLastWeek = false
        this.end = Some(month)
        return this
    }

    /**
     * 设置为取指定月份的最后一周。
     * @param month 年末月份
     * @return 构建器自身
     */
    public func inLastWeekOf(month: Month): AccountingChronologyBuilder {
        this.inLastWeek = true
        this.end = Some(month)
        return this
    }

    /**
     * 设置年度划分方式。
     * @param division 划分方式
     * @return 构建器自身
     */
    public func withDivision(division: AccountingYearDivision): AccountingChronologyBuilder {
        this.division = Some(division)
        return this
    }

    /**
     * 设置闰周所在的月份。
     * @param month 月份
     * @return 构建器自身
     */
    public func leapWeekInMonth(month: Int32): AccountingChronologyBuilder {
        this.leapWeekMonth = month
        return this
    }

    /**
     * 设置会计年度在给定 ISO 年内结束。
     * @return 构建器自身
     */
    public func accountingYearEndsInIsoYear(): AccountingChronologyBuilder {
        this.yearOffset = 0
        return this
    }

    /**
     * 设置会计年度在给定 ISO 年内开始。
     * @return 构建器自身
     */
    public func accountingYearStartsInIsoYear(): AccountingChronologyBuilder {
        this.yearOffset = 1
        return this
    }

    /**
     * 校验参数并构建会计历。
     * @return 会计历
     * @throws IllegalStateException 当必要参数缺失时
     */
    public func toChronology(): AccountingChronology {
        let dow = match (this.endsOnDay) {
            case Some(d) => d
            case None => throw IllegalStateException("endsOn must be set")
        }
        let mon = match (this.end) {
            case Some(m) => m
            case None => throw IllegalStateException("end month must be set")
        }
        let div = match (this.division) {
            case Some(d) => d
            case None => throw IllegalStateException("division must be set")
        }
        return AccountingChronology.create(dow, mon, this.inLastWeek, div, this.leapWeekMonth, this.yearOffset)
    }
}
