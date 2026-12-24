package threeten4cj.time

import std.convert.*

/**
 * 年份与季度的组合，例如 {@code 2024-Q1}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.YearQuarter}。本类为不可变值类型，
 * 实现 [Temporal]、[TemporalAdjuster]；季度由 [Quarter] 表达。提供字段读写、按年/季度的
 * 算术、比较、格式化，以及季度内取日、季度末日期、闰年判断等操作。
 */
public class YearQuarter <: ToString & Temporal & TemporalAdjuster {

    // 年份
    var year: Int32
    // 季度
    var quarter: Quarter

    init(year: Int32, quarter: Quarter) {
        this.year = year
        this.quarter = quarter
    }

    /**
     * 按年份与季度枚举创建。
     * @param year 年
     * @param quarter 季度
     * @return 对应的年-季度
     */
    public static func of(year: Int32, quarter: Quarter): YearQuarter {
        return YearQuarter(year, quarter)
    }

    /**
     * 按年份与季度数值（1-4）创建。
     * @param year 年
     * @param quarter 季度数值
     * @return 对应的年-季度
     */
    public static func of(year: Int32, quarter: Int32): YearQuarter {
        return YearQuarter(year, Quarter.of(quarter))
    }

    /**
     * 返回当前年-季度（当前实现基于固定日期）。
     * @return 年-季度
     */
    public static func now(): YearQuarter {
        return YearQuarter.from(LocalDate.now())
    }

    /**
     * 以指定时区的当前年-季度创建。
     * @param zone 时区
     * @return 年-季度
     */
    public static func now(zone: ZoneId): YearQuarter {
        return YearQuarter.from(LocalDate.now(zone))
    }

    /**
     * 将 {@code YYYY-Qn} 文本解析为年-季度。
     * @param text 待解析文本
     * @return 对应的年-季度
     * @throws DateTimeParseException 当格式不正确时
     */
    /**
     * 使用指定格式化器解析文本。
     *
     * 与上游一致：文本先交由 `formatter` 解析，再从其字段构造结果。
     * 注意本库的 `DateTimeFormatter` 尚不能表达"季度"字段，
     * 因此只有当 `formatter` 能解析出所需字段时才成功。
     * @param text 文本
     * @param formatter 格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当 formatter 无法解析该文本时
     */
    public static func parse(text: String, formatter: DateTimeFormatter): YearQuarter {
        return YearQuarter.from(formatter.parse(text))
    }
    public static func parse(text: String): YearQuarter {
        if (text.size < 6) {
            throw DateTimeParseException("Invalid year-quarter format", text, 0)
        }
        let qIdx = text.indexOf("-Q")
        match (qIdx) {
            case Some(idx) =>
                let yearStr = text[0..idx]
                let qStr = text[idx + 2..text.size]
                let year = Int32.parse(yearStr)
                let q = Int32.parse(qStr)
                return YearQuarter.of(year, q)
            case None =>
                throw DateTimeParseException("Invalid year-quarter format", text, 0)
        }
    }

    /**
     * 从时间访问对象读取年、月并换算季度构造。
     * @param temporal 时间访问对象
     * @return 对应的年-季度
     * @throws DateTimeException 当缺少年、月字段时
     */
    public static func from(temporal: TemporalAccessor): YearQuarter {
        let same = temporal as YearQuarter
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.YEAR) &&
            temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
            let y = Int32(temporal.getLong(ChronoField.YEAR))
            let m = Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR))
            return YearQuarter.of(y, (m - 1) / 3 + 1)
        }
        throw DateTimeException("Unable to obtain YearQuarter from TemporalAccessor")
    }

    /**
     * 返回年份。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.year
    }

    /**
     * 返回季度枚举。
     * @return 季度
     */
    public func getQuarter(): Quarter {
        return this.quarter
    }

    /**
     * 返回季度数值（1-4）。
     * @return 季度数值
     */
    public func getQuarterValue(): Int32 {
        return this.quarter.getValue()
    }

    /**
     * 判断所在年份是否为闰年。
     * @return 闰年返回 true
     */
    public func isLeapYear(): Bool {
        return LocalDate.isLeapYear(this.year)
    }

    /**
     * 返回季度的天数。
     * @return 天数
     */
    public func lengthOfQuarter(): Int32 {
        return this.quarter.length(this.isLeapYear())
    }

    /**
     * 返回季度内第 {@code dayOfQuarter} 天对应的日期。
     * @param dayOfQuarter 季度内第几天
     * @return 对应的日期
     * @throws DateTimeException 当序号超出季度天数时
     */
    public func atDay(dayOfQuarter: Int32): LocalDate {
        var remaining = dayOfQuarter
        var month = this.quarter.firstMonth().getValue()
        while (month <= this.quarter.lastMonth().getValue()) {
            let monthLen = Month.of(month).length(this.isLeapYear())
            if (remaining <= monthLen) {
                return LocalDate.of(this.year, month, remaining)
            }
            remaining = remaining - monthLen
            month = month + 1
        }
        throw DateTimeException("Invalid day of quarter: " + dayOfQuarter.toString())
    }

    /**
     * 返回季度最后一天的日期。
     * @return 季度末日期
     */
    public func atEndOfQuarter(): LocalDate {
        let lastMonth = this.quarter.lastMonth()
        return LocalDate.of(this.year, lastMonth.getValue(), lastMonth.length(this.isLeapYear()))
    }

    /**
     * 更换年份，返回新对象。
     * @param year 新年
     * @return 调整后的年-季度
     */
    public func withYear(year: Int32): YearQuarter {
        return YearQuarter(year, this.quarter)
    }

    /**
     * 更换季度，返回新对象。
     * @param quarter 新季度
     * @return 调整后的年-季度
     */
    public func withQuarter(quarter: Quarter): YearQuarter {
        return YearQuarter(this.year, quarter)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的年-季度
     */
    public func plusYears(years: Int64): YearQuarter {
        return YearQuarter(this.year + Int32(years), this.quarter)
    }

    /**
     * 返回加上指定季度数后的结果（按年循环）。
     * @param quarters 季度数，可为负
     * @return 调整后的年-季度
     */
    public func plusQuarters(quarters: Int64): YearQuarter {
        let totalQuarters = Int64(this.year) * 4 + Int64(this.quarter.getValue() - 1) + quarters
        let newYear = Int32(floorDiv(totalQuarters, 4))
        let newQuarter = Int32(floorMod(totalQuarters, 4)) + 1
        return YearQuarter(newYear, Quarter.of(newQuarter))
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数
     * @return 调整后的年-季度
     */
    public func minusYears(years: Int64): YearQuarter {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定季度数后的结果。
     * @param quarters 季度数
     * @return 调整后的年-季度
     */
    public func minusQuarters(quarters: Int64): YearQuarter {
        return this.plusQuarters(-quarters)
    }

    /**
     * 判断是否晚于另一对象。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: YearQuarter): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一对象。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: YearQuarter): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 比较两个对象（先比年、再比季度）。
     * @param other 比较对象
     * @return 比较差值
     */
    public func compareTo(other: YearQuarter): Int32 {
        let cmp = this.year - other.year
        if (cmp != 0) { return cmp }
        return this.quarter.getValue() - other.quarter.getValue()
    }

    /**
     * 判断是否支持指定字段（年、年中季度）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == "YEAR" || field.name() == "QUARTER_OF_YEAR"
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 取值范围
     */
    public func range(field: TemporalField): ValueRange {
        return field.range()
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func get(field: TemporalField): Int32 {
        if (field.name() == "YEAR") { return this.year }
        if (field.name() == "QUARTER_OF_YEAR") { return this.quarter.getValue() }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 返回指定字段的 64 位整数值。
     * @param field 字段
     * @return 字段值
     */
    public func getLong(field: TemporalField): Int64 {
        return Int64(this.get(field))
    }

    /**
     * 按指定查询对象查询。
     * @param query 查询对象
     * @return 查询结果
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 调整目标时间对象（当前实现原样返回）。
     * @param temporal 待调整对象
     * @return 调整后的对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        let oldYear = Int64(temporal.get(ChronoField.YEAR))
        let oldMoy = Int64(temporal.get(ChronoField.MONTH_OF_YEAR))
        let oldPQ = oldYear * 4 + (oldMoy - 1) / 3
        let newPQ = Int64(this.year) * 4 + Int64(this.quarter.getValue() - 1)
        let quarterDiff = newPQ - oldPQ
        return temporal.plusUnit(quarterDiff * 3, ChronoUnit.MONTHS)
    }

    /**
     * 判断两个对象是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: YearQuarter): Bool {
        return this.year == other.year && this.quarter.getValue() == other.quarter.getValue()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.year) * 10 + Int64(this.quarter.getValue())
    }

    /**
     * 返回所在年份的天数。
     * @return 天数
     */
    public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 判断季度内日期序号是否有效。
     * @param dayOfQuarter 季度内第几天
     * @return 有效返回 true
     */
    public func isValidDay(dayOfQuarter: Int32): Bool {
        return dayOfQuarter >= 1 && dayOfQuarter <= this.lengthOfQuarter()
    }

    /**
     * 返回与另一对象相差的季度数。
     * @param other 比较对象
     * @return 季度数
     */
    public func quartersUntil(other: YearQuarter): Int64 {
        return (Int64(other.year) - Int64(this.year)) * 4 +
            Int64(other.quarter.getValue() - this.quarter.getValue())
    }

    /**
     * 判断是否支持指定单位（年、季度）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return unit.name() == ChronoUnit.YEARS.name() || unit.name() == "QuarterYears"
    }

    /**
     * 使用调整器调整。
     * @param adjuster 调整器
     * @return 调整后的年-季度
     * @throws DateTimeException 当结果不是 YearQuarter 时
     */
    public func `with`(adjuster: TemporalAdjuster): YearQuarter {
        let r = adjuster.adjustInto(this)
        let res = r as YearQuarter
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Adjuster result is not YearQuarter")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的年-季度
     * @throws DateTimeException 当结果不是 YearQuarter 时
     */
    public func `with`(field: TemporalField, newValue: Int64): YearQuarter {
        if (field.name() == ChronoField.YEAR.name()) {
            return this.withYear(Int32(newValue))
        }
        if (field.name() == "QUARTER_OF_YEAR") {
            return this.withQuarter(Quarter.of(Int32(newValue)))
        }
        let r = field.adjustInto(this, newValue)
        let res = r as YearQuarter
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Field result is not YearQuarter")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的时间
     */
    public func withField(field: TemporalField, newValue: Int64): Temporal {
        return this.`with`(field, newValue)
    }

    /**
     * 加上指定时间量。
     * @param amount 时间量
     * @return 调整后的年-季度
     * @throws DateTimeException 当结果不是 YearQuarter 时
     */
    public func plus(amount: TemporalAmount): YearQuarter {
        let r = amount.addTo(this)
        let res = r as YearQuarter
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearQuarter")
        }
    }

    /**
     * 减去指定时间量。
     * @param amount 时间量
     * @return 调整后的年-季度
     * @throws DateTimeException 当结果不是 YearQuarter 时
     */
    public func minus(amount: TemporalAmount): YearQuarter {
        let r = amount.subtractFrom(this)
        let res = r as YearQuarter
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearQuarter")
        }
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位（年、季度）
     * @return 调整后的年-季度
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plus(amountToAdd: Int64, unit: TemporalUnit): YearQuarter {
        if (unit.name() == ChronoUnit.YEARS.name()) {
            return this.plusYears(amountToAdd)
        }
        if (unit.name() == "QuarterYears") {
            return this.plusQuarters(amountToAdd)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的年-季度
     */
    public func minus(amountToSubtract: Int64, unit: TemporalUnit): YearQuarter {
        return this.plus(-amountToSubtract, unit)
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位
     * @return 调整后的时间
     */
    public func plusUnit(amountToAdd: Int64, unit: TemporalUnit): Temporal {
        return this.plus(amountToAdd, unit)
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的时间
     */
    public func minusUnit(amountToSubtract: Int64, unit: TemporalUnit): Temporal {
        return this.minus(amountToSubtract, unit)
    }

    /**
     * 计算到另一时间按指定单位的数量。
     * @param endExclusive 结束时间（不含）
     * @param unit 单位（季度、年）
     * @return 数量
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = YearQuarter.from(endExclusive)
        let quarters = this.quartersUntil(end)
        if (unit.name() == "QuarterYears") {
            return quarters
        }
        if (unit.name() == ChronoUnit.YEARS.name()) {
            return quarters / 4
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 按指定格式化器格式化。
     * @param formatter 格式化器
     * @return 文本
     */
    public func format(formatter: DateTimeFormatter): String {
        return formatter.format(this)
    }

    /**
     * 返回 {@code YYYY-Qn} 文本。
     * @return 年-季度文本
     */
    public func toString(): String {
        return this.year.toString() + "-Q" + this.quarter.getValue().toString()
    }
}
