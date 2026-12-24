package threeten4cj.time

/**
 * 英国历法切换体系，模拟 1752 年英国从儒略历切换到公历（格里高利历）的历史。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.BritishCutoverChronology}。
 * 切换点为 1752-09-14，此前日期按儒略历计算，切换时跳过了 11 天。单例实现。
 */
public class BritishCutoverChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: BritishCutoverChronology = BritishCutoverChronology()
    /** 历法切换日期（1752-09-14）。 */
    public static let CUTOVER: LocalDate = LocalDate.of(1752, 9, 14)
    /** 切换时跳过的天数。 */
    public static let CUTOVER_DAYS: Int32 = 11
    /** 切换发生的年份。 */
    public static let CUTOVER_YEAR: Int32 = 1752

    public init() {
    }

    /**
     * 返回历法标识 "BritishCutover"。
     * @return 标识
     */
    public func getId(): String {
        return "BritishCutover"
    }

    /**
     * 返回日历类型 "british"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "british"
    }

    /**
     * 按年月日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return BritishCutoverDate.of(year, month, day)
    }

    /**
     * 按历元日创建日期。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        return BritishCutoverDate(LocalDate.ofEpochDay(epochDay))
    }

    /**
     * 判断指定年份是否为闰年：1752 年前按儒略历（每 4 年一闰），之后按公历规则。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        if (prolepticYear < 1752) {
            return prolepticYear % 4 == 0
        }
        return prolepticYear % 4 == 0 && (prolepticYear % 100 != 0 || prolepticYear % 400 == 0)
    }

    /**
     * 按纪元值返回纪元（儒略历纪元）。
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

    /**
     * 返回切换日期。
     * @return 切换日期
     */
    public func getCutover(): LocalDate {
        return BritishCutoverChronology.CUTOVER
    }
}

/**
 * 英国历法切换日期，内部以 ISO [LocalDate] 表示，切换点之前的字段按儒略历换算。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.chrono.BritishCutoverDate}。
 */
public class BritishCutoverDate <: AbstractDate {

    // 内部 ISO 表示
    var isoDate: LocalDate

    init(isoDate: LocalDate) {
        this.isoDate = isoDate
    }

    /**
     * 将当前日期转换为儒略历日期。
     * @return 儒略历日期
     * @throws DateTimeException 当转换失败时
     */
    func asJulian(): JulianDate {
        let opt = JulianChronology.INSTANCE.dateEpochDay(this.isoDate.toEpochDay())
        let j = opt as JulianDate
        match (j) {
            case Some(x) =>
                return x
            case None =>
                throw DateTimeException("Could not convert to Julian")
        }
    }

    /**
     * 判断是否在切换日期之前。
     * @return 在切换前返回 true
     */
    func isBeforeCutover(): Bool {
        return this.isoDate.isBefore(BritishCutoverChronology.CUTOVER)
    }

    /**
     * 判断是否为切换年（1752 年切换点之后）。
     * @return 是切换年返回 true
     */
    func isCutoverYear(): Bool {
        return this.isoDate.getYear() == 1752 && this.isoDate.getDayOfYear() > 11
    }

    /**
     * 按年月日创建：切换点之前按儒略历换算为历元日，之后按公历。
     * @param prolepticYear 年
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     */
    public static func of(prolepticYear: Int32, month: Int32, dayOfMonth: Int32): BritishCutoverDate {
        if (prolepticYear < 1752) {
            let jd = JulianDate.of(prolepticYear, month, dayOfMonth)
            return BritishCutoverDate(LocalDate.ofEpochDay(jd.toEpochDay()))
        }
        let iso = LocalDate.of(prolepticYear, month, dayOfMonth)
        if (iso.isBefore(BritishCutoverChronology.CUTOVER)) {
            let jd = JulianDate.of(prolepticYear, month, dayOfMonth)
            return BritishCutoverDate(LocalDate.ofEpochDay(jd.toEpochDay()))
        }
        return BritishCutoverDate(iso)
    }

    /**
     * 返回所属历法。
     * @return 历法
     */
    override public func getChronology(): Chronology {
        return BritishCutoverChronology.INSTANCE
    }

    /**
     * 返回纪元（切换前取儒略历纪元）。
     * @return 纪元
     */
    override public func getEra(): Era {
        if (this.isBeforeCutover()) {
            let jd = this.asJulian()
            return jd.getEra()
        }
        return JulianEra.AD
    }

    /**
     * 返回推定年份（切换前取儒略历年份）。
     * @return 年
     */
    override public func getProlepticYear(): Int32 {
        if (this.isBeforeCutover()) {
            return this.asJulian().getProlepticYear()
        }
        return this.isoDate.getYear()
    }

    /**
     * 返回月份（切换前取儒略历月份）。
     * @return 月
     */
    public func getMonth(): Int32 {
        if (this.isBeforeCutover()) {
            return this.asJulian().getMonth()
        }
        return this.isoDate.getMonthValue()
    }

    /**
     * 返回日（切换前取儒略历日）。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        if (this.isBeforeCutover()) {
            return this.asJulian().getDayOfMonth()
        }
        return this.isoDate.getDayOfMonth()
    }

    /**
     * 返回年内第几天；切换年需减去跳过的 11 天。
     * @return 年内第几天
     */
    override public func getDayOfYear(): Int32 {
        if (this.isBeforeCutover()) {
            return this.asJulian().getDayOfYear()
        }
        if (this.isoDate.getYear() == 1752) {
            return this.isoDate.getDayOfYear() - 11
        }
        return this.isoDate.getDayOfYear()
    }

    /**
     * 返回对齐周内星期序号；切换月公历侧需按有效日序号（减去跳过的 11 天）计算。
     * @return 序号
     */
    public override func getAlignedDayOfWeekInMonth(): Int32 {
        if (this.isCutoverMonth() && !this.isBeforeCutover()) {
            let isoDay = this.isoDate.getDayOfMonth()
            return ((isoDay - 1 - BritishCutoverChronology.CUTOVER_DAYS) % 7) + 1
        }
        return super.getAlignedDayOfWeekInMonth()
    }

    /**
     * 返回月内对齐周序号；切换月公历侧按有效日序号计算（1-3）。
     * @return 周序号
     */
    public override func getAlignedWeekOfMonth(): Int32 {
        if (this.isCutoverMonth() && !this.isBeforeCutover()) {
            let isoDay = this.isoDate.getDayOfMonth()
            return ((isoDay - 1 - BritishCutoverChronology.CUTOVER_DAYS) / 7) + 1
        }
        return super.getAlignedWeekOfMonth()
    }

    /**
     * 返回当月天数（切换前取儒略历）。
     * @return 天数
     */
    override public func lengthOfMonth(): Int32 {
        if (this.isoDate.getYear() == BritishCutoverChronology.CUTOVER_YEAR &&
            this.isoDate.getMonthValue() == 9) {
            return 19
        }
        if (this.isBeforeCutover()) {
            return this.asJulian().lengthOfMonth()
        }
        return this.isoDate.lengthOfMonth()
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
            let maxD: Int32 = if (BritishCutoverChronology.INSTANCE.isLeapYear(Int64(year))) { 29 } else { 28 }
            if (d > maxD) {
                d = maxD
            }
        } else if (month == 4 || month == 6 || month == 9 || month == 11) {
            if (d > 30) {
                d = 30
            }
        }
        return BritishCutoverDate.of(year, month, d)
    }

    /**
     * 返回全年天数；切换年为 355 天。
     * @return 天数
     */
    override public func lengthOfYear(): Int32 {
        if (this.isCutoverYear()) {
            return 355
        }
        if (this.isBeforeCutover()) {
            return this.asJulian().lengthOfYear()
        }
        return this.isoDate.lengthOfYear()
    }

    /**
     * 判断是否为闰年。
     * @return 闰年返回 true
     */
    override public func isLeapYear(): Bool {
        return BritishCutoverChronology.INSTANCE.isLeapYear(Int64(this.getProlepticYear()))
    }

    /**
     * 返回历元日。
     * @return 历元日
     */
    override public func toEpochDay(): Int64 {
        return this.isoDate.toEpochDay()
    }

    /**
     * 返回文本表示。
     * @return 文本
     */
    public override func toString(): String {
        return "BritishCutover " + this.getProlepticYear().toString() + "-" + this.getMonth().toString() + "-" + this.getDayOfMonth().toString()
    }

    /**
     * 返回当前日期。
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(): BritishCutoverDate {
        let t = BritishCutoverChronology.INSTANCE.dateNow()
        match (t as BritishCutoverDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain BritishCutoverDate")
    }
    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return BritishCutoverDate
     * @throws DateTimeException 当无法取得日期时
     */
    public static func now(zone: ZoneId): BritishCutoverDate {
        let t = BritishCutoverChronology.INSTANCE.dateNow(zone)
        match (t as BritishCutoverDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain BritishCutoverDate")
    }

    /**
     * 从时间访问对象按历元日转换。
     * @param temporal 时间访问对象
     * @return 日期
     * @throws DateTimeException 当无法取得日期时
     */
    public static func from(temporal: TemporalAccessor): BritishCutoverDate {
        let ed = temporal.getLong(ChronoField.EPOCH_DAY)
        let t = BritishCutoverChronology.INSTANCE.dateEpochDay(ed)
        match (t as BritishCutoverDate) {
            case Some(x) => return x
            case None => ()
        }
        throw DateTimeException("Could not obtain BritishCutoverDate")
    }

    /**
     * 判断是否为切换月（1752 年 9 月切换点之后）。
     * @return 是切换月返回 true
     */
    func isCutoverMonth(): Bool {
        return this.isoDate.getYear() == BritishCutoverChronology.CUTOVER_YEAR &&
            this.isoDate.getMonthValue() == 9 &&
            this.isoDate.getDayOfMonth() > BritishCutoverChronology.CUTOVER_DAYS
    }

    /**
     * 返回月内对齐周的取值范围（切换月仅 3 周）。
     * @return 范围
     */
    func rangeAlignedWeekOfMonth(): ValueRange {
        if (this.isCutoverMonth()) {
            return ValueRange.of(1, 3)
        }
        let mx: Int64 = if (this.getMonth() == 2 && !this.isLeapYear()) { 4 } else { 5 }
        return ValueRange.of(1, mx)
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 范围
     */
    public override func range(field: TemporalField): ValueRange {
        match (field as ChronoField) {
            case Some(cf) => this.rangeChrono(cf)
            case None => this.getChronology().range(field)
        }
    }

    /**
     * 计算标准日期字段在切换历法下的取值范围。
     * @param cf 标准字段
     * @return 范围
     */
    public func rangeChrono(cf: ChronoField): ValueRange {
        let tg = cf.getTag()
        if (tg == 18) {
            if (this.isCutoverMonth()) {
                return ValueRange.of(1, 30)
            }
            return ValueRange.of(1, Int64(this.lengthOfMonth()))
        }
        if (tg == 19) {
            return ValueRange.of(1, Int64(this.lengthOfYear()))
        }
        if (tg == 21) {
            return this.rangeAlignedWeekOfMonth()
        }
        if (tg == 22) {
            if (this.isCutoverYear()) {
                return ValueRange.of(1, 51)
            }
            return ChronoField.ALIGNED_WEEK_OF_YEAR.range()
        }
        return this.getChronology().range(cf)
    }
}
