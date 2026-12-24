package threeten4cj.time

/**
 * Symmetry010 对称历体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.Symmetry010Chronology}。
 * 每季度 91 天，季度内三个月按 30、31、30 天（即 010 模式）排列；平年 364 天，
 * 闰年在年末加一周（371 天）。闰年以 293 年为周期分布。单例实现，纪元复用 ISO 纪元。
 */
public class Symmetry010Chronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: Symmetry010Chronology = Symmetry010Chronology()

    /** 每周天数。 */
    public static let DAYS_IN_WEEK: Int64 = 7
    /** 每年月数。 */
    public static let MONTHS_IN_YEAR: Int64 = 12
    /** 普通月天数。 */
    public static let DAYS_IN_MONTH: Int64 = 30
    /** 季度中长月天数。 */
    public static let DAYS_IN_MONTH_LONG: Int64 = 31
    /** 每季度天数。 */
    public static let DAYS_IN_QUARTER: Int64 = 91
    /** 平年天数。 */
    public static let DAYS_IN_YEAR: Int64 = 364
    /** 闰年天数。 */
    public static let DAYS_IN_YEAR_LONG: Int64 = 371
    /** 平年周数。 */
    public static let WEEKS_IN_YEAR: Int64 = 52
    /** 闰年分布周期年数。 */
    public static let YEARS_IN_CYCLE: Int64 = 293
    /** 周期天数。 */
    public static let DAYS_PER_CYCLE: Int64 = 107016
    /** 历元年到 ISO 1970 年的天数。 */
    public static let DAYS_0001_TO_1970: Int64 = 719162

    public init() {
    }

    /**
     * 返回历法标识 "Sym010"。
     * @return 标识
     */
    public func getId(): String {
        return "Sym010"
    }

    /**
     * 返回日历类型 "symmetry010"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "symmetry010"
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return Symmetry010Date.of(year, month, day)
    }

    /**
     * 按历元日创建日期。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        return Symmetry010Date.ofEpochDay(epochDay)
    }

    /**
     * 判断指定年份是否为闰年：按 293 年周期内的闰周位置判定。
     * @param year 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(year: Int64): Bool {
        return 52 > floorMod(52 * year + 146, 293)
    }

    /**
     * 返回指定年份之前的闰年总数。
     * @param year 推定年份
     * @return 闰年数
     */
    public static func getLeapYearsBefore(year: Int64): Int64 {
        return floorDiv(52 * (year - 1) + 146, 293)
    }

    /**
     * 按纪元值返回纪元（复用 ISO 纪元）。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return IsoEra.of(eraValue)
    }

    /**
     * 返回两个纪元（公元前、公元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [IsoEra.BCE, IsoEra.CE]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 IsoEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as IsoEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be IsoEra")
    }
}

/**
 * Symmetry010 对称历日期。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.Symmetry010Date}。
 */
public class Symmetry010Date <: AbstractDate {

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
     * 校验并创建日期。
     * @param year 年
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     * @throws DateTimeException 当月或日越界时
     */
    public static func of(year: Int32, month: Int32, dayOfMonth: Int32): Symmetry010Date {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid month: " + month.toString())
        }
        let maxDay = Symmetry010Date(year, month, 1).lengthOfMonth()
        if (dayOfMonth < 1 || dayOfMonth > maxDay) {
            throw DateTimeException("Invalid day: " + dayOfMonth.toString())
        }
        return Symmetry010Date(year, month, dayOfMonth)
    }

    /**
     * 按年与年内第几天创建，先定位季度，再按 30/31/30 的月长定位月日。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当序号超出平年天数且非闰年时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): Symmetry010Date {
        let leap = Symmetry010Chronology.INSTANCE.isLeapYear(Int64(year))
        if (dayOfYear > 364 && !leap) {
            throw DateTimeException("Invalid date 'DayOfYear " + dayOfYear.toString() + "' as '" + year.toString() + "' is not a leap year")
        }
        let offset = min(dayOfYear, 364) - 1
        let quarter = offset / 91
        var d = (dayOfYear - 1 - quarter * 91) + 1
        var m = 1 + quarter * 3
        // 季度内按 30、31、30 天划分
        if (d > 61) {
            m = m + 2
            d = d - 61
        } else if (d > 30) {
            m = m + 1
            d = d - 30
        }
        return Symmetry010Date(year, m, d)
    }

    /**
     * 按历元日反推日期，先估算年份，再按年内天数校正。
     * @param epochDay 历元日
     * @return 日期
     */
    public static func ofEpochDay(epochDay: Int64): Symmetry010Date {
        let zeroDay = epochDay + 719163
        var year = 1 + (293 * zeroDay) / 107016
        var doy = zeroDay - (364 * (year - 1) + Symmetry010Chronology.getLeapYearsBefore(year) * 7)
        if (doy < 1) {
            year = year - 1
            doy = doy + (if (Symmetry010Chronology.INSTANCE.isLeapYear(year)) { 371 } else { 364 })
        }
        let diy = if (Symmetry010Chronology.INSTANCE.isLeapYear(year)) { 371 } else { 364 }
        if (doy > diy) {
            doy = doy - diy
            year = year + 1
        }
        return Symmetry010Date.ofYearDay(Int32(year), Int32(doy))
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return Symmetry010Chronology.INSTANCE
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear >= 1) { IsoEra.CE } else { IsoEra.BCE }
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
     * 返回年内第几天；季度中长月（每季度第 2 月）需多计 1 天。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        return 30 * (this.month - 1) + (this.month / 3) + this.day
    }

    /**
     * 返回当月天数：闰年 12 月为 37，季度第 2 月为 31，其余为 30。
     * @return 天数
     */
    override public func lengthOfMonth(): Int32 {
        let m = Int64(this.month)
        if (m == 12 && this.isLeapYear()) {
            return 37
        }
        if (this.month % 3 == 2) {
            return 31
        }
        return 30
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
        if (monthR > 12) {
            monthR = 12
        }
        let leap = Symmetry010Chronology.INSTANCE.isLeapYear(Int64(year))
        var maxD: Int32 = 30
        if (monthR == 12 && leap) {
            maxD = 37
        } else if (monthR % 3 == 2) {
            maxD = 31
        }
        var dayR = day
        if (dayR > maxD) {
            dayR = maxD
        }
        return this.dateFromTemporal(Symmetry010Chronology.INSTANCE.date(year, monthR, dayR))
    }

    /**
     * 返回全年天数。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 371 } else { 364 }
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return Symmetry010Chronology.INSTANCE.isLeapYear(Int64(this.prolepticYear))
    }

    /**
     * 返回历元日，计入闰年多出的周。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let y = Int64(this.prolepticYear)
        return (y - 1) * 364 +
            Symmetry010Chronology.getLeapYearsBefore(y) * 7 +
            Int64(this.getDayOfYear()) - 719162 - 1
    }

    /**
     * 返回月内日的星期偏移补偿（按季度内月位置）。
     * @return 偏移
     */
    func dayOfMonthOffset(): Int32 {
        // 每个季度的第 1 个月从周一开始（偏移 0），第 2 个月从周三开始（偏移 2），
        // 第 3 个月从周六开始（偏移 5）。月号为 1 起算，故 month % 3 为 1/2/0 分别对应
        // 季度内第 1/2/3 个月。
        let idx = this.month % 3
        if (idx == 1) { return 0 }
        if (idx == 2) { return 2 }
        return 5
    }

    /**
     * 返回星期序号（季度对齐，含月位置补偿）。
     * @return 星期序号（1-7）
     */
    public override func getDayOfWeekValue(): Int32 {
        return (this.getDayOfYear() - 1 + this.dayOfMonthOffset()) % 7 + 1
    }

    /**
     * 判断当前周是否为闰周（闰年最后多出的一周）。
     * @return 闰周返回 true
     */
    public func isLeapWeek(): Bool {
        return this.isLeapYear() && this.getDayOfYear() > 364
    }

    /**
     * 返回标准字段在 Symmetry010 历下的取值范围。
     * @param field 字段
     * @return 范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(f) =>
                match (f.getTag()) {
                    case 15 => return ValueRange.of(1, 7)
                    case 16 => return ValueRange.of(1, 7)
                    case 17 => return ValueRange.of(1, 7)
                    case 21 => return ValueRange.of(1, Int64(this.lengthOfMonth() / 7))
                    case 22 => return ValueRange.of(1, 52 + (if (this.isLeapYear()) { 1 } else { 0 }))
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
        var s = "Symmetry010 " + this.getEra().name() + " " + this.getYearOfEra().toString()
        s += if (this.month < 10 && this.month > 0) { "/0" } else { "/" }
        s += this.month.toString()
        s += if (this.day < 10) { "/0" } else { "/" }
        s += this.day.toString()
        return s
    }

    /**
     * 返回当前 Symmetry010 日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): Symmetry010Date {
        let t = Symmetry010Chronology.INSTANCE.dateNow()
        match (t as Symmetry010Date) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain Symmetry010Date")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return Symmetry010Date
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): Symmetry010Date {
        let t = Symmetry010Chronology.INSTANCE.dateNow(zone)
        match (t as Symmetry010Date) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain Symmetry010Date")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): Symmetry010Date {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = Symmetry010Chronology.INSTANCE.dateEpochDay(ed)
        match (t as Symmetry010Date) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain Symmetry010Date")
    }
}
