package threeten4cj.time

/**
 * 带 UTC/GMT 偏移量的日期，例如 {@code 2024-01-01+08:00}，不含具体时间。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.OffsetDate}。本类为不可变值类型，
 * 实现 [Temporal]，由 [LocalDate] 与 [ZoneOffset] 组合而成。提供字段读写、日期算术、
 * 比较、格式化，以及与时间组合、按时刻/时区构造等操作。
 */
public class OffsetDate <: ToString & Temporal {

    // 日期部分
    var date: LocalDate
    // 偏移量部分
    var offset: ZoneOffset

    init(date: LocalDate, offset: ZoneOffset) {
        this.date = date
        this.offset = offset
    }

    /** 支持范围的最小值。 */
    public static let MIN: OffsetDate = OffsetDate(LocalDate.MIN, ZoneOffset.MAX)

    /** 支持范围的最大值。 */
    public static let MAX: OffsetDate = OffsetDate(LocalDate.MAX, ZoneOffset.MIN)

    /**
     * 按日期与偏移量创建。
     * @param date 日期
     * @param offset 区域偏移
     * @return 对应的带偏移日期
     */
    public static func of(date: LocalDate, offset: ZoneOffset): OffsetDate {
        return OffsetDate(date, offset)
    }

    /**
     * 按年、月、日与偏移量创建。
     * @param year 年
     * @param month 月
     * @param day 日
     * @param offset 区域偏移
     * @return 对应的带偏移日期
     */
    public static func of(year: Int32, month: Int32, day: Int32, offset: ZoneOffset): OffsetDate {
        return OffsetDate(LocalDate.of(year, month, day), offset)
    }

    /**
     * 返回当前默认偏移下的日期（当前实现为固定值）。
     * @return 带偏移日期
     */
    public static func now(): OffsetDate {
        return OffsetDate(LocalDate.now(), ZoneOffset.UTC)
    }

    /**
     * 以指定时区的当前日期与偏移创建。
     * @param zone 时区
     * @return 带偏移日期
     */
    public static func now(zone: ZoneId): OffsetDate {
        let instant = Instant.now()
        let offset = zone.getRules().getOffset(instant)
        return OffsetDate(LocalDate.now(zone), offset)
    }

    /**
     * 从本地日期时间取日期部分、按 UTC 偏移构造。
     * @param dateTime 本地日期时间
     * @return 对应的带偏移日期
     */
    public static func from(dateTime: LocalDateTime): OffsetDate {
        return OffsetDate(dateTime.toLocalDate(), ZoneOffset.UTC)
    }

    /**
     * 返回日期部分。
     * @return 本地日期
     */
    public func toLocalDate(): LocalDate {
        return this.date
    }

    /**
     * 返回偏移量。
     * @return 区域偏移
     */
    public func getOffset(): ZoneOffset {
        return this.offset
    }

    /**
     * 返回年份。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.date.getYear()
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.date.getMonthValue()
    }

    /**
     * 返回月份枚举。
     * @return 月
     */
    public func getMonth(): Month {
        return this.date.getMonth()
    }

    /**
     * 返回月内日期。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.date.getDayOfMonth()
    }

    /**
     * 返回年内日期。
     * @return 年内第几天
     */
    public func getDayOfYear(): Int32 {
        return this.date.getDayOfYear()
    }

    /**
     * 返回星期。
     * @return 星期
     */
    public func getDayOfWeek(): DayOfWeek {
        return this.date.getDayOfWeek()
    }

    /**
     * 在保持本地日期不变的情况下更换偏移量。
     * @param offset 新偏移
     * @return 调整后的带偏移日期
     */
    public func withOffsetSameLocal(offset: ZoneOffset): OffsetDate {
        return OffsetDate(this.date, offset)
    }

    /**
     * 更换偏移量（当前实现不调整日期）。
     * @param offset 新偏移
     * @return 调整后的带偏移日期
     */
    public func withOffsetSameInstant(offset: ZoneOffset): OffsetDate {
        return OffsetDate(this.date, offset)
    }

    /**
     * 更换年份。
     * @param year 新年
     * @return 调整后的带偏移日期
     */
    public func withYear(year: Int32): OffsetDate {
        return OffsetDate(this.date.withYear(year), this.offset)
    }

    /**
     * 更换月份。
     * @param month 新月
     * @return 调整后的带偏移日期
     */
    public func withMonth(month: Int32): OffsetDate {
        return OffsetDate(this.date.withMonth(month), this.offset)
    }

    /**
     * 更换月内日期。
     * @param day 新日
     * @return 调整后的带偏移日期
     */
    public func withDayOfMonth(day: Int32): OffsetDate {
        return OffsetDate(this.date.withDayOfMonth(day), this.offset)
    }

    /**
     * 更换年内日期。
     * @param dayOfYear 新的年内第几天
     * @return 调整后的带偏移日期
     */
    public func withDayOfYear(dayOfYear: Int32): OffsetDate {
        return OffsetDate(this.date.withDayOfYear(dayOfYear), this.offset)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的带偏移日期
     */
    public func plusYears(years: Int64): OffsetDate {
        return OffsetDate(this.date.plusYears(years), this.offset)
    }

    /**
     * 返回加上指定月数后的结果。
     * @param months 月数，可为负
     * @return 调整后的带偏移日期
     */
    public func plusMonths(months: Int64): OffsetDate {
        return OffsetDate(this.date.plusMonths(months), this.offset)
    }

    /**
     * 返回加上指定周数后的结果。
     * @param weeks 周数，可为负
     * @return 调整后的带偏移日期
     */
    public func plusWeeks(weeks: Int64): OffsetDate {
        return OffsetDate(this.date.plusWeeks(weeks), this.offset)
    }

    /**
     * 返回加上指定天数后的结果。
     * @param days 天数，可为负
     * @return 调整后的带偏移日期
     */
    public func plusDays(days: Int64): OffsetDate {
        return OffsetDate(this.date.plusDays(days), this.offset)
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数
     * @return 调整后的带偏移日期
     */
    public func minusYears(years: Int64): OffsetDate {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定月数后的结果。
     * @param months 月数
     * @return 调整后的带偏移日期
     */
    public func minusMonths(months: Int64): OffsetDate {
        return this.plusMonths(-months)
    }

    /**
     * 返回减去指定周数后的结果。
     * @param weeks 周数
     * @return 调整后的带偏移日期
     */
    public func minusWeeks(weeks: Int64): OffsetDate {
        return this.plusWeeks(-weeks)
    }

    /**
     * 返回减去指定天数后的结果。
     * @param days 天数
     * @return 调整后的带偏移日期
     */
    public func minusDays(days: Int64): OffsetDate {
        return this.plusDays(-days)
    }

    /**
     * 判断日期是否晚于另一对象（按日期比较）。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: OffsetDate): Bool {
        return this.toEpochSecond() > other.toEpochSecond()
    }

    /**
     * 判断日期是否早于另一对象。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: OffsetDate): Bool {
        return this.toEpochSecond() < other.toEpochSecond()
    }

    /**
     * 判断日期是否相等（忽略偏移）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func isEqual(other: OffsetDate): Bool {
        return this.toEpochSecond() == other.toEpochSecond()
    }

    /**
     * 比较两个带偏移日期。
     * @param other 比较对象
     * @return 比较差值
     */
    public func compareTo(other: OffsetDate): Int32 {
        if (this.offset.getTotalSeconds() == other.offset.getTotalSeconds()) {
            return Int32(this.date.compareTo(other.date))
        }
        let a = this.toEpochSecond()
        let b = other.toEpochSecond()
        if (a > b) { return 1 }
        if (a < b) { return -1 }
        return Int32(this.date.compareTo(other.date))
    }

    /**
     * 判断两个对象是否相等（日期与偏移均相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: OffsetDate): Bool {
        return this.date.isEqual(other.date) && this.offset.getTotalSeconds() == other.offset.getTotalSeconds()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.date.toEpochDay() * 100000 + Int64(this.offset.getTotalSeconds())
    }

    /**
     * 与时间组合为本地日期时间。
     * @param time 时间
     * @return 对应的日期时间
     */
    public func atTime(time: LocalTime): LocalDateTime {
        return LocalDateTime.of(this.date, time)
    }

    /**
     * 返回当天起始（午夜）的日期时间。
     * @return 对应的日期时间
     */
    public func atStartOfDay(): LocalDateTime {
        return LocalDateTime.of(this.date, LocalTime.MIDNIGHT)
    }

    /**
     * 按时刻与时区构造：取该时刻在该时区的偏移与对应日期。
     * @param instant 时刻
     * @param zone 时区
     * @return 对应的带偏移日期
     */
    public static func ofInstant(instant: Instant, zone: ZoneId): OffsetDate {
        let rules = zone.getRules()
        let off = rules.getOffset(instant)
        let epochSec = instant.getEpochSecond() + Int64(off.getTotalSeconds())
        let epochDay = floorDiv(epochSec, 86400)
        return OffsetDate(LocalDate.ofEpochDay(epochDay), off)
    }

    /**
     * 将日期紧接偏移量的文本解析为带偏移日期。
     * @param text 待解析文本
     * @return 对应的带偏移日期
     * @throws DateTimeParseException 当格式不正确时
     */
    /**
     * 使用指定格式化器解析文本。
     *
     * 与上游一致：文本先交由 `formatter` 解析，再从其字段构造结果。
     * 接受的解析结果是 `LocalDateTime` 或 `LocalDate`（后者取当日零时）。
     * @param text 文本
     * @param formatter 格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当 formatter 无法解析该文本，或结果不含日期时
     */
    public static func parse(text: String, formatter: DateTimeFormatter): OffsetDate {
        let parsed = formatter.parse(text)
        match (parsed as LocalDateTime) {
            case Some(dateTime) => return OffsetDate.from(dateTime)
            case None => ()
        }
        match (parsed as LocalDate) {
            case Some(date) => return OffsetDate.from(LocalDateTime.of(date, LocalTime.MIDNIGHT))
            case None => ()
        }
        throw DateTimeParseException("Formatter did not yield a date", text, 0)
    }
    public static func parse(text: String): OffsetDate {
        if (text.size < 10) {
            throw DateTimeParseException("Invalid offset date format", text, 0)
        }
        let ld = LocalDate.parse(text[0..10])
        let zo = ZoneOffset.of(text[10..text.size])
        return OffsetDate(ld, zo)
    }

    /**
     * 返回当天起始对应的历元秒（按偏移换算）。
     * @return 历元秒
     */
    public func toEpochSecond(): Int64 {
        return this.date.toEpochDay() * 86400 - Int64(this.offset.getTotalSeconds())
    }

    /**
     * 返回指定时间对应的历元秒。
     * @param time 时间
     * @return 历元秒
     */
    public func toEpochSecond(time: LocalTime): Int64 {
        return this.toEpochSecond() + time.toSecondOfDay()
    }

    /**
     * 将目标时间对象的历元日、偏移秒调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.OFFSET_SECONDS, Int64(this.offset.getTotalSeconds())).withField(ChronoField.EPOCH_DAY, this.date.toEpochDay())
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
     * 返回日期紧接偏移量的文本。
     * @return 带偏移日期文本
     */
    public func toString(): String {
        return this.date.toString() + this.offset.toString()
    }

    /**
     * 判断是否支持指定字段（委托日期部分）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        if (field.name() == ChronoField.OFFSET_SECONDS.name()) { return true }
        return this.date.isSupported(field)
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 取值范围
     */
    public func range(field: TemporalField): ValueRange {
        return this.date.range(field)
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        if (field.name() == ChronoField.OFFSET_SECONDS.name()) {
            return this.offset.getTotalSeconds()
        }
        return this.date.get(field)
    }

    /**
     * 返回指定字段的 64 位整数值。
     * @param field 字段
     * @return 字段值
     */
    public func getLong(field: TemporalField): Int64 {
        if (field.name() == ChronoField.OFFSET_SECONDS.name()) {
            return Int64(this.offset.getTotalSeconds())
        }
        return this.date.getLong(field)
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
     * 判断是否支持指定单位（委托日期部分）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return this.date.isSupportedUnit(unit)
    }

    /**
     * 使用调整器调整。
     * @param adjuster 调整器
     * @return 调整后的时间
     */
    public func `with`(adjuster: TemporalAdjuster): Temporal {
        return adjuster.adjustInto(this)
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的时间
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func withField(field: TemporalField, newValue: Int64): Temporal {
        let name = field.name()
        if (name == ChronoField.YEAR.name()) { return this.withYear(Int32(newValue)) }
        if (name == ChronoField.MONTH_OF_YEAR.name()) { return this.withMonth(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_MONTH.name()) { return this.withDayOfMonth(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_YEAR.name()) { return this.withDayOfYear(Int32(newValue)) }
        if (name == ChronoField.EPOCH_DAY.name()) { return OffsetDate(LocalDate.ofEpochDay(newValue), this.offset) }
        if (name == ChronoField.OFFSET_SECONDS.name()) {
            return OffsetDate(this.date, ZoneOffset.ofTotalSeconds(Int32(newValue)))
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 从时间访问对象读取历元日与偏移秒构造。
     * @param temporal 时间访问对象
     * @return 对应的带偏移日期
     */
    public static func from(temporal: TemporalAccessor): OffsetDate {
        let epochDay = temporal.getLong(ChronoField.EPOCH_DAY)
        let offsetSecs = temporal.getLong(ChronoField.OFFSET_SECONDS)
        return OffsetDate(LocalDate.ofEpochDay(epochDay), ZoneOffset.ofTotalSeconds(Int32(offsetSecs)))
    }

    /**
     * 加上指定时间量（逐单位相加）。
     * @param amount 时间量
     * @return 调整后的时间
     */
    public func plus(amount: TemporalAmount): Temporal {
        var result: Temporal = this
        for (unit in amount.getUnits()) {
            result = result.plusUnit(amount.get(unit), unit)
        }
        return result
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位
     * @return 调整后的时间
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plusUnit(amountToAdd: Int64, unit: TemporalUnit): Temporal {
        let name = unit.name()
        if (name == ChronoUnit.YEARS.name()) { return this.plusYears(amountToAdd) }
        if (name == ChronoUnit.MONTHS.name()) { return this.plusMonths(amountToAdd) }
        if (name == ChronoUnit.WEEKS.name()) { return this.plusWeeks(amountToAdd) }
        if (name == ChronoUnit.DAYS.name()) { return this.plusDays(amountToAdd) }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }

    /**
     * 减去指定时间量（逐单位相减）。
     * @param amount 时间量
     * @return 调整后的时间
     */
    public func minus(amount: TemporalAmount): Temporal {
        var result: Temporal = this
        for (unit in amount.getUnits()) {
            result = result.minusUnit(amount.get(unit), unit)
        }
        return result
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的时间
     */
    public func minusUnit(amountToSubtract: Int64, unit: TemporalUnit): Temporal {
        return this.plusUnit(-amountToSubtract, unit)
    }

    /**
     * 计算到另一时间按指定单位的数量。
     * @param endExclusive 结束时间（不含）
     * @param unit 单位
     * @return 数量
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = OffsetDate.from(endExclusive)
        if (unit is ChronoUnit) {
            let offsetDiff = Int64(end.offset.getTotalSeconds()) - Int64(this.offset.getTotalSeconds())
            let endLocal = end.date.plusDays(floorDiv(-offsetDiff, 86400))
            return this.date.until(endLocal, unit)
        }
        return unit.between(this, end)
    }
}
