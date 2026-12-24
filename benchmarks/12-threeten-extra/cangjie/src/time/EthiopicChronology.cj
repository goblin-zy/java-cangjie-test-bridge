package threeten4cj.time

/**
 * 埃塞俄比亚历（Ethiopic Calendar）体系。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.EthiopicChronology}。
 * 属于尼罗河系历法（12 个 30 天月加第 13 月），历元比 ISO 历元早 716367 天。单例实现。
 */
public class EthiopicChronology <: AbstractNileChronology {
    /** 单例。 */
    public static let INSTANCE: EthiopicChronology = EthiopicChronology()

    public init() {
    }

    /**
     * 返回埃塞俄比亚历元日差值。
     * @return 天数差
     */
    public func getEpochDayDifference(): Int64 {
        return 716367
    }

    /**
     * 返回历法标识 "Ethiopic"。
     * @return 标识
     */
    public func getId(): String {
        return "Ethiopic"
    }

    /**
     * 返回日历类型 "ethiopic"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "ethiopic"
    }

    /**
     * 创建埃塞俄比亚日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 埃塞俄比亚日期
     */
    override public func createDate(year: Int32, month: Int32, day: Int32): AbstractNileDate {
        return EthiopicDate(year, month, day)
    }

    /**
     * 按纪元值返回埃塞俄比亚纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return EthiopicEra.of(eraValue)
    }

    /**
     * 返回两个纪元（纪元前/纪元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [EthiopicEra.BEFORE_INCARNATION, EthiopicEra.INCARNATION]
    }

    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 EthiopicEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as EthiopicEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be EthiopicEra")
    }
}

/**
 * 埃塞俄比亚历日期。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.EthiopicDate}。
 */
public class EthiopicDate <: AbstractNileDate {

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
    public static func of(year: Int32, month: Int32, day: Int32): EthiopicDate {
        if (month < 1 || month > 13) {
            throw DateTimeException("Invalid value for Month: " + month.toString())
        }
        let maxDay: Int32 = if (month < 13) {
            30
        } else if (EthiopicChronology.INSTANCE.isLeapYear(Int64(year))) {
            6
        } else {
            5
        }
        if (day < 1 || day > maxDay) {
            throw DateTimeException("Invalid value for DayOfMonth: " + day.toString())
        }
        return EthiopicDate(year, month, day)
    }

    /**
     * 按年与年内第几天创建（每月 30 天）。
     * @param year 年
     * @param dayOfYear 年内第几天
     * @return 日期
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): EthiopicDate {
        let maxDoy: Int32 = if (EthiopicChronology.INSTANCE.isLeapYear(Int64(year))) { 366 } else { 365 }
        if (dayOfYear < 1 || dayOfYear > maxDoy) {
            throw DateTimeException("Invalid day-of-year: " + dayOfYear.toString())
        }
        let month = (dayOfYear - 1) / 30 + 1
        let day = (dayOfYear - 1) % 30 + 1
        return EthiopicDate(year, month, day)
    }

    /**
     * 返回埃塞俄比亚历元日差值。
     * @return 天数差
     */
    public func getEpochDayDifference(): Int64 {
        return 716367
    }

    /**
     * 返回所属埃塞俄比亚历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return EthiopicChronology.INSTANCE
    }

    /**
     * 返回纪元。
     * @return 纪元
     */
    override public func getEra(): Era {
        return if (this.prolepticYear > 0) { EthiopicEra.INCARNATION } else { EthiopicEra.BEFORE_INCARNATION }
    }

    /**
     * 返回当前埃塞俄比亚日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): EthiopicDate {
        let t = EthiopicChronology.INSTANCE.dateNow()
        match (t as EthiopicDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain EthiopicDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return EthiopicDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): EthiopicDate {
        let t = EthiopicChronology.INSTANCE.dateNow(zone)
        match (t as EthiopicDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain EthiopicDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): EthiopicDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = EthiopicChronology.INSTANCE.dateEpochDay(ed)
        match (t as EthiopicDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain EthiopicDate")
    }
}

/**
 * 埃塞俄比亚历纪元：纪元前（BAM，值 0）与纪元（AM，值 1）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.EthiopicEra}。
 */
public class EthiopicEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 纪元前（纪元值 0）。 */
    public static let BEFORE_INCARNATION: EthiopicEra = EthiopicEra(0, "BEFORE_INCARNATION")
    /** 纪元（纪元值 1）。 */
    public static let INCARNATION: EthiopicEra = EthiopicEra(1, "INCARNATION")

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
    public static func of(value: Int32): EthiopicEra {
        if (value == 0) { return EthiopicEra.BEFORE_INCARNATION }
        if (value == 1) { return EthiopicEra.INCARNATION }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}
