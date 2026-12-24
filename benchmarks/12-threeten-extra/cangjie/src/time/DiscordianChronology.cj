package threeten4cj.time

/**
 * 混乱教历（Discordian Calendar）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.DiscordianChronology}。
 * 全年分 5 个季节、每季 73 天；闰年在 ISO 的第 60 天插入"圣蒂布日"（St. Tib's Day），
 * 该日不属于任何季节。混乱教年份比 ISO 年份大 1166。单例实现。
 */
public class DiscordianChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: DiscordianChronology = DiscordianChronology()

    /** 混乱教年份相对 ISO 年份的偏移。 */
    public static let OFFSET_FROM_ISO: Int64 = 1166
    /** 每个季节的天数。 */
    public static let DAYS_IN_SEASON: Int32 = 73
    /** 圣蒂布日在年内的序号。 */
    public static let ST_TIBS_OFFSET: Int32 = 60

    public init() {
    }

    /**
     * 返回历法标识 "Discordian"。
     * @return 标识
     */
    public func getId(): String {
        return "Discordian"
    }

    /**
     * 返回日历类型 "discordian"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "discordian"
    }

    /**
     * 按年、季节、日创建日期。
     * @param year 年
     * @param month 季节
     * @param day 季内日期
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return DiscordianDate.of(year, month, day)
    }

    /**
     * 按历元日创建混乱教日期，处理闰年圣蒂布日的特殊位置。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        let isoDate = LocalDate.ofEpochDay(epochDay)
        let year = isoDate.getYear() + 1166
        let doy = isoDate.getDayOfYear()
        let leap = this.isLeapYear(Int64(year))
        // 闰年第 60 天即圣蒂布日，季节与日均记为 0
        if (leap && doy == 60) {
            return DiscordianDate(year, 0, 0)
        }
        var ordinal = doy
        // 闰年圣蒂布日之后的日期，序数减 1 以对齐季节
        if (leap && doy >= 61) {
            ordinal = doy - 1
        }
        let season = (ordinal - 1) / 73 + 1
        let day = (ordinal - 1) % 73 + 1
        return DiscordianDate(year, season, day)
    }

    /**
     * 判断指定混乱教年份是否为闰年（换算为 ISO 年后按公历规则）。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        let isoYear = prolepticYear - 1166
        return (isoYear % 4 == 0) && (isoYear % 100 != 0 || isoYear % 400 == 0)
    }

    /**
     * 按纪元值返回纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return DiscordianEra.of(eraValue)
    }

    /**
     * 返回全部纪元（仅有 YOLD）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [DiscordianEra.YOLD]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 DiscordianEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as DiscordianEra) {
            case Some(x) => return yearOfEra
            case None => ()
        }
        throw DateTimeException("Era must be DiscordianEra")
    }
}

/**
 * 混乱教日期，由年、季节（1-5）与季内日期（1-73）定位；圣蒂布日记为季节 0、日 0。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.DiscordianDate}。
 */
public class DiscordianDate <: AbstractDate {

    // 年、季节、季内日期
    var prolepticYear: Int32
    var season: Int32
    var dayOfSeason: Int32

    init(year: Int32, season: Int32, day: Int32) {
        this.prolepticYear = year
        this.season = season
        this.dayOfSeason = day
    }

    /**
     * 校验并创建混乱教日期；季节 0、日 0 仅在闰年表示圣蒂布日。
     * @param year 年
     * @param season 季节
     * @param day 季内日期
     * @return 日期
     * @throws DateTimeException 当非闰年却给出圣蒂布日，或季节/日越界时
     */
    public static func of(year: Int32, season: Int32, day: Int32): DiscordianDate {
        let leap = DiscordianChronology.INSTANCE.isLeapYear(Int64(year))
        if (season == 0 && day == 0) {
            if (!leap) {
                throw DateTimeException("Invalid St. Tib's Day as " + year.toString() + " is not a leap year")
            }
            return DiscordianDate(year, 0, 0)
        }
        if (season < 1 || season > 5 || day < 1 || day > 73) {
            throw DateTimeException("Invalid Discordian date")
        }
        return DiscordianDate(year, season, day)
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return DiscordianChronology.INSTANCE
    }

    /**
     * 返回纪元（恒为 YOLD）。
     * @return 纪元
     */
    override public func getEra(): Era {
        return DiscordianEra.YOLD
    }

    /**
     * 返回年份。
     * @return 年
     */
    override public func getProlepticYear(): Int32 {
        return this.prolepticYear
    }

    /**
     * 返回季节。
     * @return 季节
     */
    public func getSeason(): Int32 {
        return this.season
    }

    /**
     * 返回季内日期。
     * @return 日
     */
    public func getDayOfSeason(): Int32 {
        return this.dayOfSeason
    }

    /**
     * 返回月份（混乱教以季节为月）。
     * @return 季节
     */
    override public func getMonth(): Int32 {
        return this.season
    }

    /**
     * 返回日（即季内日期）。
     * @return 日
     */
    override public func getDayOfMonth(): Int32 {
        return this.dayOfSeason
    }

    /**
     * 返回当前"月"（季节）的天数，圣蒂布日为 1，季节为 73。
     * @return 天数
     */
    public func lengthOfMonth(): Int32 {
        return if (this.season == 0) { 1 } else { 73 }
    }

    /**
     * 返回全年"月"数（5 个季节）。
     * @return 数量
     */
    override public func lengthOfYearInMonths(): Int32 {
        return 5
    }

    /**
     * 返回推定月份。
     * @return 推定月份
     */
    override public func getProlepticMonth(): Int64 {
        let m: Int32 = if (this.season == 0) { 1 } else { this.season }
        return Int64(this.prolepticYear) * 5 + Int64(m) - 1
    }

    /**
     * 按年月日解析，处理非闰年圣蒂布日的回退及日越界。
     * @param year 年
     * @param month 季节（0 表示圣蒂布日）
     * @param day 日
     * @return 日期
     */
    override public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        if (month == 0) {
            if (DiscordianChronology.INSTANCE.isLeapYear(Int64(year))) {
                return DiscordianDate.of(year, 0, 0)
            }
            return DiscordianDate.of(year, 1, day)
        }
        var d = day
        if (d == 0) {
            d = 60
        }
        if (d > 73) {
            d = 73
        }
        return DiscordianDate.of(year, month, d)
    }

    /**
     * 返回年内第几天，闰年圣蒂布日之后需加 1。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        if (this.season == 0 && this.dayOfSeason == 0) {
            return 60
        }
        var doy = (this.season - 1) * 73 + this.dayOfSeason
        if (doy >= 60 && this.isLeapYear()) {
            doy = doy + 1
        }
        return doy
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return DiscordianChronology.INSTANCE.isLeapYear(Int64(this.prolepticYear))
    }

    /**
     * 返回全年天数。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 返回历元日（换算为 ISO 年的年初，再加年内天数）。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        let isoYear = this.prolepticYear - 1166
        return LocalDate.of(isoYear, 1, 1).toEpochDay() + Int64(this.getDayOfYear() - 1)
    }

    /**
     * 返回每周天数（混乱教为 5 天）。
     * @return 天数
     */
    public override func lengthOfWeek(): Int32 {
        return 5
    }

    /**
     * 返回星期序号；圣蒂布日为 0，其余按 5 天周循环（圣蒂布日不打断循环）。
     * @return 星期序号（0-5）
     */
    public override func getDayOfWeekValue(): Int32 {
        if (this.season == 0) {
            return 0
        }
        let d = this.getDayOfYear()
        let adjusted = if (d >= 60 && this.isLeapYear()) { d - 1 } else { d }
        return (adjusted - 1) % 5 + 1
    }

    /**
     * 返回月内对齐周中的星期序号；圣蒂布日为 0。
     * @return 星期序号（0-5）
     */
    public override func getAlignedDayOfWeekInMonth(): Int32 {
        if (this.season == 0) {
            return 0
        }
        return super.getAlignedDayOfWeekInMonth()
    }

    /**
     * 返回年内对齐周中的星期序号；与星期序号同值（圣蒂布日为 0）。
     * @return 星期序号（0-5）
     */
    public override func getAlignedDayOfWeekInYear(): Int32 {
        return this.getDayOfWeekValue()
    }

    /**
     * 返回月内对齐周序号；圣蒂布日为 0。
     * @return 周序号
     */
    public override func getAlignedWeekOfMonth(): Int32 {
        if (this.season == 0) {
            return 0
        }
        return super.getAlignedWeekOfMonth()
    }

    /**
     * 返回年内对齐周序号；圣蒂布日为 0。
     * @return 周序号
     */
    public override func getAlignedWeekOfYear(): Int32 {
        if (this.season == 0) {
            return 0
        }
        let d = this.getDayOfYear()
        let adjusted = if (d >= 60 && this.isLeapYear()) { d - 1 } else { d }
        return (adjusted - 1) / 5 + 1
    }

    /**
     * 返回标准字段在混乱教历法下的取值范围。
     * @param field 字段
     * @return 范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(f) =>
                let t = f.getTag()
                let st = this.season == 0
                let leap = this.isLeapYear()
                match (t) {
                    case 15 => return if (st) { ValueRange.of(0, 0) } else { ValueRange.of(1, 5) }
                    case 16 => return if (st) { ValueRange.of(0, 0) } else { ValueRange.of(1, 5) }
                    case 17 => return ValueRange.of(if (leap) { 0 } else { 1 }, 5)
                    case 18 => return if (st) { ValueRange.of(0, 0) } else { ValueRange.of(1, 73) }
                    case 21 => return if (st) { ValueRange.of(0, 0) } else { ValueRange.of(1, 15) }
                    case 22 => return ValueRange.of(if (leap) { 0 } else { 1 }, 73)
                    case 23 => return ValueRange.of(if (leap) { 0 } else { 1 }, 5)
                    case _ => return super.range(field)
                }
            case None => return super.range(field)
        }
    }

    /**
     * 返回推定周序号（圣蒂布日计入第 12 周）。
     * @return 推定周
     */
    func getProlepticWeek(): Int64 {
        let awy: Int32 = if (this.season == 0) { 12 } else { this.getAlignedWeekOfYear() }
        return Int64(this.prolepticYear) * 73 + Int64(awy) - 1
    }

    /**
     * 计算到另一混乱教日期的整周数（5 天周，圣蒂布日按方向参与折算）。
     * @param end 终点
     * @return 整周数
     */
    public override func weeksBetween(end: AbstractDate): Int64 {
        let e = DiscordianDate.from(end)
        let weekStart = this.getProlepticWeek() * 8
        let weekEnd = e.getProlepticWeek() * 8
        let dow1: Int64 = if (this.season == 0 && e.season != 0) {
            if (weekEnd > weekStart) { 5 } else { 4 }
        } else {
            Int64(this.getDayOfWeekValue())
        }
        let dow2: Int64 = if (e.season == 0 && this.season != 0) {
            if (weekStart > weekEnd) { 5 } else { 4 }
        } else {
            Int64(e.getDayOfWeekValue())
        }
        return (weekEnd + dow2 - weekStart - dow1) / 8
    }

    /**
     * 返回文本表示，圣蒂布日标记为 "StTib"。
     * @return 文本
     */
    public override func toString(): String {
        var s = "Discordian " + DiscordianEra.YOLD.name() + " " + this.prolepticYear.toString()
        if (this.season == 0) {
            s += " St. Tib's Day"
        } else {
            s += "-" + this.season.toString()
            s += if (this.dayOfSeason < 10) { "-0" } else { "-" }
            s += this.dayOfSeason.toString()
        }
        return s
    }

    /**
     * 返回当前混乱教日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): DiscordianDate {
        let t = DiscordianChronology.INSTANCE.dateNow()
        match (t as DiscordianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain DiscordianDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return DiscordianDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): DiscordianDate {
        let t = DiscordianChronology.INSTANCE.dateNow(zone)
        match (t as DiscordianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain DiscordianDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): DiscordianDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = DiscordianChronology.INSTANCE.dateEpochDay(ed)
        match (t as DiscordianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain DiscordianDate")
    }

    /**
     * 按推定年份与年内第几天创建混乱教日期。
     * @param year 年（1 - 999999）
     * @param dayOfYear 年内第几天
     * @return 日期
     * @throws DateTimeException 当年或年内日越界时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): DiscordianDate {
        if (year < 1 || year > 999999) {
            throw DateTimeException("Invalid value for Year (valid values 1 - 999999): " + year.toString())
        }
        let t = DiscordianChronology.INSTANCE.dateYearDay(year, dayOfYear)
        match (t as DiscordianDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain DiscordianDate")
    }
}

/**
 * 混乱教纪元，仅有"我们的 Lady of Discord"纪元 YOLD。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.DiscordianEra}。
 */
public class DiscordianEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** YOLD 纪元（纪元值 1）。 */
    public static let YOLD: DiscordianEra = DiscordianEra(1, "YOLD")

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
    public static func of(value: Int32): DiscordianEra {
        if (value == 1) { return DiscordianEra.YOLD }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
