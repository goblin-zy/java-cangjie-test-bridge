package threeten4cj.time

import std.time.DateTime
import std.convert.*

/**
 * ISO-8601 历法下的不带时区日期，例如 {@code 2026-09-27}。
 *
 * 对应 Java 的 {@code java.time.LocalDate}，仅包含年、月、日，不含时间与时区。
 * 本类为不可变值类型，所有调整、加减操作均返回新实例；同时实现 [Temporal] 接口。
 *
 * 取值范围为 [MIN] 到 [MAX]，使用 proleptic ISO 历法（对公元前后年份连续外推）。
 */
public class LocalDate <: ToString & Temporal {

    /** 支持的最小日期（约公元前 999999999 年 1 月 1 日）。 */
    public static let MIN: LocalDate = LocalDate(-999999999, 1, 1)
    /** 支持的最大日期（约公元 999999999 年 12 月 31 日）。 */
    public static let MAX: LocalDate = LocalDate(999999999, 12, 31)

    // proleptic ISO 年、月（1-12）、月中的日（1-31）
    var year: Int32
    var month: Int32
    var day: Int32

    init(year: Int32, month: Int32, day: Int32) {
        this.year = year
        this.month = month
        this.day = day
    }

    /**
     * 按年、月、日创建日期，并校验合法性。
     * @param year 年
     * @param month 月（1-12）
     * @param day 月中的日（1 到当月天数）
     * @return 对应的日期
     * @throws DateTimeException 当月份或日期超出合法范围时
     */
    public static func of(year: Int32, month: Int32, day: Int32): LocalDate {
        if (year < -999999999 || year > 999999999) {
            throw DateTimeException("Invalid value for Year: " + year.toString())
        }
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for MonthOfYear: " + month.toString())
        }
        let maxDay = Month.of(month).length(LocalDate.isLeapYear(year))
        if (day < 1 || day > maxDay) {
            throw DateTimeException("Invalid value for DayOfMonth: " + day.toString())
        }
        return LocalDate(year, month, day)
    }

    /**
     * 按年与"年中的第几天"创建日期。
     * @param year 年
     * @param dayOfYear 年中的第几天（1-366）
     * @return 对应的日期
     * @throws DateTimeException 当 dayOfYear 超出范围，或平年指定了 366 时
     */
    public static func ofYearDay(year: Int32, dayOfYear: Int32): LocalDate {
        if (dayOfYear < 1 || dayOfYear > 366) {
            throw DateTimeException("Invalid value for DayOfYear: " + dayOfYear.toString())
        }
        if (dayOfYear == 366 && !LocalDate.isLeapYear(year)) {
            throw DateTimeException("Invalid date: DayOfYear 366 in non-leap year")
        }
        var month: Int32 = 1
        var remaining = dayOfYear
        while (month <= 12) {
            let monthLen = Month.of(month).length(LocalDate.isLeapYear(year))
            if (remaining <= monthLen) {
                return LocalDate(year, month, remaining)
            }
            remaining = remaining - monthLen
            month = month + 1
        }
        throw DateTimeException("Invalid date")
    }

    /**
     * 以系统默认时区的当前日期创建。
     * @return 当前日期
     */
    public static func now(): LocalDate {
        let nowLocal = DateTime.now()
        return LocalDate(Int32(nowLocal.year), Int32(nowLocal.month.toInteger()), Int32(nowLocal.dayOfMonth))
    }

    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return 当前日期
     */
    public static func now(zone: ZoneId): LocalDate {
        let instant = Instant.now()
        let offset = zone.getRules().getOffset(instant).getTotalSeconds()
        let localSecs = instant.getEpochSecond() + Int64(offset)
        let epochDay = floorDiv(localSecs, 86400)
        return LocalDate.ofEpochDay(epochDay)
    }

    /**
     * 将 ISO-8601 格式字符串（如 {@code 2026-09-27}）解析为日期。
     * @param text 日期文本
     * @return 解析得到的日期
     * @throws DateTimeParseException 当文本格式不合法时
     */
    public static func parse(text: String): LocalDate {
        var yearLen: Int64 = 4
        if (text.startsWith("-") || text.startsWith("+")) {
            yearLen = 5
        }
        if (text.size < yearLen + 6) {
            throw DateTimeParseException("Invalid date format", text, 0)
        }
        let year = Int32.parse(text[0..yearLen])
        let month = Int32.parse(text[(yearLen + 1)..(yearLen + 3)])
        let day = Int32.parse(text[(yearLen + 4)..(yearLen + 6)])
        return LocalDate.of(year, month, day)
    }

    /**
     * 从时间对象中提取日期（读取其 EPOCH_DAY 字段）。
     * @param temporal 待转换的时间对象
     * @return 对应的日期
     * @throws DateTimeException 当无法提取 EPOCH_DAY 时
     */
    public static func from(temporal: TemporalAccessor): LocalDate {
        let epochDay = temporal.getLong(ChronoField.EPOCH_DAY)
        return LocalDate.ofEpochDay(epochDay)
    }

    /**
     * 返回年份。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.year
    }

    /**
     * 返回月份枚举。
     * @return 月份
     */
    public func getMonth(): Month {
        return Month.of(this.month)
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.month
    }

    /**
     * 返回月中的第几天（1-31）。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.day
    }

    /**
     * 返回年中的第几天（1-366）。
     * @return 年中的第几天
     */
    public func getDayOfYear(): Int32 {
        var dayOfYear = this.day
        var m: Int32 = 1
        while (m < this.month) {
            dayOfYear = dayOfYear + Month.of(m).length(LocalDate.isLeapYear(this.year))
            m = m + 1
        }
        return dayOfYear
    }

    /**
     * 返回星期几。
     * @return 星期
     */
    public func getDayOfWeek(): DayOfWeek {
        let dow = (this.toEpochDay() + 3) % 7
        let idx = if (dow < 0) { dow + 7 } else { dow }
        return DayOfWeek.of(Int32(idx) + 1)
    }

    /**
     * 判断本日期所在年是否为闰年。
     * @return 闰年返回 true
     */
    public func isLeap(): Bool {
        return LocalDate.isLeapYear(this.year)
    }

    /**
     * 判断指定年份是否为 ISO 闰年（能被 4 整除且不能被 100 整除，或能被 400 整除）。
     * @param year 年
     * @return 闰年返回 true
     */
    public static func isLeapYear(year: Int32): Bool {
        return (year % 4 == 0) && (year % 100 != 0 || year % 400 == 0)
    }

    /**
     * 返回本日期所在月的天数（28-31）。
     * @return 当月天数
     */
    public func lengthOfMonth(): Int32 {
        return Month.of(this.month).length(this.isLeap())
    }

    /**
     * 返回本日期所在年的天数（365 或 366）。
     * @return 当年天数
     */
    public func lengthOfYear(): Int32 {
        return if (this.isLeap()) { 366 } else { 365 }
    }

    // 上游 resolvePreviousValid：月内日越界时回退到当月最后一天。
    func resolvePreviousValid(year: Int32, month: Int32, day: Int32): LocalDate {
        if (month < 1 || month > 12) {
            throw DateTimeException("Invalid value for MonthOfYear: " + month.toString())
        }
        var d = day
        if (d < 1) { d = 1 }
        let maxDay = Month.of(month).length(LocalDate.isLeapYear(year))
        if (d > maxDay) { d = maxDay }
        return LocalDate(year, month, d)
    }

    /**
     * 设置年份，返回新日期；若当前日在新年份当月不存在则取该月最后一天。
     * @param year 新年
     * @return 调整后的日期
     */
    public func withYear(year: Int32): LocalDate {
        return this.resolvePreviousValid(year, this.month, this.day)
    }

    /**
     * 设置月份，返回新日期。
     * @param month 新月（1-12）
     * @return 调整后的日期
     * @throws DateTimeException 当月份非法时
     */
    public func withMonth(month: Int32): LocalDate {
        return this.resolvePreviousValid(this.year, month, this.day)
    }

    /**
     * 设置月中的第几天，返回新日期。
     * @param day 新的日
     * @return 调整后的日期
     * @throws DateTimeException 当日非法时
     */
    public func withDayOfMonth(day: Int32): LocalDate {
        return LocalDate.of(this.year, this.month, day)
    }

    /**
     * 设置年中的第几天，返回新日期。
     * @param dayOfYear 年中的第几天
     * @return 调整后的日期
     * @throws DateTimeException 当 dayOfYear 非法时
     */
    public func withDayOfYear(dayOfYear: Int32): LocalDate {
        return LocalDate.ofYearDay(this.year, dayOfYear)
    }

    /**
     * 返回加上指定年数后的日期。
     * @param years 要加的年数，可为负
     * @return 调整后的日期
     */
    public func plusYears(years: Int64): LocalDate {
        let newYear = this.year + Int32(years)
        // 2 月 29 日加上非闰年后应回落到 2 月 28 日（与上游 resolvePreviousValid 一致），
        // 不能直接 of() 抛异常。
        return resolvePreviousValid(newYear, this.month, this.day)
    }

    /**
     * 返回加上指定月数后的日期；若结果月没有当前日，则取该月最后一天。
     * @param months 要加的月数，可为负
     * @return 调整后的日期
     */
    public func plusMonths(months: Int64): LocalDate {
        let totalMonths = Int64(this.year) * 12 + Int64(this.month - 1) + months
        let newYear = Int32(floorDiv(totalMonths, 12))
        let newMonth = Int32(floorMod(totalMonths, 12)) + 1
        let maxDay = Month.of(newMonth).length(LocalDate.isLeapYear(newYear))
        let newDay = if (this.day > maxDay) { maxDay } else { this.day }
        return LocalDate(newYear, newMonth, newDay)
    }

    /**
     * 返回加上指定周数后的日期。
     * @param weeks 要加的周数，可为负
     * @return 调整后的日期
     */
    public func plusWeeks(weeks: Int64): LocalDate {
        return this.plusDays(weeks * 7)
    }

    /**
     * 返回加上指定天数后的日期。
     * @param days 要加的天数，可为负
     * @return 调整后的日期
     */
    public func plusDays(days: Int64): LocalDate {
        let epochDay = this.toEpochDay() + days
        return LocalDate.ofEpochDay(epochDay)
    }

    /**
     * 返回减去指定年数后的日期。
     * @param years 要减的年数，可为负
     * @return 调整后的日期
     */
    public func minusYears(years: Int64): LocalDate {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定月数后的日期。
     * @param months 要减的月数，可为负
     * @return 调整后的日期
     */
    public func minusMonths(months: Int64): LocalDate {
        return this.plusMonths(-months)
    }

    /**
     * 返回减去指定周数后的日期。
     * @param weeks 要减的周数，可为负
     * @return 调整后的日期
     */
    public func minusWeeks(weeks: Int64): LocalDate {
        return this.plusWeeks(-weeks)
    }

    /**
     * 返回减去指定天数后的日期。
     * @param days 要减的天数，可为负
     * @return 调整后的日期
     */
    public func minusDays(days: Int64): LocalDate {
        return this.plusDays(-days)
    }

    /**
     * 将本日期转换为纪元日（自 1970-01-01 起的天数，早于为负）。
     * @return 纪元日
     */
    public func toEpochDay(): Int64 {
        let y = Int64(this.year)
        let m = Int64(this.month)
        let d = Int64(this.day)
        var total = 0
        total = total + 365 * y
        if (y >= 0) {
            total = total + (y + 3) / 4
            total = total - (y + 99) / 100
            total = total + (y + 399) / 400
        } else {
            total = total - y / -4
            total = total - y / 100
            total = total + y / 400
        }
        total = total + (367 * m - 362) / 12
        if (m > 2) {
            total = total - 1
            if (!LocalDate.isLeapYear(this.year)) {
                total = total - 1
            }
        }
        return total + d - 719529
    }

    /**
     * 将纪元日转换为日期。
     * @param epochDay 纪元日
     * @return 对应的日期
     */
    public static func ofEpochDay(epochDay: Int64): LocalDate {
        if (epochDay < -365243219162 || epochDay > 365241780471) {
            throw DateTimeException("Invalid epoch day: " + epochDay.toString())
        }
        let total = epochDay + 719529
        var year = floorDiv(total * 400 + 146097, 146097)
        var dayOfYear = total - (year * 365 + floorDiv(year + 3, 4) - floorDiv(year + 99, 100) + floorDiv(year + 399, 400))
        while (dayOfYear <= 0) {
            year = year - 1
            dayOfYear = dayOfYear + (if (LocalDate.isLeapYear(Int32(year))) { 366 } else { 365 })
        }
        return LocalDate.ofYearDay(Int32(year), Int32(dayOfYear))
    }

    /**
     * 判断本日期是否严格晚于另一日期。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: LocalDate): Bool {
        return this.toEpochDay() > other.toEpochDay()
    }

    /**
     * 判断本日期是否严格早于另一日期。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: LocalDate): Bool {
        return this.toEpochDay() < other.toEpochDay()
    }

    /**
     * 判断本日期是否与另一日期相同。
     * @param other 比较对象
     * @return 相同返回 true
     */
    public func isEqual(other: LocalDate): Bool {
        return this.toEpochDay() == other.toEpochDay()
    }

    /**
     * 比较两个日期的先后。
     * @param other 比较对象
     * @return 本日期减比较对象的纪元日差值（负表示更早）
     */
    public func compareTo(other: LocalDate): Int64 {
        return this.toEpochDay() - other.toEpochDay()
    }

    /**
     * 判断两个本地日期是否相等（纪元日相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: LocalDate): Bool {
        return this.toEpochDay() == other.toEpochDay()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        let ed = this.toEpochDay()
        return ed ^ (ed >> 32)
    }

    // 年至少 4 位；负年前置 '-'，超过 4 位的正年前置 '+'。
    func formatYear(y: Int32): String {
        if (y < 0) {
            return "-" + pad0(Int64(0 - y), 4)
        }
        if (y > 9999) {
            return "+" + pad0(Int64(y), 4)
        }
        return pad0(Int64(y), 4)
    }

    /**
     * 返回 ISO-8601 格式字符串，如 {@code 2026-09-27}；负年补零、超过 4 位的正年带 '+' 前缀。
     * @return 日期文本
     */
    public func toString(): String {
        var result = this.formatYear(this.year)
        result = result + "-"
        if (this.month < 10) { result = result + "0" }
        result = result + this.month.toString()
        result = result + "-"
        if (this.day < 10) { result = result + "0" }
        result = result + this.day.toString()
        return result
    }

    /**
     * 判断是否支持指定字段。
     * @param field 要检查的字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let name = field.name()
        return name == ChronoField.DAY_OF_WEEK.name() ||
               name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_MONTH.name() ||
               name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_YEAR.name() ||
               name == ChronoField.DAY_OF_MONTH.name() ||
               name == ChronoField.DAY_OF_YEAR.name() ||
               name == ChronoField.EPOCH_DAY.name() ||
               name == ChronoField.ALIGNED_WEEK_OF_MONTH.name() ||
               name == ChronoField.ALIGNED_WEEK_OF_YEAR.name() ||
               name == ChronoField.MONTH_OF_YEAR.name() ||
               name == ChronoField.PROLEPTIC_MONTH.name() ||
               name == ChronoField.YEAR_OF_ERA.name() ||
               name == ChronoField.YEAR.name() ||
               name == ChronoField.ERA.name()
    }

    /**
     * 返回指定字段的合法取值范围。
     * @param field 要查询的字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        if (!this.isSupported(field)) {
            throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
        }
        let name = field.name()
        if (name == ChronoField.DAY_OF_MONTH.name()) {
            return ValueRange.of(1, Int64(this.lengthOfMonth()))
        }
        if (name == ChronoField.DAY_OF_YEAR.name()) {
            return ValueRange.of(1, Int64(this.lengthOfYear()))
        }
        if (name == ChronoField.YEAR_OF_ERA.name()) {
            if (this.year >= 1) {
                return ValueRange.of(1, 999999999)
            }
            return ValueRange.of(1, 1000000000)
        }
        return field.range()
    }

    /**
     * 以 Int32 读取指定字段。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        return Int32(this.getLong(field))
    }

    /**
     * 以 Int64 读取指定字段。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不支持时
     */
    public func getLong(field: TemporalField): Int64 {
        let name = field.name()
        if (name == ChronoField.DAY_OF_WEEK.name()) { return Int64(this.getDayOfWeek().getValue()) }
        if (name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_MONTH.name()) { return Int64((this.day - 1) % 7 + 1) }
        if (name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_YEAR.name()) { return Int64((this.getDayOfYear() - 1) % 7 + 1) }
        if (name == ChronoField.DAY_OF_MONTH.name()) { return Int64(this.day) }
        if (name == ChronoField.DAY_OF_YEAR.name()) { return Int64(this.getDayOfYear()) }
        if (name == ChronoField.EPOCH_DAY.name()) { return this.toEpochDay() }
        if (name == ChronoField.ALIGNED_WEEK_OF_MONTH.name()) { return Int64((this.day - 1) / 7 + 1) }
        if (name == ChronoField.ALIGNED_WEEK_OF_YEAR.name()) { return Int64((this.getDayOfYear() - 1) / 7 + 1) }
        if (name == ChronoField.MONTH_OF_YEAR.name()) { return Int64(this.month) }
        if (name == ChronoField.PROLEPTIC_MONTH.name()) { return Int64(this.year) * 12 + Int64(this.month - 1) }
        if (name == ChronoField.YEAR_OF_ERA.name()) {
            return if (this.year >= 1) { Int64(this.year) } else { Int64(1 - this.year) }
        }
        if (name == ChronoField.YEAR.name()) { return Int64(this.year) }
        if (name == ChronoField.ERA.name()) { return if (this.year >= 1) { 1 } else { 0 } }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 使用指定查询从本日期提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 判断是否支持指定时间单位。
     * @param unit 要检查的单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        let name = unit.name()
        return name == ChronoUnit.DAYS.name() ||
               name == ChronoUnit.WEEKS.name() ||
               name == ChronoUnit.MONTHS.name() ||
               name == ChronoUnit.YEARS.name() ||
               name == ChronoUnit.DECADES.name() ||
               name == ChronoUnit.CENTURIES.name() ||
               name == ChronoUnit.MILLENNIA.name() ||
               name == ChronoUnit.ERAS.name()
    }

    /**
     * 使用调整器调整本日期。
     * @param adjuster 调整策略
     * @return 调整后的时间对象
     */
    public func `with`(adjuster: TemporalAdjuster): Temporal {
        return adjuster.adjustInto(this)
    }

    /**
     * 将指定字段设置为新值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的时间对象
     * @throws UnsupportedTemporalTypeException 当字段不支持时
     */
    public func withField(field: TemporalField, newValue: Int64): Temporal {
        let name = field.name()
        if (name == ChronoField.DAY_OF_MONTH.name()) { return this.withDayOfMonth(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_YEAR.name()) { return this.withDayOfYear(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_WEEK.name()) {
            let curDow = this.getDayOfWeek().getValue()
            return this.plusDays(newValue - Int64(curDow))
        }
        if (name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_MONTH.name()) {
            let newDay = (this.day - 1) / 7 * 7 + Int32(newValue)
            return this.withDayOfMonth(newDay)
        }
        if (name == ChronoField.ALIGNED_WEEK_OF_MONTH.name()) {
            let newDay = (Int32(newValue) - 1) * 7 + (this.day - 1) % 7 + 1
            return this.withDayOfMonth(newDay)
        }
        if (name == ChronoField.ALIGNED_DAY_OF_WEEK_IN_YEAR.name()) {
            let doy = this.getDayOfYear()
            let newDoy = (doy - 1) / 7 * 7 + Int32(newValue)
            return this.withDayOfYear(newDoy)
        }
        if (name == ChronoField.ALIGNED_WEEK_OF_YEAR.name()) {
            let doy = this.getDayOfYear()
            let newDoy = (Int32(newValue) - 1) * 7 + (doy - 1) % 7 + 1
            return this.withDayOfYear(newDoy)
        }
        if (name == ChronoField.MONTH_OF_YEAR.name()) { return this.withMonth(Int32(newValue)) }
        if (name == ChronoField.PROLEPTIC_MONTH.name()) {
            let ny = Int32(floorDiv(newValue, 12))
            let nm = Int32(floorMod(newValue, 12)) + 1
            return this.resolvePreviousValid(ny, nm, this.day)
        }
        if (name == ChronoField.YEAR_OF_ERA.name()) {
            let ny = if (this.year >= 1) { Int32(newValue) } else { 1 - Int32(newValue) }
            return this.resolvePreviousValid(ny, this.month, this.day)
        }
        if (name == ChronoField.YEAR.name()) { return this.withYear(Int32(newValue)) }
        if (name == ChronoField.ERA.name()) {
            let yoe = if (this.year >= 1) { this.year } else { 1 - this.year }
            let ny = if (newValue == 1) { yoe } else { 1 - yoe }
            return this.resolvePreviousValid(ny, this.month, this.day)
        }
        if (name == ChronoField.EPOCH_DAY.name()) { return LocalDate.ofEpochDay(newValue) }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 加上指定时间量（逐单位相加）。
     * @param amount 时间量
     * @return 调整后的时间对象
     */
    public func plus(amount: TemporalAmount): Temporal {
        var result: Temporal = this
        for (unit in amount.getUnits()) {
            result = result.plusUnit(amount.get(unit), unit)
        }
        return result
    }

    /**
     * 按指定单位加上一定数量。
     * @param amountToAdd 数量
     * @param unit 单位
     * @return 调整后的时间对象
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    public func plusUnit(amountToAdd: Int64, unit: TemporalUnit): Temporal {
        let name = unit.name()
        if (name == ChronoUnit.DAYS.name()) { return this.plusDays(amountToAdd) }
        if (name == ChronoUnit.WEEKS.name()) { return this.plusWeeks(amountToAdd) }
        if (name == ChronoUnit.MONTHS.name()) { return this.plusMonths(amountToAdd) }
        if (name == ChronoUnit.YEARS.name()) { return this.plusYears(amountToAdd) }
        if (name == ChronoUnit.DECADES.name()) { return this.plusYears(amountToAdd * 10) }
        if (name == ChronoUnit.CENTURIES.name()) { return this.plusYears(amountToAdd * 100) }
        if (name == ChronoUnit.MILLENNIA.name()) { return this.plusYears(amountToAdd * 1000) }
        if (name == ChronoUnit.ERAS.name()) {
            let curEra = if (this.year >= 1) { 1 } else { 0 }
            return this.withField(ChronoField.ERA, Int64(curEra) + amountToAdd)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }

    /**
     * 减去指定时间量（逐单位相减）。
     * @param amount 时间量
     * @return 调整后的时间对象
     */
    public func minus(amount: TemporalAmount): Temporal {
        var result: Temporal = this
        for (unit in amount.getUnits()) {
            result = result.minusUnit(amount.get(unit), unit)
        }
        return result
    }

    /**
     * 按指定单位减去一定数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的时间对象
     */
    public func minusUnit(amountToSubtract: Int64, unit: TemporalUnit): Temporal {
        return this.plusUnit(-amountToSubtract, unit)
    }

    /**
     * 计算本日期到结束日期之间按指定单位的数量。
     * @param endExclusive 结束日期（不含）
     * @param unit 单位
     * @return 单位数量
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = LocalDate.from(endExclusive)
        let name = unit.name()
        let epochDiff = end.toEpochDay() - this.toEpochDay()
        if (name == ChronoUnit.DAYS.name()) { return epochDiff }
        if (name == ChronoUnit.WEEKS.name()) { return epochDiff / 7 }
        let thisProleptic = Int64(this.year) * 12 + Int64(this.getMonthValue())
        let endProleptic = Int64(end.year) * 12 + Int64(end.getMonthValue())
        var monthDiff = endProleptic - thisProleptic
        if (monthDiff > 0 && end.day < this.day) {
            monthDiff = monthDiff - 1
        } else if (monthDiff < 0 && end.day > this.day) {
            monthDiff = monthDiff + 1
        }
        if (name == ChronoUnit.MONTHS.name()) { return monthDiff }
        if (name == ChronoUnit.YEARS.name()) { return monthDiff / 12 }
        if (name == ChronoUnit.DECADES.name()) { return monthDiff / 120 }
        if (name == ChronoUnit.CENTURIES.name()) { return monthDiff / 1200 }
        if (name == ChronoUnit.MILLENNIA.name()) { return monthDiff / 12000 }
        if (name == ChronoUnit.ERAS.name()) {
            let thisEra = if (this.year >= 1) { 1 } else { 0 }
            let endEra = if (end.year >= 1) { 1 } else { 0 }
            return Int64(endEra - thisEra)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }
}

