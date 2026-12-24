package threeten4cj.time

import std.convert.*

/**
 * ISO-8601 周年与周数的组合，例如 {@code 2024-W01}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.YearWeek}。本类为不可变值类型，
 * 实现 [Temporal]、[TemporalAdjuster]。遵循 ISO-8601 周历：周一为一周起始，第一周为含
 * 当年第一个周四的那一周，因此一个周年可能有 52 或 53 周。提供字段读写、按年/周的算术、
 * 比较、格式化，以及周内取日、53 周年判断等操作。
 */
public class YearWeek <: ToString & Temporal & TemporalAdjuster {

    // 周年
    var year: Int32
    // 周数（1-53）
    var week: Int32

    init(year: Int32, week: Int32) {
        this.year = year
        this.week = week
    }

    /**
     * 按周年与周数创建。
     * @param year 周年
     * @param week 周数（1-53）
     * @return 对应的年-周
     * @throws DateTimeException 当周数越界时
     */
    public static func of(year: Int32, week: Int32): YearWeek {
        if (week < 1 || week > 53) {
            throw DateTimeException("Invalid value for week: " + week.toString())
        }
        var adjustedYear = year
        var adjustedWeek = week
        if (week == 53 && YearWeek.weekRange(year) < 53) {
            adjustedWeek = 1
            adjustedYear = year + 1
        }
        return YearWeek(adjustedYear, adjustedWeek)
    }

    // 该周年的周数（52 或 53）：1-1 为周四，或闰年 1-1 为周三时有 53 周
    static func weekRange(weekBasedYear: Int32): Int32 {
        let jan1 = LocalDate.of(weekBasedYear, 1, 1)
        let dow = jan1.getDayOfWeek().getValue()
        let leap = (weekBasedYear % 4 == 0 && weekBasedYear % 100 != 0) || weekBasedYear % 400 == 0
        if (dow == 4 || (dow == 3 && leap)) {
            return 53
        }
        return 52
    }

    /**
     * 返回周年。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.year
    }

    /**
     * 返回周数。
     * @return 周
     */
    public func getWeek(): Int32 {
        return this.week
    }

    /**
     * 判断该周年是否有 53 周（以 12 月 28 日所在周判断）。
     * @return 53 周年返回 true
     */
    public func is53WeekYear(): Bool {
        return YearWeek.weekRange(this.year) == 53
    }

    /**
     * 返回该周年的天数（364 或 371）。
     * @return 天数
     */
    public func lengthOfYear(): Int32 {
        return if (this.is53WeekYear()) { 371 } else { 364 }
    }

    /**
     * 返回本周指定星期对应的日期。
     * @param dayOfWeek 星期
     * @return 对应的日期
     */
    public func atDay(dayOfWeek: DayOfWeek): LocalDate {
        let jan4 = LocalDate.of(this.year, 1, 4)
        let jan4Dow = jan4.getDayOfWeek().getValue()
        let firstMonday = jan4.minusDays(Int64(jan4Dow - 1))
        return firstMonday.plusWeeks(Int64(this.week - 1)).plusDays(Int64(dayOfWeek.getValue() - 1))
    }

    /**
     * 返回本周周一的日期。
     * @return 周一日期
     */
    public func atMonday(): LocalDate {
        return this.atDay(DayOfWeek.MONDAY)
    }

    /**
     * 返回本周周日的日期。
     * @return 周日日期
     */
    public func atSunday(): LocalDate {
        return this.atDay(DayOfWeek.SUNDAY)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的年-周
     */
    public func plusYears(years: Int64): YearWeek {
        return YearWeek(this.year + Int32(years), this.week)
    }

    /**
     * 返回加上指定周数后的结果（以周一日期推算，自动处理跨年）。
     * @param weeks 周数，可为负
     * @return 调整后的年-周
     */
    public func plusWeeks(weeks: Int64): YearWeek {
        let date = this.atMonday().plusWeeks(weeks)
        return YearWeek.from(date)
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数
     * @return 调整后的年-周
     */
    public func minusYears(years: Int64): YearWeek {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定周数后的结果。
     * @param weeks 周数
     * @return 调整后的年-周
     */
    public func minusWeeks(weeks: Int64): YearWeek {
        return this.plusWeeks(-weeks)
    }

    /**
     * 更换周年，返回新对象。
     * @param year 新年
     * @return 调整后的年-周
     */
    public func withYear(year: Int32): YearWeek {
        if (this.week == 53 && YearWeek.weekRange(year) < 53) {
            return YearWeek(year, 52)
        }
        return YearWeek(year, this.week)
    }

    /**
     * 更换周数，返回新对象。
     * @param week 新周
     * @return 调整后的年-周
     */
    public func withWeek(week: Int32): YearWeek {
        return YearWeek(this.year, week)
    }

    /**
     * 判断是否晚于另一对象。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: YearWeek): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一对象。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: YearWeek): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 比较两个对象（先比年、再比周）。
     * @param other 比较对象
     * @return 比较差值
     */
    public func compareTo(other: YearWeek): Int32 {
        let cmp = this.year - other.year
        if (cmp != 0) { return cmp }
        return this.week - other.week
    }

    /**
     * 判断两个对象是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: YearWeek): Bool {
        return this.year == other.year && this.week == other.week
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.year) * 100 + Int64(this.week)
    }

    /**
     * 返回当前年-周（当前实现基于固定日期）。
     * @return 年-周
     */
    public static func now(): YearWeek {
        return YearWeek.from(LocalDate.now())
    }

    /**
     * 以指定时区的当前年-周创建。
     * @param zone 时区
     * @return 年-周
     */
    public static func now(zone: ZoneId): YearWeek {
        return YearWeek.from(LocalDate.now(zone))
    }

    /**
     * 将 {@code YYYY-Www} 文本解析为年-周。
     * @param text 待解析文本
     * @return 对应的年-周
     * @throws DateTimeParseException 当格式不正确时
     */
    /**
     * 使用指定格式化器解析文本。
     *
     * 与上游一致：文本先交由 `formatter` 解析，再从其字段构造结果。
     * 注意本库的 `DateTimeFormatter` 尚不能表达"基于周的年份/周"字段，
     * 因此只有当 `formatter` 能解析出所需字段时才成功。
     * @param text 文本
     * @param formatter 格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当 formatter 无法解析该文本时
     */
    public static func parse(text: String, formatter: DateTimeFormatter): YearWeek {
        return YearWeek.from(formatter.parse(text))
    }
    public static func parse(text: String): YearWeek {
        if (text.size < 7) {
            throw DateTimeParseException("Invalid year-week format", text, 0)
        }
        let wIdx = text.indexOf("-W")
        match (wIdx) {
            case Some(idx) =>
                let yearStr = text[0..idx]
                let wStr = text[idx + 2..text.size]
                let year = Int32.parse(yearStr)
                let w = Int32.parse(wStr)
                return YearWeek.of(year, w)
            case None =>
                throw DateTimeParseException("Invalid year-week format", text, 0)
        }
    }

    /**
     * 从时间访问对象读取日期，按 ISO 周年规则换算周年与周数。
     * @param temporal 时间访问对象
     * @return 对应的年-周
     * @throws DateTimeException 当缺少历元日字段时
     */
    public static func from(temporal: TemporalAccessor): YearWeek {
        let same = temporal as YearWeek
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.EPOCH_DAY)) {
            let date = LocalDate.ofEpochDay(temporal.getLong(ChronoField.EPOCH_DAY))
            let dow = date.getDayOfWeek().getValue()
            // 取本周周四，它决定所属周年
            let thursday = date.plusDays(Int64(4 - dow))
            let yr = thursday.getYear()
            let jan4 = LocalDate.of(yr, 1, 4)
            let jan4Dow = jan4.getDayOfWeek().getValue()
            let firstMonday = jan4.minusDays(Int64(jan4Dow - 1))
            let wk = Int32((thursday.toEpochDay() - firstMonday.toEpochDay()) / 7) + 1
            return YearWeek.of(yr, wk)
        }
        throw DateTimeException("Unable to obtain YearWeek from TemporalAccessor")
    }

    /**
     * 判断是否支持指定字段（年、年中对齐周）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == "YEAR" || field.name() == "ALIGNED_WEEK_OF_YEAR"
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
        if (field.name() == "ALIGNED_WEEK_OF_YEAR") { return this.week }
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
        return temporal
    }

    /**
     * 返回与另一对象相差的周数（按各自周一推算）。
     * @param other 比较对象
     * @return 周数
     */
    public func weeksUntil(other: YearWeek): Int64 {
        return (other.atMonday().toEpochDay() - this.atMonday().toEpochDay()) / 7
    }

    /**
     * 判断是否支持指定单位（周、周年）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return unit.name() == ChronoUnit.WEEKS.name() || unit.name() == "WeekBasedYears"
    }

    /**
     * 使用调整器调整。
     * @param adjuster 调整器
     * @return 调整后的年-周
     * @throws DateTimeException 当结果不是 YearWeek 时
     */
    public func `with`(adjuster: TemporalAdjuster): YearWeek {
        let r = adjuster.adjustInto(this)
        let res = r as YearWeek
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Adjuster result is not YearWeek")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的年-周
     * @throws DateTimeException 当结果不是 YearWeek 时
     */
    public func `with`(field: TemporalField, newValue: Int64): YearWeek {
        if (field.name() == ChronoField.YEAR.name()) {
            return this.withYear(Int32(newValue))
        }
        if (field.name() == "ALIGNED_WEEK_OF_YEAR") {
            return this.withWeek(Int32(newValue))
        }
        let r = field.adjustInto(this, newValue)
        let res = r as YearWeek
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Field result is not YearWeek")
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
     * @return 调整后的年-周
     * @throws DateTimeException 当结果不是 YearWeek 时
     */
    public func plus(amount: TemporalAmount): YearWeek {
        let r = amount.addTo(this)
        let res = r as YearWeek
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearWeek")
        }
    }

    /**
     * 减去指定时间量。
     * @param amount 时间量
     * @return 调整后的年-周
     * @throws DateTimeException 当结果不是 YearWeek 时
     */
    public func minus(amount: TemporalAmount): YearWeek {
        let r = amount.subtractFrom(this)
        let res = r as YearWeek
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not YearWeek")
        }
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位（周、周年）
     * @return 调整后的年-周
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plus(amountToAdd: Int64, unit: TemporalUnit): YearWeek {
        if (unit.name() == ChronoUnit.WEEKS.name()) {
            return this.plusWeeks(amountToAdd)
        }
        if (unit.name() == "WeekBasedYears") {
            return this.plusYears(amountToAdd)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的年-周
     */
    public func minus(amountToSubtract: Int64, unit: TemporalUnit): YearWeek {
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
     * @param unit 单位（周、周年）
     * @return 数量
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = YearWeek.from(endExclusive)
        let wks = this.weeksUntil(end)
        if (unit.name() == ChronoUnit.WEEKS.name()) {
            return wks
        }
        if (unit.name() == "WeekBasedYears") {
            return wks / 52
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
     * 返回 {@code YYYY-Www} 文本（周数补零）。
     * @return 年-周文本
     */
    public func toString(): String {
        return this.year.toString() + "-W" + (if (this.week < 10) { "0" } else { "" }) + this.week.toString()
    }
}
