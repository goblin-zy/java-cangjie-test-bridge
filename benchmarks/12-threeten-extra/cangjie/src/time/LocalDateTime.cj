package threeten4cj.time

/**
 * ISO-8601 历法下的不带时区日期时间，例如 {@code 2026-09-27T10:15:30}。
 *
 * 对应 Java 的 {@code java.time.LocalDateTime}，由一个 [LocalDate] 与一个 [LocalTime] 组合而成，
 * 不含时区。本类为不可变值类型，所有调整、加减操作均返回新实例；同时实现 [Temporal] 接口。
 *
 * 取值范围为 [MIN] 到 [MAX]。
 */
public class LocalDateTime <: ToString & Temporal {

    /** 支持的最小日期时间。 */
    public static let MIN: LocalDateTime = LocalDateTime(LocalDate.MIN, LocalTime.MIN)
    /** 支持的最大日期时间。 */
    public static let MAX: LocalDateTime = LocalDateTime(LocalDate.MAX, LocalTime.MAX)

    // 日期部分与时间部分
    var date: LocalDate
    var time: LocalTime

    init(date: LocalDate, time: LocalTime) {
        this.date = date
        this.time = time
    }

    /**
     * 由日期与时间组合创建日期时间。
     * @param date 日期
     * @param time 时间
     * @return 对应的日期时间
     */
    public static func of(date: LocalDate, time: LocalTime): LocalDateTime {
        return LocalDateTime(date, time)
    }

    /**
     * 按年、月、日、时、分创建日期时间（秒、纳秒为 0）。
     * @param year 年
     * @param month 月
     * @param day 日
     * @param hour 时
     * @param minute 分
     * @return 对应的日期时间
     * @throws DateTimeException 当任一部分非法时
     */
    public static func of(year: Int32, month: Int32, day: Int32, hour: Int32, minute: Int32): LocalDateTime {
        return LocalDateTime(LocalDate.of(year, month, day), LocalTime.of(hour, minute))
    }

    /**
     * 按年、月、日、时、分、秒创建日期时间（纳秒为 0）。
     * @param year 年
     * @param month 月
     * @param day 日
     * @param hour 时
     * @param minute 分
     * @param second 秒
     * @return 对应的日期时间
     * @throws DateTimeException 当任一部分非法时
     */
    public static func of(year: Int32, month: Int32, day: Int32, hour: Int32, minute: Int32, second: Int32): LocalDateTime {
        return LocalDateTime(LocalDate.of(year, month, day), LocalTime.of(hour, minute, second))
    }

    /**
     * 按年、月、日、时、分、秒、纳秒创建日期时间。
     * @param year 年
     * @param month 月
     * @param day 日
     * @param hour 时
     * @param minute 分
     * @param second 秒
     * @param nano 纳秒
     * @return 对应的日期时间
     * @throws DateTimeException 当任一部分非法时
     */
    public static func of(year: Int32, month: Int32, day: Int32, hour: Int32, minute: Int32, second: Int32, nano: Int32): LocalDateTime {
        return LocalDateTime(LocalDate.of(year, month, day), LocalTime.of(hour, minute, second, nano))
    }

    /**
     * 从时间对象中提取日期时间（读取 EPOCH_DAY 与 NANO_OF_DAY 字段）。
     * @param temporal 待转换的时间对象
     * @return 对应的日期时间
     * @throws DateTimeException 当无法提取所需字段时
     */
    public static func from(temporal: TemporalAccessor): LocalDateTime {
        let epochDay = temporal.getLong(ChronoField.EPOCH_DAY)
        let nanoOfDay = temporal.getLong(ChronoField.NANO_OF_DAY)
        return LocalDateTime(LocalDate.ofEpochDay(epochDay), LocalTime.ofNanoOfDay(nanoOfDay))
    }

    /**
     * 以系统默认时区获取当前日期时间。
     * @return 当前日期时间
     */
    public static func now(): LocalDateTime {
        return LocalDateTime(LocalDate.now(), LocalTime.now())
    }

    /**
     * 解析形如 {@code 2026-09-27T10:15:30} 的 ISO-8601 日期时间文本。
     * @param text 日期时间文本
     * @return 解析得到的日期时间
     * @throws DateTimeException 当文本格式不正确时
     */
    public static func parse(text: String): LocalDateTime {
        match (text.indexOf("T")) {
            case Some(p) =>
                let date = LocalDate.parse(text[0..p])
                let time = LocalTime.parse(text[(p + 1)..text.size])
                return LocalDateTime(date, time)
            case None =>
                throw DateTimeException("Unable to obtain LocalDateTime from text: " + text)
        }
    }

    /**
     * 返回日期部分。
     * @return 日期
     */
    public func toLocalDate(): LocalDate {
        return this.date
    }

    /**
     * 返回时间部分。
     * @return 时间
     */
    public func toLocalTime(): LocalTime {
        return this.time
    }

    /**
     * 判断两个本地日期时间是否相等（日期与时间均相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: LocalDateTime): Bool {
        return this.date.equals(other.date) && this.time.equals(other.time)
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.date.hashCode() ^ this.time.hashCode()
    }

    /**
     * 由纪元秒、秒内纳秒与时区偏移反推本地日期时间。
     * @param epochSecond 自 1970-01-01T00:00:00Z 起的秒数
     * @param nanoOfSecond 秒内纳秒（0-999999999）
     * @param offset 时区偏移
     * @return 对应的本地日期时间
     * @throws DateTimeException 当参数越界时
     */
    public static func ofEpochSecond(epochSecond: Int64, nanoOfSecond: Int32, offset: ZoneOffset): LocalDateTime {
        if (nanoOfSecond < 0 || nanoOfSecond > 999999999) {
            throw DateTimeException("Invalid nanoOfSecond: " + nanoOfSecond.toString())
        }
        let localSecond = epochSecond + Int64(offset.getTotalSeconds())
        let localEpochDay = floorDiv(localSecond, 86400)
        let secsOfDay = floorMod(localSecond, 86400)
        let date = LocalDate.ofEpochDay(localEpochDay)
        let time = LocalTime.ofNanoOfDay(secsOfDay * 1000000000 + Int64(nanoOfSecond))
        return LocalDateTime(date, time)
    }

    /**
     * 结合时区偏移，将本日期时间换算为纪元秒。
     * @param offset 时区偏移
     * @return 自 1970-01-01T00:00:00Z 起的秒数
     */
    public func toEpochSecond(offset: ZoneOffset): Int64 {
        let epochDay = this.date.toEpochDay()
        let secsOfDay = this.time.toNanoOfDay() / 1000000000
        return epochDay * 86400 + secsOfDay - Int64(offset.getTotalSeconds())
    }

    /**
     * 返回年份。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.date.getYear()
    }

    /**
     * 返回月份枚举。
     * @return 月
     */
    public func getMonth(): Month {
        return this.date.getMonth()
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.date.getMonthValue()
    }

    /**
     * 返回月中的第几天。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.date.getDayOfMonth()
    }

    /**
     * 返回年中的第几天。
     * @return 年中的第几天
     */
    public func getDayOfYear(): Int32 {
        return this.date.getDayOfYear()
    }

    /**
     * 返回星期几。
     * @return 星期
     */
    public func getDayOfWeek(): DayOfWeek {
        return this.date.getDayOfWeek()
    }

    /**
     * 返回小时。
     * @return 时
     */
    public func getHour(): Int32 {
        return this.time.getHour()
    }

    /**
     * 返回分钟。
     * @return 分
     */
    public func getMinute(): Int32 {
        return this.time.getMinute()
    }

    /**
     * 返回秒。
     * @return 秒
     */
    public func getSecond(): Int32 {
        return this.time.getSecond()
    }

    /**
     * 返回纳秒。
     * @return 纳秒
     */
    public func getNano(): Int32 {
        return this.time.getNano()
    }

    /**
     * 替换日期部分，返回新日期时间。
     * @param date 新日期
     * @return 调整后的日期时间
     */
    public func withDate(date: LocalDate): LocalDateTime {
        return LocalDateTime(date, this.time)
    }

    /**
     * 替换时间部分，返回新日期时间。
     * @param time 新时间
     * @return 调整后的日期时间
     */
    public func withTime(time: LocalTime): LocalDateTime {
        return LocalDateTime(this.date, time)
    }

    /**
     * 设置年份，返回新日期时间。
     * @param year 新年
     * @return 调整后的日期时间
     */
    public func withYear(year: Int32): LocalDateTime {
        return LocalDateTime(this.date.withYear(year), this.time)
    }

    /**
     * 设置月份，返回新日期时间。
     * @param month 新月
     * @return 调整后的日期时间
     */
    public func withMonth(month: Int32): LocalDateTime {
        return LocalDateTime(this.date.withMonth(month), this.time)
    }

    /**
     * 设置月中的第几天，返回新日期时间。
     * @param day 新日
     * @return 调整后的日期时间
     */
    public func withDayOfMonth(day: Int32): LocalDateTime {
        return LocalDateTime(this.date.withDayOfMonth(day), this.time)
    }

    /**
     * 设置年中的第几天，返回新日期时间。
     * @param dayOfYear 年中的第几天
     * @return 调整后的日期时间
     */
    public func withDayOfYear(dayOfYear: Int32): LocalDateTime {
        return LocalDateTime(this.date.withDayOfYear(dayOfYear), this.time)
    }

    /**
     * 设置小时，返回新日期时间。
     * @param hour 新时
     * @return 调整后的日期时间
     */
    public func withHour(hour: Int32): LocalDateTime {
        return LocalDateTime(this.date, this.time.withHour(hour))
    }

    /**
     * 设置分钟，返回新日期时间。
     * @param minute 新分
     * @return 调整后的日期时间
     */
    public func withMinute(minute: Int32): LocalDateTime {
        return LocalDateTime(this.date, this.time.withMinute(minute))
    }

    /**
     * 设置秒，返回新日期时间。
     * @param second 新秒
     * @return 调整后的日期时间
     */
    public func withSecond(second: Int32): LocalDateTime {
        return LocalDateTime(this.date, this.time.withSecond(second))
    }

    /**
     * 设置纳秒，返回新日期时间。
     * @param nano 新纳秒
     * @return 调整后的日期时间
     */
    public func withNano(nano: Int32): LocalDateTime {
        return LocalDateTime(this.date, this.time.withNano(nano))
    }

    /**
     * 返回加上指定年数后的日期时间。
     * @param years 年数，可为负
     * @return 调整后的日期时间
     */
    public func plusYears(years: Int64): LocalDateTime {
        return LocalDateTime(this.date.plusYears(years), this.time)
    }

    /**
     * 返回加上指定月数后的日期时间。
     * @param months 月数，可为负
     * @return 调整后的日期时间
     */
    public func plusMonths(months: Int64): LocalDateTime {
        return LocalDateTime(this.date.plusMonths(months), this.time)
    }

    /**
     * 返回加上指定周数后的日期时间。
     * @param weeks 周数，可为负
     * @return 调整后的日期时间
     */
    public func plusWeeks(weeks: Int64): LocalDateTime {
        return LocalDateTime(this.date.plusWeeks(weeks), this.time)
    }

    /**
     * 返回加上指定天数后的日期时间。
     * @param days 天数，可为负
     * @return 调整后的日期时间
     */
    public func plusDays(days: Int64): LocalDateTime {
        return LocalDateTime(this.date.plusDays(days), this.time)
    }

    // 核心：加上一个日内纳秒偏移（任意大小、可正可负），用 floor 拆分正确处理跨天与负值。
    func plusNanoAmount(nanosToAdd: Int64): LocalDateTime {
        let addDays = floorDiv(nanosToAdd, 86400000000000)
        let addRem = floorMod(nanosToAdd, 86400000000000)
        var totalDay = this.date.toEpochDay() + addDays
        var totalNanos = this.time.toNanoOfDay() + addRem
        totalDay = totalDay + floorDiv(totalNanos, 86400000000000)
        totalNanos = floorMod(totalNanos, 86400000000000)
        return LocalDateTime(LocalDate.ofEpochDay(totalDay), LocalTime.ofNanoOfDay(totalNanos))
    }

    /**
     * 返回加上指定小时数后的日期时间，跨天部分进位到日期。
     * @param hours 小时数，可为负
     * @return 调整后的日期时间
     */
    public func plusHours(hours: Int64): LocalDateTime {
        return this.plusNanoAmount(hours * 3600000000000)
    }

    /**
     * 返回加上指定分钟数后的日期时间。
     * @param minutes 分钟数，可为负
     * @return 调整后的日期时间
     */
    public func plusMinutes(minutes: Int64): LocalDateTime {
        return this.plusNanoAmount(minutes * 60000000000)
    }

    /**
     * 返回加上指定秒数后的日期时间。
     * @param seconds 秒数，可为负
     * @return 调整后的日期时间
     */
    public func plusSeconds(seconds: Int64): LocalDateTime {
        return this.plusNanoAmount(seconds * 1000000000)
    }

    /**
     * 返回加上指定纳秒数后的日期时间，跨天部分进位到日期。
     * @param nanos 纳秒数，可为负
     * @return 调整后的日期时间
     */
    public func plusNanos(nanos: Int64): LocalDateTime {
        return this.plusNanoAmount(nanos)
    }

    /**
     * 返回减去指定年数后的日期时间。
     * @param years 年数，可为负
     * @return 调整后的日期时间
     */
    public func minusYears(years: Int64): LocalDateTime {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定月数后的日期时间。
     * @param months 月数，可为负
     * @return 调整后的日期时间
     */
    public func minusMonths(months: Int64): LocalDateTime {
        return this.plusMonths(-months)
    }

    /**
     * 返回减去指定周数后的日期时间。
     * @param weeks 周数，可为负
     * @return 调整后的日期时间
     */
    public func minusWeeks(weeks: Int64): LocalDateTime {
        return this.plusWeeks(-weeks)
    }

    /**
     * 返回减去指定天数后的日期时间。
     * @param days 天数，可为负
     * @return 调整后的日期时间
     */
    public func minusDays(days: Int64): LocalDateTime {
        return this.plusDays(-days)
    }

    /**
     * 返回减去指定小时数后的日期时间。
     * @param hours 小时数，可为负
     * @return 调整后的日期时间
     */
    public func minusHours(hours: Int64): LocalDateTime {
        return this.plusHours(-hours)
    }

    /**
     * 返回减去指定分钟数后的日期时间。
     * @param minutes 分钟数，可为负
     * @return 调整后的日期时间
     */
    public func minusMinutes(minutes: Int64): LocalDateTime {
        return this.plusMinutes(-minutes)
    }

    /**
     * 返回减去指定秒数后的日期时间。
     * @param seconds 秒数，可为负
     * @return 调整后的日期时间
     */
    public func minusSeconds(seconds: Int64): LocalDateTime {
        return this.plusSeconds(-seconds)
    }

    /**
     * 返回减去指定纳秒数后的日期时间。
     * @param nanos 纳秒数，可为负
     * @return 调整后的日期时间
     */
    public func minusNanos(nanos: Int64): LocalDateTime {
        return this.plusNanos(-nanos)
    }

    /**
     * 判断本日期时间是否严格晚于另一日期时间（先比日期，再比时间）。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: LocalDateTime): Bool {
        if (this.date.isAfter(other.date)) { return true }
        if (this.date.isBefore(other.date)) { return false }
        return this.time.isAfter(other.time)
    }

    /**
     * 判断本日期时间是否严格早于另一日期时间。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: LocalDateTime): Bool {
        if (this.date.isBefore(other.date)) { return true }
        if (this.date.isAfter(other.date)) { return false }
        return this.time.isBefore(other.time)
    }

    /**
     * 判断本日期时间是否与另一日期时间相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func isEqual(other: LocalDateTime): Bool {
        return this.date.isEqual(other.date) && this.time.toNanoOfDay() == other.time.toNanoOfDay()
    }

    /**
     * 与另一日期时间比较先后顺序。
     * @param other 比较对象
     * @return 本对象早于返回 -1，相等返回 0，晚于返回 1
     */
    public func compareTo(other: LocalDateTime): Int32 {
        let cmpDate = this.date.compareTo(other.date)
        if (cmpDate != 0) {
            return if (cmpDate > 0) { 1 } else { -1 }
        }
        return this.time.compareTo(other.time)
    }

    /**
     * 返回 ISO-8601 日期时间字符串，日期与时间之间以 {@code T} 连接。
     * @return 日期时间文本
     */
    public func toString(): String {
        return this.date.toString() + "T" + this.time.toString()
    }

    /**
     * 判断是否支持指定字段（日期或时间任一部分支持即可）。
     * @param field 要检查的字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return this.date.isSupported(field) || this.time.isSupported(field)
    }

    /**
     * 返回指定字段的合法取值范围。
     * @param field 要查询的字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        if (this.date.isSupported(field)) {
            return this.date.range(field)
        }
        return this.time.range(field)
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
     */
    public func getLong(field: TemporalField): Int64 {
        if (this.date.isSupported(field)) {
            return this.date.getLong(field)
        }
        return this.time.getLong(field)
    }

    /**
     * 使用指定查询从本日期时间提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 判断是否支持指定时间单位（日期或时间任一部分支持即可）。
     * @param unit 要检查的单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return this.date.isSupportedUnit(unit) || this.time.isSupportedUnit(unit)
    }

    /**
     * 使用调整器调整本日期时间。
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
        if (name == ChronoField.YEAR.name()) { return this.withYear(Int32(newValue)) }
        if (name == ChronoField.MONTH_OF_YEAR.name()) { return this.withMonth(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_MONTH.name()) { return this.withDayOfMonth(Int32(newValue)) }
        if (name == ChronoField.DAY_OF_YEAR.name()) { return this.withDayOfYear(Int32(newValue)) }
        if (name == ChronoField.EPOCH_DAY.name()) { return LocalDateTime(LocalDate.ofEpochDay(newValue), this.time) }
        if (name == ChronoField.HOUR_OF_DAY.name()) { return this.withHour(Int32(newValue)) }
        if (name == ChronoField.MINUTE_OF_HOUR.name()) { return this.withMinute(Int32(newValue)) }
        if (name == ChronoField.SECOND_OF_MINUTE.name()) { return this.withSecond(Int32(newValue)) }
        if (name == ChronoField.NANO_OF_SECOND.name()) { return this.withNano(Int32(newValue)) }
        if (name == ChronoField.NANO_OF_DAY.name()) { return LocalDateTime(this.date, LocalTime.ofNanoOfDay(newValue)) }
        if (name == ChronoField.SECOND_OF_DAY.name()) { return LocalDateTime(this.date, LocalTime.ofSecondOfDay(newValue)) }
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
        if (name == ChronoUnit.YEARS.name()) { return this.plusYears(amountToAdd) }
        if (name == ChronoUnit.MONTHS.name()) { return this.plusMonths(amountToAdd) }
        if (name == ChronoUnit.WEEKS.name()) { return this.plusWeeks(amountToAdd) }
        if (name == ChronoUnit.DAYS.name()) { return this.plusDays(amountToAdd) }
        if (name == ChronoUnit.HOURS.name()) { return this.plusHours(amountToAdd) }
        if (name == ChronoUnit.MINUTES.name()) { return this.plusMinutes(amountToAdd) }
        if (name == ChronoUnit.SECONDS.name()) { return this.plusSeconds(amountToAdd) }
        if (name == ChronoUnit.NANOS.name()) { return this.plusNanos(amountToAdd) }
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
     * 计算本日期时间到结束日期时间之间按指定单位的数量。
     * @param endExclusive 结束日期时间（不含）
     * @param unit 单位
     * @return 单位数量
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = LocalDateTime.from(endExclusive)
        let name = unit.name()
        let thisNanos = this.date.toEpochDay() * 86400000000000 + this.time.toNanoOfDay()
        let endNanos = end.date.toEpochDay() * 86400000000000 + end.time.toNanoOfDay()
        let nanoDiff = endNanos - thisNanos
        if (name == ChronoUnit.NANOS.name()) { return nanoDiff }
        if (name == ChronoUnit.MICROS.name()) { return nanoDiff / 1000 }
        if (name == ChronoUnit.MILLIS.name()) { return nanoDiff / 1000000 }
        if (name == ChronoUnit.SECONDS.name()) { return nanoDiff / 1000000000 }
        if (name == ChronoUnit.MINUTES.name()) { return nanoDiff / 60000000000 }
        if (name == ChronoUnit.HOURS.name()) { return nanoDiff / 3600000000000 }
        if (name == ChronoUnit.HALF_DAYS.name()) { return nanoDiff / 43200000000000 }
        if (name == ChronoUnit.DAYS.name()) { return floorDiv(nanoDiff, 86400000000000) }
        if (name == ChronoUnit.WEEKS.name()) { return floorDiv(nanoDiff, 604800000000000) }
        let thisProleptic = Int64(this.date.getYear()) * 12 + Int64(this.date.getMonthValue())
        let endProleptic = Int64(end.date.getYear()) * 12 + Int64(end.date.getMonthValue())
        var monthDiff = endProleptic - thisProleptic
        let plused = this.plusMonths(monthDiff)
        if (monthDiff > 0 && plused.isAfter(end)) {
            monthDiff = monthDiff - 1
        } else if (monthDiff < 0 && plused.isBefore(end)) {
            monthDiff = monthDiff + 1
        }
        if (name == ChronoUnit.MONTHS.name()) { return monthDiff }
        if (name == ChronoUnit.YEARS.name()) { return monthDiff / 12 }
        if (name == ChronoUnit.DECADES.name()) { return monthDiff / 120 }
        if (name == ChronoUnit.CENTURIES.name()) { return monthDiff / 1200 }
        if (name == ChronoUnit.MILLENNIA.name()) { return monthDiff / 12000 }
        if (name == ChronoUnit.ERAS.name()) {
            let thisEra = if (this.date.getYear() >= 0) { 1 } else { 0 }
            let endEra = if (end.date.getYear() >= 0) { 1 } else { 0 }
            return Int64(endEra - thisEra)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }
}
