package threeten4cj.time

import std.convert.*

/**
 * 仅包含小时与分钟的时间，例如 {@code 10:15}，不含秒、日期与时区。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.HourMinute}。本类为不可变值类型，
 * 实现 [Temporal]、[TemporalAdjuster]；提供字段读写、算术（按小时/分钟，跨天循环）、
 * 比较、格式化，以及与 [LocalTime]/[LocalDateTime]/[OffsetTime] 的组合转换。
 */
public class HourMinute <: ToString & Temporal & TemporalAdjuster {

    // 小时（0-23）、分钟（0-59）
    var hour: Int32
    var minute: Int32

    init(hour: Int32, minute: Int32) {
        this.hour = hour
        this.minute = minute
    }

    /** 午夜 00:00。 */
    public static let MIDNIGHT: HourMinute = HourMinute.of(0, 0)

    /**
     * 按小时、分钟创建。
     * @param hour 小时（0-23）
     * @param minute 分钟（0-59）
     * @return 对应的时间
     * @throws DateTimeException 当小时或分钟越界时
     */
    public static func of(hour: Int32, minute: Int32): HourMinute {
        if (hour < 0 || hour > 23) {
            throw DateTimeException("Invalid value for hour: " + hour.toString())
        }
        if (minute < 0 || minute > 59) {
            throw DateTimeException("Invalid value for minute: " + minute.toString())
        }
        return HourMinute(hour, minute)
    }

    /**
     * 返回当前时间对应的小时-分钟（当前实现为固定值）。
     * @return 小时-分钟
     */
    public static func now(): HourMinute {
        return HourMinute.from(LocalTime.now())
    }

    /**
     * 以指定时区的当前小时-分钟创建。
     * @param zone 时区
     * @return 小时-分钟
     */
    public static func now(zone: ZoneId): HourMinute {
        return HourMinute.from(LocalTime.now(zone))
    }

    /**
     * 将 {@code HH:MM} 文本解析为小时-分钟。
     * @param text 待解析文本
     * @return 对应的时间
     * @throws DateTimeParseException 当格式不正确时
     */
    /**
     * 使用指定格式化器解析文本。
     *
     * 与上游一致：文本先交由 `formatter` 解析，再从其字段构造结果。
     * 当 `formatter` 无法解析该文本时，抛出 `formatter` 自身的解析异常。
     * @param text 文本
     * @param formatter 格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当 formatter 无法解析该文本时
     */
    public static func parse(text: String, formatter: DateTimeFormatter): HourMinute {
        return HourMinute.from(formatter.parse(text))
    }
    public static func parse(text: String): HourMinute {
        if (text.size < 5) {
            throw DateTimeParseException("Invalid hour-minute format", text, 0)
        }
        let hourStr = text[0..2]
        let minuteStr = text[3..5]
        let hour = Int32.parse(hourStr)
        let minute = Int32.parse(minuteStr)
        return HourMinute.of(hour, minute)
    }

    /**
     * 从时间访问对象读取小时、分钟构造。
     * @param temporal 时间访问对象
     * @return 对应的时间
     * @throws DateTimeException 当缺少所需字段时
     */
    public static func from(temporal: TemporalAccessor): HourMinute {
        let same = temporal as HourMinute
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        if (temporal.isSupported(ChronoField.HOUR_OF_DAY) &&
            temporal.isSupported(ChronoField.MINUTE_OF_HOUR)) {
            return HourMinute.of(Int32(temporal.getLong(ChronoField.HOUR_OF_DAY)),
                Int32(temporal.getLong(ChronoField.MINUTE_OF_HOUR)))
        }
        throw DateTimeException("Unable to obtain HourMinute from TemporalAccessor")
    }

    /**
     * 判断是否支持指定单位（分钟、小时、半天）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        return unit.name() == ChronoUnit.MINUTES.name() ||
            unit.name() == ChronoUnit.HOURS.name() ||
            unit.name() == ChronoUnit.HALF_DAYS.name()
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
     * 返回小时。
     * @return 小时
     */
    public func getHour(): Int32 {
        return this.hour
    }

    /**
     * 返回分钟。
     * @return 分钟
     */
    public func getMinute(): Int32 {
        return this.minute
    }

    /**
     * 更换小时，返回新对象。
     * @param hour 新小时
     * @return 调整后的时间
     */
    public func withHour(hour: Int32): HourMinute {
        return HourMinute.of(hour, this.minute)
    }

    /**
     * 更换分钟，返回新对象。
     * @param minute 新分钟
     * @return 调整后的时间
     */
    public func withMinute(minute: Int32): HourMinute {
        return HourMinute.of(this.hour, minute)
    }

    /**
     * 返回加上指定小时数后的结果（按 24 小时循环）。
     * @param hours 小时数，可为负
     * @return 调整后的时间
     */
    public func plusHours(hours: Int64): HourMinute {
        let newHour = Int32((Int64(this.hour) + hours) % 24)
        let adjustedHour = if (newHour < 0) { newHour + 24 } else { newHour }
        return HourMinute.of(adjustedHour, this.minute)
    }

    /**
     * 返回加上指定分钟数后的结果（按天循环）。
     * @param minutes 分钟数，可为负
     * @return 调整后的时间
     */
    public func plusMinutes(minutes: Int64): HourMinute {
        let totalMinutes = Int64(this.hour) * 60 + Int64(this.minute) + minutes
        let wrapped = floorMod(totalMinutes, 1440)
        let newHour = Int32(floorDiv(wrapped, 60))
        let newMinute = Int32(floorMod(wrapped, 60))
        return HourMinute.of(newHour, newMinute)
    }

    /**
     * 返回减去指定小时数后的结果。
     * @param hours 小时数
     * @return 调整后的时间
     */
    public func minusHours(hours: Int64): HourMinute {
        return this.plusHours(-hours)
    }

    /**
     * 返回减去指定分钟数后的结果。
     * @param minutes 分钟数
     * @return 调整后的时间
     */
    public func minusMinutes(minutes: Int64): HourMinute {
        return this.plusMinutes(-minutes)
    }

    /**
     * 转换为 [LocalTime]（秒、纳秒为零）。
     * @return 对应的本地时间
     */
    public func toLocalTime(): LocalTime {
        return LocalTime.of(this.hour, this.minute)
    }

    /**
     * 与日期组合为 [LocalDateTime]。
     * @param date 日期
     * @return 对应的日期时间
     */
    public func atDate(date: LocalDate): LocalDateTime {
        return LocalDateTime.of(date, this.toLocalTime())
    }

    /**
     * 判断是否晚于另一时间。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: HourMinute): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一时间。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: HourMinute): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 比较两个时间（先比小时、再比分钟）。
     * @param other 比较对象
     * @return 比较差值
     */
    public func compareTo(other: HourMinute): Int32 {
        let cmp = this.hour - other.hour
        if (cmp != 0) { return cmp }
        return this.minute - other.minute
    }

    /**
     * 判断两个时间是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: HourMinute): Bool {
        return this.hour == other.hour && this.minute == other.minute
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.hour) * 100 + Int64(this.minute)
    }

    /**
     * 判断是否支持指定字段（天内小时、小时内分钟）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let n = field.name()
        return n == ChronoField.HOUR_OF_DAY.name() || n == ChronoField.MINUTE_OF_HOUR.name() ||
            n == ChronoField.HOUR_OF_AMPM.name() || n == ChronoField.AMPM_OF_DAY.name()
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
        let n = field.name()
        if (n == ChronoField.HOUR_OF_DAY.name()) { return this.hour }
        if (n == ChronoField.MINUTE_OF_HOUR.name()) { return this.minute }
        if (n == ChronoField.HOUR_OF_AMPM.name()) { return this.hour % 12 }
        if (n == ChronoField.AMPM_OF_DAY.name()) { return this.hour / 12 }
        throw UnsupportedTemporalTypeException("Unsupported field: " + n)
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
     * 将目标时间对象的小时、分钟调整为本对象的值。
     * @param temporal 待调整的时间对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.HOUR_OF_DAY, Int64(this.hour)).withField(ChronoField.MINUTE_OF_HOUR, Int64(this.minute))
    }

    /**
     * 使用调整器调整。
     * @param adjuster 调整器
     * @return 调整后的时间
     * @throws DateTimeException 当结果不是 HourMinute 时
     */
    public func `with`(adjuster: TemporalAdjuster): HourMinute {
        let r = adjuster.adjustInto(this)
        let res = r as HourMinute
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Adjuster result is not HourMinute")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的时间
     * @throws DateTimeException 当结果不是 HourMinute 时
     */
    public func `with`(field: TemporalField, newValue: Int64): HourMinute {
        if (field is ChronoField) {
            let n = field.name()
            if (n == ChronoField.MINUTE_OF_HOUR.name()) {
                return this.withMinute(Int32(newValue))
            }
            if (n == ChronoField.HOUR_OF_DAY.name()) {
                return this.withHour(Int32(newValue))
            }
            if (n == ChronoField.MINUTE_OF_DAY.name()) {
                return this.plusMinutes(newValue - (Int64(this.hour) * 60 + Int64(this.minute)))
            }
            if (n == ChronoField.HOUR_OF_AMPM.name()) {
                let ampm = this.hour / 12
                return this.withHour(Int32(newValue) + ampm * 12)
            }
            if (n == ChronoField.AMPM_OF_DAY.name()) {
                let hourOfAmPm = this.hour % 12
                return this.withHour(Int32(newValue) * 12 + hourOfAmPm)
            }
        }
        let r = field.adjustInto(this, newValue)
        let res = r as HourMinute
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Field result is not HourMinute")
        }
    }

    /**
     * 加上指定时间量。
     * @param amount 时间量
     * @return 调整后的时间
     * @throws DateTimeException 当结果不是 HourMinute 时
     */
    public func plus(amount: TemporalAmount): HourMinute {
        let r = amount.addTo(this)
        let res = r as HourMinute
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not HourMinute")
        }
    }

    /**
     * 减去指定时间量。
     * @param amount 时间量
     * @return 调整后的时间
     * @throws DateTimeException 当结果不是 HourMinute 时
     */
    public func minus(amount: TemporalAmount): HourMinute {
        let r = amount.subtractFrom(this)
        let res = r as HourMinute
        match (res) {
            case Some(x) => return x
            case None => throw DateTimeException("Amount result is not HourMinute")
        }
    }

    /**
     * 加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位（分钟、小时、半天）
     * @return 调整后的时间
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plus(amountToAdd: Int64, unit: TemporalUnit): HourMinute {
        if (unit.name() == ChronoUnit.MINUTES.name()) {
            return this.plusMinutes(amountToAdd)
        }
        if (unit.name() == ChronoUnit.HOURS.name()) {
            return this.plusHours(amountToAdd)
        }
        if (unit.name() == ChronoUnit.HALF_DAYS.name()) {
            return this.plusHours((amountToAdd % 2) * 12)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的时间
     */
    public func minus(amountToSubtract: Int64, unit: TemporalUnit): HourMinute {
        return this.plus(-amountToSubtract, unit)
    }

    /**
     * 计算到另一时间按指定单位的数量。
     * @param endExclusive 结束时间（不含）
     * @param unit 单位（分钟、小时、半天）
     * @return 数量
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = HourMinute.from(endExclusive)
        let minutesUntil = (Int64(end.hour) * 60 + Int64(end.minute)) -
            (Int64(this.hour) * 60 + Int64(this.minute))
        if (unit.name() == ChronoUnit.MINUTES.name()) {
            return minutesUntil
        }
        if (unit.name() == ChronoUnit.HOURS.name()) {
            return minutesUntil / 60
        }
        if (unit.name() == ChronoUnit.HALF_DAYS.name()) {
            return minutesUntil / (12 * 60)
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
     * 与偏移量组合为 [OffsetTime]。
     * @param offset 区域偏移
     * @return 对应的带偏移时间
     */
    public func atOffset(offset: ZoneOffset): OffsetTime {
        return OffsetTime.of(this.toLocalTime(), offset)
    }

    /**
     * 返回 {@code HH:MM} 文本。
     * @return 时间文本
     */
    public func toString(): String {
        var result = ""
        if (this.hour < 10) { result = result + "0" }
        result = result + this.hour.toString()
        result = result + ":"
        if (this.minute < 10) { result = result + "0" }
        result = result + this.minute.toString()
        return result
    }
}
