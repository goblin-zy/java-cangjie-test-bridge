package threeten4cj.time

/**
 * 尼罗河系历法日期的抽象基类，科普特历与埃塞俄比亚历共用其结构。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AbstractNileDate}。
 * 这类历法每年含 12 个 30 天月加一个 5（闰年 6）天的第 13 月，闰年为推定年份对 4 取模
 * 等于 3；具体历法通过历元日差值与纪元区分。
 */
open public class AbstractNileDate <: AbstractDate {

    // 推定年、月、日
    var prolepticYear: Int32
    var month: Int32
    var day: Int32

    init(year: Int32, month: Int32, day: Int32) {
        this.prolepticYear = year
        this.month = month
        this.day = day
    }

    /**
     * 返回本历法历元与 ISO 历元之间的天数差值，默认 0，由具体历法重写。
     * @return 天数差
     */
    open public func getEpochDayDifference(): Int64 {
        return 0
    }

    /**
     * 返回推定年份。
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
     * 返回年内第几天（前 12 月每月 30 天）。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        return (this.month - 1) * 30 + this.day
    }

    /**
     * 返回全年天数（闰年 366、平年 365）。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 判断是否为闰年（推定年份对 4 取模等于 3）。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return floorMod4(Int64(this.prolepticYear)) == 3
    }

    /**
     * 返回历元日，按整年天数加年内天数并减去本历法的历元差值。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let y = Int64(this.prolepticYear)
        let calendarEpochDay = (y - 1) * 365 + floorDiv4(y) + Int64(this.getDayOfYear() - 1)
        return calendarEpochDay - this.getEpochDayDifference()
    }

    /**
     * 返回当月天数：前 12 月为 30，第 13 月为 5（闰年 6）。
     * @return 天数
     */
    public func lengthOfMonth(): Int32 {
        if (this.month < 13) {
            return 30
        }
        return if (this.isLeapYear()) { 6 } else { 5 }
    }

    /**
     * 返回全年月数（恒为 13）。
     * @return 月数
     */
    override public func lengthOfYearInMonths(): Int32 {
        return 13
    }

    /**
     * 返回指定字段的取值范围。
     *
     * 尼罗河系历法前 12 个月每月 30 天可容纳 5 个对齐周，第 13 月只有 5（闰年 6）天，
     * 因此只占 1 个对齐周。
     * @param field 字段
     * @return 取值范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(f) =>
                if (f.getTag() == 21) {
                    return ValueRange.of(1, if (this.getMonth() == 13) { 1 } else { 5 })
                }
                return super.range(field)
            case None => return super.range(field)
        }
    }

    /**
     * 按年月日解析，第 13 月日超出 5（闰年 6）时回退到最后有效日。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        var d = day
        if (month == 13 && d > 5) {
            d = if (this.getChronology().isLeapYear(Int64(year))) { 6 } else { 5 }
        }
        return this.dateFromTemporal(this.getChronology().date(year, month, d))
    }
}

/**
 * 尼罗河系历法的抽象基类，提供按历元日反推年月日的通用实现。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.AbstractNileChronology}。
 */
public abstract class AbstractNileChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    open public func toString(): String {
        return this.getId()
    }

    /**
     * 返回历元日差值，默认 0。
     * @return 天数差
     */
    open public func getEpochDayDifference(): Int64 {
        return 0
    }

    /**
     * 返回历法标识，默认占位。
     * @return 标识
     */
    open public func getId(): String {
        return "AbstractNile"
    }

    /**
     * 返回日历类型，默认占位。
     * @return 类型
     */
    open public func getCalendarType(): String {
        return "abstract"
    }

    /**
     * 创建本历法的日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 尼罗河系日期
     */
    open public func createDate(year: Int32, month: Int32, day: Int32): AbstractNileDate {
        return AbstractNileDate(year, month, day)
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return this.createDate(year, month, day)
    }

    /**
     * 按历元日反推年月日：先平移到本历法历元，再按 4 年周期估算年份与月日。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        var nileED = epochDay + this.getEpochDayDifference()
        var adjustment: Int64 = 0
        // 负数历元日先整体平移到正区间，记录年份调整量
        if (nileED < 0) {
            nileED = nileED + 1461 * (1000000 / 4)
            adjustment = -1000000
        }
        let prolepticYear = (nileED * 4 + 1463) / 1461
        let startYearEpochDay = (prolepticYear - 1) * 365 + prolepticYear / 4
        let doy0 = nileED - startYearEpochDay
        let month = doy0 / 30 + 1
        let dom = doy0 % 30 + 1
        return this.createDate(Int32(prolepticYear + adjustment), Int32(month), Int32(dom))
    }

    /**
     * 判断指定年份是否为闰年。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        return floorMod4(prolepticYear) == 3
    }
}

/**
 * 科普特历（Coptic，埃及基督教历法）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.CopticChronology}。单例实现，
 * 历元比 ISO 历元早 615558 天。
 */
public class CopticChronology <: AbstractNileChronology {
    /** 单例。 */
    public static let INSTANCE: CopticChronology = CopticChronology()

    public init() {
    }

    /**
     * 返回科普特历元日差值。
     * @return 天数差
     */
    public func getEpochDayDifference(): Int64 {
        return 615558
    }

    /**
     * 返回历法标识 "Coptic"。
     * @return 标识
     */
    public func getId(): String {
        return "Coptic"
    }

    /**
     * 返回日历类型 "coptic"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "coptic"
    }

    /**
     * 创建科普特日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 科普特日期
     */
    override public func createDate(year: Int32, month: Int32, day: Int32): AbstractNileDate {
        return CopticDate(year, month, day)
    }

    /**
     * 按纪元值返回科普特纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return CopticEra.of(eraValue)
    }

    /**
     * 返回科普特历两个纪元（殉道者纪元前/殉道者纪元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [CopticEra.BEFORE_AM, CopticEra.AM]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 CopticEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as CopticEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be CopticEra")
    }
}

/**
 * 科普特历日期。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.CopticDate}。
 */
public class CopticDate <: AbstractNileDate {

    init(year: Int32, month: Int32, day: Int32) {
        super(year, month, day)
    }

    /**
     * 按年月日创建。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public static func of(year: Int32, month: Int32, day: Int32): CopticDate {
        if (month < 1 || month > 13) {
            throw DateTimeException("Invalid value for Month: " + month.toString())
        }
        let maxDay: Int32 = if (month < 13) {
            30
        } else if (CopticChronology.INSTANCE.isLeapYear(Int64(year))) {
            6
        } else {
            5
        }
        if (day < 1 || day > maxDay) {
            throw DateTimeException("Invalid value for DayOfMonth: " + day.toString())
        }
        return CopticDate(year, month, day)
    }

    /**
     * 按年与年内第几天创建（每月 30 天）。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): CopticDate {
        let maxDoy: Int32 = if (CopticChronology.INSTANCE.isLeapYear(Int64(year))) { 366 } else { 365 }
        if (dayOfYear < 1 || dayOfYear > maxDoy) {
            throw DateTimeException("Invalid day-of-year: " + dayOfYear.toString())
        }
        let month = (dayOfYear - 1) / 30 + 1
        let day = (dayOfYear - 1) % 30 + 1
        return CopticDate(year, month, day)
    }

    /**
     * 返回科普特历元日差值。
     * @return 天数差
     */
    public func getEpochDayDifference(): Int64 {
        return 615558
    }

    /**
     * 返回所属科普特历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return CopticChronology.INSTANCE
    }

    /**
     * 返回纪元（殉道者纪元 AM 及其之前 BAM）。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear > 0) { CopticEra.AM } else { CopticEra.BEFORE_AM }
    }

    /**
     * 返回当前科普特日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): CopticDate {
        let t = CopticChronology.INSTANCE.dateNow()
        match (t as CopticDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain CopticDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return CopticDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): CopticDate {
        let t = CopticChronology.INSTANCE.dateNow(zone)
        match (t as CopticDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain CopticDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): CopticDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = CopticChronology.INSTANCE.dateEpochDay(ed)
        match (t as CopticDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain CopticDate")
    }
}

/**
 * 科普特历纪元：殉道者纪元前（BAM，值 0）与殉道者纪元（AM，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.CopticEra}。
 */
public class CopticEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 殉道者纪元前（纪元值 0）。 */
    public static let BEFORE_AM: CopticEra = CopticEra(0, "BEFORE_AM")
    /** 殉道者纪元（纪元值 1）。 */
    public static let AM: CopticEra = CopticEra(1, "AM")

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
    public static func of(value: Int32): CopticEra {
        if (value == 0) { return CopticEra.BEFORE_AM }
        if (value == 1) { return CopticEra.AM }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
