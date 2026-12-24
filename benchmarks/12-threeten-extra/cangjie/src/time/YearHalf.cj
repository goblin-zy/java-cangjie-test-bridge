package threeten4cj.time

import std.convert.*

/**
 * 年份与半年的组合，例如 {@code 2024-H1}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.YearHalf}。本类为不可变值类型，
 * 实现 [Temporal]、[TemporalAdjuster]；半年由 [Half] 表达（H1 为 1-6 月，H2 为 7-12 月）。
 * 提供字段读写、按年/半年的算术、比较、格式化，以及半年内取日、半年末日期、闰年判断等操作。
 */
public class YearHalf <: ToString & Temporal & TemporalAdjuster {

    // 年份
    var year: Int32
    // 半年
    var half: Half

    init(year: Int32, half: Half) {
        this.year = year
        this.half = half
    }

    /**
     * 按年份与半年枚举创建。
     * @param year 年
     * @param half 半年
     * @return 对应的年-半年
     */
    public static func of(year: Int32, half: Half): YearHalf {
        return YearHalf(year, half)
    }

    /**
     * 按年份与半年数值（1-2）创建。
     * @param year 年
     * @param half 半年数值
     * @return 对应的年-半年
     */
    public static func of(year: Int32, half: Int32): YearHalf {
        return YearHalf(year, Half.of(half))
    }

    /**
     * 返回当前年-半年（当前实现基于固定日期）。
     * @return 年-半年
     */
    public static func now(): YearHalf {
        return YearHalf.from(LocalDate.now())
    }

    /**
     * 以指定时区的当前年-半年创建。
     * @param zone 时区
     * @return 年-半年
     */
    public static func now(zone: ZoneId): YearHalf {
        return YearHalf.from(LocalDate.now(zone))
    }

    /**
     * 将 {@code YYYY-Hn} 文本解析为年-半年。
     * @param text 待解析文本
     * @return 对应的年-半年
     * @throws DateTimeParseException 当格式不正确时
     */
    /**
     * 使用指定格式化器解析文本。
     *
     * 与上游一致：文本先交由 `formatter` 解析，再从其字段构造结果。
     * 注意本库的 `DateTimeFormatter` 尚不能表达"半年"字段，
     * 因此只有当 `formatter` 能解析出所需字段时才成功。
     * @param text 文本
     * @param formatter 格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当 formatter 无法解析该文本时
     */
    public static func parse(text: String, formatter: DateTimeFormatter): YearHalf {
        return YearHalf.from(formatter.parse(text))
    }
    public static func parse(text: String): YearHalf {
        if (text.size < 6) {
            throw DateTimeParseException("Invalid year-half format", text, 0)
        }
        let hIdx = text.indexOf("-H")
        match (hIdx) {
            case Some(idx) =>
                let yearStr = text[0..idx]
                let hStr = text[idx + 2..text.size]
                let year = Int32.parse(yearStr)
                let h = Int32.parse(hStr)
                return YearHalf.of(year, h)
            case None =>
                throw DateTimeParseException("Invalid year-half format", text, 0)
        }
    }

    /**
     * 从时间访问对象读取年、月并换算半年构造。
     * @param temporal 时间访问对象
     * @return 对应的年-半年
     * @throws DateTimeException 当缺少年、月字段时
     */
    public static func from(temporal: TemporalAccessor): YearHalf {
        let same = temporal as YearHalf
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.YEAR) &&
            temporal.isSupported(ChronoField.MONTH_OF_YEAR)) {
            let y = Int32(temporal.getLong(ChronoField.YEAR))
            let m = Int32(temporal.getLong(ChronoField.MONTH_OF_YEAR))
            let h: Int32 = if (m <= 6) { 1 } else { 2 }
            return YearHalf.of(y, h)
        }
        throw DateTimeException("Unable to obtain YearHalf from TemporalAccessor")
    }

    /**
     * 返回年份。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.year
    }

    /**
     * 返回半年枚举。
     * @return 半年
     */
    public func getHalf(): Half {
        return this.half
    }

    /**
     * 返回半年数值（1-2）。
     * @return 半年数值
     */
    public func getHalfValue(): Int32 {
        return this.half.getValue()
    }

    /**
     * 判断所在年份是否为闰年。
     * @return 闰年返回 true
     */
    public func isLeapYear(): Bool {
        return LocalDate.isLeapYear(this.year)
    }

    /**
     * 返回半年的天数（累加所含月份）。
     * @return 天数
     */
    public func lengthOfHalf(): Int32 {
        var total: Int32 = 0
        var m = this.half.startMonth()
        while (m <= this.half.endMonth()) {
            total = total + Month.of(m).length(this.isLeapYear())
            m = m + 1
        }
        return total
    }

    /**
     * 返回半年内第 {@code dayOfHalf} 天对应的日期。
     * @param dayOfHalf 半年内第几天
     * @return 对应的日期
     * @throws DateTimeException 当序号超出半年天数时
     */
    public func atDay(dayOfHalf: Int32): LocalDate {
        var remaining = dayOfHalf
        var month = this.half.startMonth()
        while (month <= this.half.endMonth()) {
            let monthLen = Month.of(month).length(this.isLeapYear())
            if (remaining <= monthLen) {
                return LocalDate.of(this.year, month, remaining)
            }
            remaining = remaining - monthLen
            month = month + 1
        }
        throw DateTimeException("Invalid day of half: " + dayOfHalf.toString())
    }

    /**
     * 返回半年最后一天的日期。
     * @return 半年末日期
     */
    public func atEndOfHalf(): LocalDate {
        let lastMonth = this.half.endMonth()
        return LocalDate.of(this.year, lastMonth, Month.of(lastMonth).length(this.isLeapYear()))
    }

    /**
     * 更换年份，返回新对象。
     * @param year 新年
     * @return 调整后的年-半年
     */
    public func withYear(year: Int32): YearHalf {
        return YearHalf(year, this.half)
    }

    /**
     * 更换半年，返回新对象。
     * @param half 新半年
     * @return 调整后的年-半年
     */
    public func withHalf(half: Half): YearHalf {
        return YearHalf(this.year, half)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的年-半年
     */
    public func plusYears(years: Int64): YearHalf {
        return YearHalf(this.year + Int32(years), this.half)
    }

    /**
     * 返回加上指定半年数后的结果（按年循环）。
     * @param halves 半年数，可为负
     * @return 调整后的年-半年
     */
    public func plusHalves(halves: Int64): YearHalf {
        let totalHalves = Int64(this.year) * 2 + Int64(this.half.getValue() - 1) + halves
        let newYear = Int32(floorDiv(totalHalves, 2))
        let newHalf = Int32(floorMod(totalHalves, 2)) + 1
        return YearHalf(newYear, Half.of(newHalf))
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数
     * @return 调整后的年-半年
     */
    public func minusYears(years: Int64): YearHalf {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定半年数后的结果。
     * @param halves 半年数
     * @return 调整后的年-半年
     */
    public func minusHalves(halves: Int64): YearHalf {
        return this.plusHalves(-halves)
    }

    /**
     * 判断是否晚于另一对象。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: YearHalf): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一对象。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: YearHalf): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 比较两个对象（先比年、再比半年）。
     * @param other 比较对象
     * @return 比较差值
     */
    public func compareTo(other: YearHalf): Int32 {
        let cmp = this.year - other.year
        if (cmp != 0) { return cmp }
        return this.half.getValue() - other.half.getValue()
    }

    /**
     * 判断是否支持指定字段（年、年中半年）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == "YEAR" || field.name() == "HALF_OF_YEAR"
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
        if (field.name() == "HALF_OF_YEAR") { return this.half.getValue() }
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
        let oldPH = oldYear * 2 + (oldMoy - 1) / 6
        let newPH = Int64(this.year) * 2 + Int64(this.half.getValue() - 1)
        let halfDiff = newPH - oldPH
        return temporal.plusUnit(halfDiff * 6, ChronoUnit.MONTHS)
    }

    /**
     * 判断两个对象是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: YearHalf): Bool {
        return this.year == other.year && this.half.getValue() == other.half.getValue()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.year) * 10 + Int64(this.half.getValue())
    }

    /**
     * 返回所在年份的天数。
     * @return 天数
     */
    public func lengthOfYear(): Int32 {
        return if (this.isLeapYear()) { 366 } else { 365 }
    }

    /**
     * 判断半年内日期序号是否有效。
     * @param dayOfHalf 半年内第几天
     * @return 有效返回 true
     */
    public func isValidDay(dayOfHalf: Int32): Bool {
        return dayOfHalf >= 1 && dayOfHalf <= this.lengthOfHalf()
    }

    /**
     * 返回与另一对象相差的半年数。
     * @param other 比较对象
     * @return 半年数
     */
    public func halvesUntil(other: YearHalf): Int64 {
        return (Int64(other.year) - Int64(this.year)) * 2 +
            Int64(other.half.getValue() - this.half.getValue())
    }

    /**
     * 判断是否支持指定单位（年、半年）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return unit.name() == ChronoUnit.YEARS.name() || unit.name() == "HalfYears"
    }

    /**
     * 使用调整器调整。
     * @param adjuster 调整器
     * @return 调整后的年-半年
     * @throws DateTimeException 当结果不是 YearHalf 时
     */
    public func `with`(adjuster: TemporalAdjuster): YearHalf {
        let r = adjuster.adjustInto(this)
        let res = r as YearHalf
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Adjuster result is not YearHalf")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的年-半年
     * @throws DateTimeException 当结果不是 YearHalf 时
     */
    public func `with`(field: TemporalField, newValue: Int64): YearHalf {
        if (field.name() == ChronoField.YEAR.name()) {
            return this.withYear(Int32(newValue))
        }
        if (field.name() == "HALF_OF_YEAR") {
            return this.withHalf(Half.of(Int32(newValue)))
        }
        let r = field.adjustInto(this, newValue)
        let res = r as YearHalf
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Field result is not YearHalf")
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
     * @return 调整后的年-半年
     * @throws DateTimeException 当结果不是 YearHalf 时
     */
    public func plus(amount: TemporalAmount): YearHalf {
        let r = amount.addTo(this)
        let res = r as YearHalf
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearHalf")
        }
    }

    /**
     * 减去指定时间量。
     * @param amount 时间量
     * @return 调整后的年-半年
     * @throws DateTimeException 当结果不是 YearHalf 时
     */
    public func minus(amount: TemporalAmount): YearHalf {
        let r = amount.subtractFrom(this)
        let res = r as YearHalf
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearHalf")
        }
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位（年、半年）
     * @return 调整后的年-半年
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plus(amountToAdd: Int64, unit: TemporalUnit): YearHalf {
        if (unit.name() == ChronoUnit.YEARS.name()) {
            return this.plusYears(amountToAdd)
        }
        if (unit.name() == "HalfYears") {
            return this.plusHalves(amountToAdd)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的年-半年
     */
    public func minus(amountToSubtract: Int64, unit: TemporalUnit): YearHalf {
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
     * @param unit 单位（半年、年）
     * @return 数量
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = YearHalf.from(endExclusive)
        let halves = this.halvesUntil(end)
        if (unit.name() == "HalfYears") {
            return halves
        }
        if (unit.name() == ChronoUnit.YEARS.name()) {
            return halves / 2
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
     * 返回 {@code YYYY-Hn} 文本。
     * @return 年-半年文本
     */
    public func toString(): String {
        return this.year.toString() + "-H" + this.half.getValue().toString()
    }
}
