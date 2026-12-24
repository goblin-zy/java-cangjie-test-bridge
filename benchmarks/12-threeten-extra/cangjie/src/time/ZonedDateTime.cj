package threeten4cj.time

/**
 * 带时区的日期时间，例如 {@code 2026-09-27T10:15:30+08:00[Asia/Shanghai]}。
 *
 * 对应 Java 的 {@code java.time.ZonedDateTime}，由 [LocalDateTime]、[ZoneOffset] 与 [ZoneId]
 * 组合而成，可处理时区偏移与（简化实现下的）夏令时间隙/重叠。本类为不可变值类型，
 * 实现 [Temporal]；所有日期时间运算后都会通过 [resolveOffset] 重新解析偏移。
 */
public class ZonedDateTime <: ToString & Temporal {

    // 本地日期时间、解析出的偏移、所属时区
    var dateTime: LocalDateTime
    var offset: ZoneOffset
    var zone: ZoneId

    init(dateTime: LocalDateTime, offset: ZoneOffset, zone: ZoneId) {
        this.dateTime = dateTime
        this.offset = offset
        this.zone = zone
    }

    /**
     * 按本地日期时间与时区创建，偏移由时区规则解析。
     * @param localDateTime 本地日期时间
     * @param zone 时区
     * @return 对应的带时区日期时间
     */
    public static func of(localDateTime: LocalDateTime, zone: ZoneId): ZonedDateTime {
        let offset = zone.getRules().getOffset(localDateTime)
        return ZonedDateTime(localDateTime, offset, zone)
    }

    /**
     * 按日期、时间与时区创建。
     * @param localDate 日期
     * @param localTime 时间
     * @param zone 时区
     * @return 对应的带时区日期时间
     */
    public static func of(localDate: LocalDate, localTime: LocalTime, zone: ZoneId): ZonedDateTime {
        return ZonedDateTime.of(LocalDateTime.of(localDate, localTime), zone)
    }

    /**
     * 按年、月、日、时、分、秒、纳秒与时区创建。
     * @param year 年
     * @param month 月
     * @param day 日
     * @param hour 时
     * @param minute 分
     * @param second 秒
     * @param nano 纳秒
     * @param zone 时区
     * @return 对应的带时区日期时间
     */
    public static func of(year: Int32, month: Int32, day: Int32, hour: Int32, minute: Int32, second: Int32, nano: Int32, zone: ZoneId): ZonedDateTime {
        return ZonedDateTime.of(LocalDateTime.of(year, month, day, hour, minute, second, nano), zone)
    }

    /**
     * 按时刻与时区创建，先取该时刻在时区下的偏移，再换算为本地日期时间。
     * @param instant UTC 时刻
     * @param zone 时区
     * @return 对应的带时区日期时间
     */
    public static func ofInstant(instant: Instant, zone: ZoneId): ZonedDateTime {
        let rules = zone.getRules()
        let offset = rules.getOffset(instant)
        let epochSeconds = instant.getEpochSecond() + Int64(offset.getTotalSeconds())
        let days = floorDiv(epochSeconds, 86400)
        let secsOfDay = floorMod(epochSeconds, 86400)
        let date = LocalDate.ofEpochDay(days)
        let time = LocalTime.ofSecondOfDay(secsOfDay)
        let dateTime = LocalDateTime.of(date, time)
        return ZonedDateTime(dateTime, offset, zone)
    }

    /**
     * 按本地日期时间、时区与首选偏移创建；处理夏令时间隙（无合法偏移）与重叠（多个偏移）。
     * @param localDateTime 本地日期时间
     * @param zone 时区
     * @param preferredOffset 首选偏移（重叠时优先采用）
     * @return 对应的带时区日期时间
     */
    public static func ofLocal(localDateTime: LocalDateTime, zone: ZoneId, preferredOffset: ZoneOffset): ZonedDateTime {
        let rules = zone.getRules()
        let validOffsets = rules.getValidOffsets(localDateTime)
        var offset = preferredOffset
        if (validOffsets.size == 0) {
            // 夏令时"春季向前"造成的间隙：按规则直接调整
            let transition = rules.getOffset(localDateTime)
            offset = transition
        } else if (validOffsets.size == 1) {
            offset = validOffsets[0]
        } else if (!ZonedDateTime.containsOffset(validOffsets, offset)) {
            // 重叠且首选偏移不在合法集合中：取第一个
            offset = validOffsets[0]
        }
        return ZonedDateTime(localDateTime, offset, zone)
    }

    /**
     * 返回系统默认时区的当前日期时间。
     * @return 当前带时区日期时间
     */
    public static func now(): ZonedDateTime {
        return ZonedDateTime.ofInstant(Instant.now(), ZoneId.systemDefault())
    }

    /**
     * 返回指定时区的当前日期时间。
     * @param zone 时区
     * @return 当前带时区日期时间
     */
    public static func now(zone: ZoneId): ZonedDateTime {
        return ZonedDateTime.ofInstant(Instant.now(), zone)
    }

    /**
     * 返回本地日期时间部分。
     * @return 本地日期时间
     */
    public func toLocalDateTime(): LocalDateTime {
        return this.dateTime
    }

    /**
     * 返回日期部分。
     * @return 日期
     */
    public func toLocalDate(): LocalDate {
        return this.dateTime.toLocalDate()
    }

    /**
     * 返回时间部分。
     * @return 时间
     */
    public func toLocalTime(): LocalTime {
        return this.dateTime.toLocalTime()
    }

    /**
     * 返回时区标识。
     * @return 时区
     */
    public func getZone(): ZoneId {
        return this.zone
    }

    /**
     * 返回 UTC 偏移。
     * @return 偏移
     */
    public func getOffset(): ZoneOffset {
        return this.offset
    }

    /**
     * 返回年。
     * @return 年
     */
    public func getYear(): Int32 {
        return this.dateTime.getYear()
    }

    /**
     * 返回月份数值（1-12）。
     * @return 月
     */
    public func getMonthValue(): Int32 {
        return this.dateTime.getMonthValue()
    }

    /**
     * 返回月份枚举。
     * @return 月
     */
    public func getMonth(): Month {
        return this.dateTime.getMonth()
    }

    /**
     * 返回日（1-31）。
     * @return 日
     */
    public func getDayOfMonth(): Int32 {
        return this.dateTime.getDayOfMonth()
    }

    /**
     * 返回年内天数（1-366）。
     * @return 年内天数
     */
    public func getDayOfYear(): Int32 {
        return this.dateTime.getDayOfYear()
    }

    /**
     * 返回星期。
     * @return 星期
     */
    public func getDayOfWeek(): DayOfWeek {
        return this.dateTime.getDayOfWeek()
    }

    /**
     * 返回小时（0-23）。
     * @return 小时
     */
    public func getHour(): Int32 {
        return this.dateTime.getHour()
    }

    /**
     * 返回分钟（0-59）。
     * @return 分钟
     */
    public func getMinute(): Int32 {
        return this.dateTime.getMinute()
    }

    /**
     * 返回秒（0-59）。
     * @return 秒
     */
    public func getSecond(): Int32 {
        return this.dateTime.getSecond()
    }

    /**
     * 返回纳秒（0-999999999）。
     * @return 纳秒
     */
    public func getNano(): Int32 {
        return this.dateTime.getNano()
    }

    /**
     * 在保持本地日期时间不变的前提下更换时区（偏移可能随之改变）。
     * @param zone 新时区
     * @return 调整后的带时区日期时间
     */
    public func withZoneSameLocal(zone: ZoneId): ZonedDateTime {
        return ZonedDateTime.ofLocal(this.dateTime, zone, this.offset)
    }

    /**
     * 在保持同一时刻不变的前提下更换时区（本地日期时间随之换算）。
     * @param zone 新时区
     * @return 调整后的带时区日期时间
     */
    public func withZoneSameInstant(zone: ZoneId): ZonedDateTime {
        return ZonedDateTime.ofInstant(this.toInstant(), zone)
    }

    /**
     * 将时区替换为表示当前偏移的固定偏移时区（丢弃时区规则）。
     * @return 调整后的带时区日期时间
     */
    public func withFixedOffsetZone(): ZonedDateTime {
        return ZonedDateTime(this.dateTime, this.offset, ZoneId.of(this.offset.getId()))
    }

    /**
     * 转换为 UTC 时刻。
     * @return 对应的时刻
     */
    public func toInstant(): Instant {
        let localEpochSeconds = this.dateTime.toLocalDate().toEpochDay() * 86400 + this.dateTime.toLocalTime().toSecondOfDay()
        return Instant.ofEpochSecond(localEpochSeconds - Int64(this.offset.getTotalSeconds()), Int64(this.dateTime.getNano()))
    }

    /**
     * 返回自纪元起的秒数。
     * @return 纪元秒
     */
    public func toEpochSecond(): Int64 {
        return this.toInstant().getEpochSecond()
    }

    /**
     * 设置年，返回新结果（重新解析偏移）。
     * @param year 新年
     * @return 调整后的带时区日期时间
     */
    public func withYear(year: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withYear(year))
    }

    /**
     * 设置月，返回新结果。
     * @param month 新月
     * @return 调整后的带时区日期时间
     */
    public func withMonth(month: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withMonth(month))
    }

    /**
     * 设置日，返回新结果。
     * @param dayOfMonth 新日
     * @return 调整后的带时区日期时间
     */
    public func withDayOfMonth(dayOfMonth: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withDayOfMonth(dayOfMonth))
    }

    /**
     * 设置年内天数，返回新结果。
     * @param dayOfYear 新的年内天数
     * @return 调整后的带时区日期时间
     */
    public func withDayOfYear(dayOfYear: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withDayOfYear(dayOfYear))
    }

    /**
     * 设置小时，返回新结果。
     * @param hour 新小时
     * @return 调整后的带时区日期时间
     */
    public func withHour(hour: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withHour(hour))
    }

    /**
     * 设置分钟，返回新结果。
     * @param minute 新分钟
     * @return 调整后的带时区日期时间
     */
    public func withMinute(minute: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withMinute(minute))
    }

    /**
     * 设置秒，返回新结果。
     * @param second 新秒
     * @return 调整后的带时区日期时间
     */
    public func withSecond(second: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withSecond(second))
    }

    /**
     * 设置纳秒，返回新结果。
     * @param nano 新纳秒
     * @return 调整后的带时区日期时间
     */
    public func withNano(nano: Int32): ZonedDateTime {
        return this.resolveOffset(this.dateTime.withNano(nano))
    }


    /**
     * 判断偏移集合中是否包含目标偏移。
     * @param offsets 偏移集合
     * @param target 目标偏移
     * @return 包含返回 true
     */
    static func containsOffset(offsets: Array<ZoneOffset>, target: ZoneOffset): Bool {
        var i: Int64 = 0
        while (i < offsets.size) {
            if (offsets[i].getTotalSeconds() == target.getTotalSeconds()) {
                return true
            }
            i = i + 1
        }
        return false
    }

    /**
     * 在本地日期时间改变后，按时区规则重新解析偏移，处理间隙与重叠。
     * @param newDateTime 新的本地日期时间
     * @return 重新解析后的带时区日期时间
     */
    func resolveOffset(newDateTime: LocalDateTime): ZonedDateTime {
        let rules = this.zone.getRules()
        let validOffsets = rules.getValidOffsets(newDateTime)
        var newOffset = this.offset
        if (validOffsets.size == 0) {
            let transition = rules.getOffset(newDateTime)
            newOffset = transition
        } else if (validOffsets.size == 1) {
            newOffset = validOffsets[0]
        } else if (!ZonedDateTime.containsOffset(validOffsets, newOffset)) {
            newOffset = validOffsets[0]
        }
        return ZonedDateTime(newDateTime, newOffset, this.zone)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusYears(years: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusYears(years))
    }

    /**
     * 返回加上指定月数后的结果。
     * @param months 月数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusMonths(months: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusMonths(months))
    }

    /**
     * 返回加上指定周数后的结果。
     * @param weeks 周数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusWeeks(weeks: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusWeeks(weeks))
    }

    /**
     * 返回加上指定天数后的结果。
     * @param days 天数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusDays(days: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusDays(days))
    }

    /**
     * 返回加上指定小时数后的结果。
     * @param hours 小时数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusHours(hours: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusHours(hours))
    }

    /**
     * 返回加上指定分钟数后的结果。
     * @param minutes 分钟数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusMinutes(minutes: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusMinutes(minutes))
    }

    /**
     * 返回加上指定秒数后的结果。
     * @param seconds 秒数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusSeconds(seconds: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusSeconds(seconds))
    }

    /**
     * 返回加上指定纳秒数后的结果。
     * @param nanos 纳秒数，可为负
     * @return 调整后的带时区日期时间
     */
    public func plusNanos(nanos: Int64): ZonedDateTime {
        return this.resolveOffset(this.dateTime.plusNanos(nanos))
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusYears(years: Int64): ZonedDateTime {
        return this.plusYears(-years)
    }

    /**
     * 返回减去指定月数后的结果。
     * @param months 月数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusMonths(months: Int64): ZonedDateTime {
        return this.plusMonths(-months)
    }

    /**
     * 返回减去指定周数后的结果。
     * @param weeks 周数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusWeeks(weeks: Int64): ZonedDateTime {
        return this.plusWeeks(-weeks)
    }

    /**
     * 返回减去指定天数后的结果。
     * @param days 天数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusDays(days: Int64): ZonedDateTime {
        return this.plusDays(-days)
    }

    /**
     * 返回减去指定小时数后的结果。
     * @param hours 小时数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusHours(hours: Int64): ZonedDateTime {
        return this.plusHours(-hours)
    }

    /**
     * 返回减去指定分钟数后的结果。
     * @param minutes 分钟数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusMinutes(minutes: Int64): ZonedDateTime {
        return this.plusMinutes(-minutes)
    }

    /**
     * 返回减去指定秒数后的结果。
     * @param seconds 秒数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusSeconds(seconds: Int64): ZonedDateTime {
        return this.plusSeconds(-seconds)
    }

    /**
     * 返回减去指定纳秒数后的结果。
     * @param nanos 纳秒数，可为负
     * @return 调整后的带时区日期时间
     */
    public func minusNanos(nanos: Int64): ZonedDateTime {
        return this.plusNanos(-nanos)
    }

    /**
     * 按时刻判断本日期时间是否晚于另一者。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: ZonedDateTime): Bool {
        return this.toInstant().isAfter(other.toInstant())
    }

    /**
     * 按时刻判断本日期时间是否早于另一者。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: ZonedDateTime): Bool {
        return this.toInstant().isBefore(other.toInstant())
    }

    /**
     * 按时刻判断两者是否表示同一瞬间。
     * @param other 比较对象
     * @return 相同时刻返回 true
     */
    public func isEqual(other: ZonedDateTime): Bool {
        return this.toInstant().compareTo(other.toInstant()) == 0
    }

    /**
     * 返回 ISO-8601 带时区日期时间字符串；时区标识与偏移相同时不重复附加方括号部分。
     * @return 日期时间文本
     */
    public func toString(): String {
        var result = this.dateTime.toString()
        result = result + this.offset.toString()
        if (this.zone.getId() != this.offset.getId()) {
            result = result + "[" + this.zone.getId() + "]"
        }
        return result
    }

    /**
     * 判断是否支持指定字段（委托给本地日期时间）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let fn = field.name()
        if (fn == ChronoField.INSTANT_SECONDS.name() || fn == ChronoField.OFFSET_SECONDS.name()) {
            return true
        }
        return this.dateTime.isSupported(field)
    }

    /**
     * 返回指定字段的合法范围。
     * @param field 字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        return this.dateTime.range(field)
    }

    /**
     * 以 Int32 读取指定字段。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        return this.dateTime.get(field)
    }

    /**
     * 以 Int64 读取指定字段。
     * @param field 字段
     * @return 字段值
     */
    public func getLong(field: TemporalField): Int64 {
        let fn = field.name()
        if (fn == ChronoField.INSTANT_SECONDS.name()) {
            return this.toEpochSecond()
        }
        if (fn == ChronoField.OFFSET_SECONDS.name()) {
            return Int64(this.getOffset().getTotalSeconds())
        }
        return this.dateTime.getLong(field)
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
     * 判断是否支持指定时间单位。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return this.dateTime.isSupportedUnit(unit)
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
        if (name == ChronoField.HOUR_OF_DAY.name()) { return this.withHour(Int32(newValue)) }
        if (name == ChronoField.MINUTE_OF_HOUR.name()) { return this.withMinute(Int32(newValue)) }
        if (name == ChronoField.SECOND_OF_MINUTE.name()) { return this.withSecond(Int32(newValue)) }
        if (name == ChronoField.NANO_OF_SECOND.name()) { return this.withNano(Int32(newValue)) }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 从时间对象中提取带时区日期时间（读取时刻字段后按 UTC 构造）。
     * @param temporal 待转换的时间对象
     * @return 对应的带时区日期时间
     */
    public static func from(temporal: TemporalAccessor): ZonedDateTime {
        let secs = temporal.getLong(ChronoField.INSTANT_SECONDS)
        let nanos = temporal.getLong(ChronoField.NANO_OF_SECOND)
        let instant = Instant.ofEpochSecond(secs, nanos)
        return ZonedDateTime.ofInstant(instant, ZoneId.of("UTC"))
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
     * 计算本日期时间到结束日期时间之间按指定单位的数量（按时刻计算）。
     * @param endExclusive 结束日期时间（不含）
     * @param unit 单位
     * @return 单位数量
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = ZonedDateTime.from(endExclusive)
        if (unit.isDateBased()) {
            return this.dateTime.until(end.dateTime, unit)
        }
        return this.toInstant().until(end.toInstant(), unit)
    }

    /**
     * 比较两个带时区日期时间：先按同一时刻（纪元秒），相同再按本地日期时间。
     * @param other 比较对象
     * @return 早于返回负，相同返回 0，晚于返回正
     */
    public func compareTo(other: ZonedDateTime): Int32 {
        let secs = this.toEpochSecond()
        let otherSecs = other.toEpochSecond()
        if (secs < otherSecs) { return -1 }
        if (secs > otherSecs) { return 1 }
        return this.dateTime.compareTo(other.dateTime)
    }

    /**
     * 判断两个带时区日期时间是否相等（本地日期时间、偏移、时区均相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: ZonedDateTime): Bool {
        return this.dateTime.equals(other.dateTime) &&
            this.offset.equals(other.offset) &&
            this.zone.equals(other.zone)
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.dateTime.hashCode()
    }
}
