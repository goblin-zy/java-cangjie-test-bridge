package threeten4cj.time

import std.time.DateTime
import std.convert.*

/**
 * ISO-8601 历法下的不带时区时间，例如 {@code 10:15:30}，精度到纳秒。
 *
 * 对应 Java 的 {@code java.time.LocalTime}，仅包含时、分、秒、纳秒，不含日期与时区。
 * 本类为不可变值类型，所有调整、加减操作均返回新实例；同时实现 [Temporal] 接口。
 *
 * 时间取值范围为 [MIN]（00:00，午夜）到 [MAX]（23:59:59.999999999）。
 */
public class LocalTime <: ToString & Temporal {

    /** 午夜 00:00。 */
    public static let MIDNIGHT: LocalTime = LocalTime(0, 0, 0, 0)
    /** 正午 12:00。 */
    public static let NOON: LocalTime = LocalTime(12, 0, 0, 0)
    /** 最小时间（午夜 00:00）。 */
    public static let MIN: LocalTime = LocalTime(0, 0, 0, 0)
    /** 最大时间（23:59:59.999999999）。 */
    public static let MAX: LocalTime = LocalTime(23, 59, 59, 999999999)

    // 时（0-23）、分（0-59）、秒（0-59）、秒内纳秒（0-999999999）
    var hour: Int32
    var minute: Int32
    var second: Int32
    var nano: Int32

    init(hour: Int32, minute: Int32, second: Int32, nano: Int32) {
        this.hour = hour
        this.minute = minute
        this.second = second
        this.nano = nano
    }

    /**
     * 按时、分创建时间（秒与纳秒为 0）。
     * @param hour 时（0-23）
     * @param minute 分（0-59）
     * @return 对应的时间
     * @throws DateTimeException 当时或分超出范围时
     */
    public static func of(hour: Int32, minute: Int32): LocalTime {
        return LocalTime.of(hour, minute, 0, 0)
    }

    /**
     * 按时、分、秒创建时间（纳秒为 0）。
     * @param hour 时（0-23）
     * @param minute 分（0-59）
     * @param second 秒（0-59）
     * @return 对应的时间
     * @throws DateTimeException 当任一部分超出范围时
     */
    public static func of(hour: Int32, minute: Int32, second: Int32): LocalTime {
        return LocalTime.of(hour, minute, second, 0)
    }

    /**
     * 按时、分、秒、纳秒创建时间，并校验各部分合法性。
     * @param hour 时（0-23）
     * @param minute 分（0-59）
     * @param second 秒（0-59）
     * @param nano 秒内纳秒（0-999999999）
     * @return 对应的时间
     * @throws DateTimeException 当任一部分超出范围时
     */
    public static func of(hour: Int32, minute: Int32, second: Int32, nano: Int32): LocalTime {
        if (hour < 0 || hour > 23) {
            throw DateTimeException("Invalid value for HourOfDay: " + hour.toString())
        }
        if (minute < 0 || minute > 59) {
            throw DateTimeException("Invalid value for MinuteOfHour: " + minute.toString())
        }
        if (second < 0 || second > 59) {
            throw DateTimeException("Invalid value for SecondOfMinute: " + second.toString())
        }
        if (nano < 0 || nano > 999999999) {
            throw DateTimeException("Invalid value for NanoOfSecond: " + nano.toString())
        }
        return LocalTime(hour, minute, second, nano)
    }

    /**
     * 以系统默认时区的当前时间创建。
     * @return 当前时间
     */
    public static func now(): LocalTime {
        let nowLocal = DateTime.now()
        return LocalTime(Int32(nowLocal.hour), Int32(nowLocal.minute), Int32(nowLocal.second), Int32(nowLocal.nanosecond))
    }

    /**
     * 以指定时区的当前时间创建。
     * @param zone 时区
     * @return 当前时间
     */
    public static func now(zone: ZoneId): LocalTime {
        let instant = Instant.now()
        let offset = zone.getRules().getOffset(instant).getTotalSeconds()
        let localSecs = instant.getEpochSecond() + Int64(offset)
        let nod = floorMod(localSecs, 86400) * 1000000000 + Int64(instant.getNano())
        return LocalTime.ofNanoOfDay(nod)
    }

    /**
     * 将 ISO-8601 时间字符串（如 {@code 10:15}、{@code 10:15:30}、{@code 10:15:30.123}）解析为时间。
     * @param text 时间文本
     * @return 解析得到的时间
     * @throws DateTimeParseException 当文本格式不合法时
     */
    public static func parse(text: String): LocalTime {
        if (text.size < 5) {
            throw DateTimeParseException("Invalid time format", text, 0)
        }
        let hourStr = text[0..2]
        let minuteStr = text[3..5]
        let hour = Int32.parse(hourStr)
        let minute = Int32.parse(minuteStr)
        if (text.size >= 8) {
            let secondStr = text[6..8]
            let second = Int32.parse(secondStr)
            if (text.size > 9) {
                let fracStr = text[9..text.size]
                if (fracStr.size > 9) {
                    throw DateTimeParseException("Invalid time format", text, 9)
                }
                var nanoStr = fracStr
                while (nanoStr.size < 9) {
                    nanoStr = nanoStr + "0"
                }
                let nano = Int32.parse(nanoStr)
                return LocalTime.of(hour, minute, second, nano)
            }
            return LocalTime.of(hour, minute, second, 0)
        }
        return LocalTime.of(hour, minute, 0, 0)
    }

    /**
     * 返回小时（0-23）。
     * @return 时
     */
    public func getHour(): Int32 {
        return this.hour
    }

    /**
     * 返回分钟（0-59）。
     * @return 分
     */
    public func getMinute(): Int32 {
        return this.minute
    }

    /**
     * 返回秒（0-59）。
     * @return 秒
     */
    public func getSecond(): Int32 {
        return this.second
    }

    /**
     * 返回秒内纳秒（0-999999999）。
     * @return 纳秒
     */
    public func getNano(): Int32 {
        return this.nano
    }

    /**
     * 设置小时，返回新时间。
     * @param hour 新时
     * @return 调整后的时间
     * @throws DateTimeException 当时非法时
     */
    public func withHour(hour: Int32): LocalTime {
        return LocalTime.of(hour, this.minute, this.second, this.nano)
    }

    /**
     * 设置分钟，返回新时间。
     * @param minute 新分
     * @return 调整后的时间
     * @throws DateTimeException 当分非法时
     */
    public func withMinute(minute: Int32): LocalTime {
        return LocalTime.of(this.hour, minute, this.second, this.nano)
    }

    /**
     * 设置秒，返回新时间。
     * @param second 新秒
     * @return 调整后的时间
     * @throws DateTimeException 当秒非法时
     */
    public func withSecond(second: Int32): LocalTime {
        return LocalTime.of(this.hour, this.minute, second, this.nano)
    }

    /**
     * 设置纳秒，返回新时间。
     * @param nano 新纳秒
     * @return 调整后的时间
     * @throws DateTimeException 当纳秒非法时
     */
    public func withNano(nano: Int32): LocalTime {
        return LocalTime.of(this.hour, this.minute, this.second, nano)
    }

    /**
     * 返回加上指定小时数后的时间，跨天部分按 24 小时环绕。
     * @param hours 要加的小时数，可为负
     * @return 调整后的时间
     */
    public func plusHours(hours: Int64): LocalTime {
        let hm = floorMod(hours, 24)
        return this.plusNanos(hm * 3600000000000)
    }

    /**
     * 返回加上指定分钟数后的时间，跨天部分按 24 小时环绕。
     * @param minutes 要加的分钟数，可为负
     * @return 调整后的时间
     */
    public func plusMinutes(minutes: Int64): LocalTime {
        let mm = floorMod(minutes, 1440)
        return this.plusNanos(mm * 60000000000)
    }

    /**
     * 返回加上指定秒数后的时间，跨天部分按 24 小时环绕。
     * @param seconds 要加的秒数，可为负
     * @return 调整后的时间
     */
    public func plusSeconds(seconds: Int64): LocalTime {
        let sm = floorMod(seconds, 86400)
        return this.plusNanos(sm * 1000000000)
    }

    /**
     * 返回加上指定纳秒数后的时间，按一天的纳秒总数取模环绕。
     * @param nanos 要加的纳秒数，可为负
     * @return 调整后的时间
     */
    public func plusNanos(nanos: Int64): LocalTime {
        let totalNanos = this.toNanoOfDay() + nanos
        let normalized = ((totalNanos % 86400000000000) + 86400000000000) % 86400000000000
        return LocalTime.ofNanoOfDay(normalized)
    }

    /**
     * 返回减去指定小时数后的时间。
     * @param hours 要减的小时数，可为负
     * @return 调整后的时间
     */
    public func minusHours(hours: Int64): LocalTime {
        return this.plusHours(-hours)
    }

    /**
     * 返回减去指定分钟数后的时间。
     * @param minutes 要减的分钟数，可为负
     * @return 调整后的时间
     */
    public func minusMinutes(minutes: Int64): LocalTime {
        return this.plusMinutes(-minutes)
    }

    /**
     * 返回减去指定秒数后的时间。
     * @param seconds 要减的秒数，可为负
     * @return 调整后的时间
     */
    public func minusSeconds(seconds: Int64): LocalTime {
        return this.plusSeconds(-seconds)
    }

    /**
     * 返回减去指定纳秒数后的时间。
     * @param nanos 要减的纳秒数，可为负
     * @return 调整后的时间
     */
    public func minusNanos(nanos: Int64): LocalTime {
        return this.plusNanos(-nanos)
    }

    /**
     * 返回自午夜起的纳秒数（0 到 86399999999999）。
     * @return 当天的纳秒数
     */
    public func toNanoOfDay(): Int64 {
        return Int64(this.hour) * 3600000000000 +
               Int64(this.minute) * 60000000000 +
               Int64(this.second) * 1000000000 +
               Int64(this.nano)
    }

    /**
     * 返回自午夜起的秒数（0 到 86399）。
     * @return 当天的秒数
     */
    public func toSecondOfDay(): Int64 {
        return Int64(this.hour) * 3600 + Int64(this.minute) * 60 + Int64(this.second)
    }

    /**
     * 将自午夜起的纳秒数转换为时间。
     * @param nanoOfDay 当天的纳秒数（0 到 86399999999999）
     * @return 对应的时间
     * @throws DateTimeException 当数值超出一天范围时
     */
    public static func ofNanoOfDay(nanoOfDay: Int64): LocalTime {
        if (nanoOfDay < 0 || nanoOfDay >= 86400000000000) {
            throw DateTimeException("Invalid value for NanoOfDay: " + nanoOfDay.toString())
        }
        let hour = Int32(nanoOfDay / 3600000000000)
        var remaining = nanoOfDay % 3600000000000
        let minute = Int32(remaining / 60000000000)
        remaining = remaining % 60000000000
        let second = Int32(remaining / 1000000000)
        let nano = Int32(remaining % 1000000000)
        return LocalTime(hour, minute, second, nano)
    }

    /**
     * 将自午夜起的秒数转换为时间。
     * @param secondOfDay 当天的秒数（0 到 86399）
     * @return 对应的时间
     * @throws DateTimeException 当数值超出一天范围时
     */
    public static func ofSecondOfDay(secondOfDay: Int64): LocalTime {
        if (secondOfDay < 0 || secondOfDay >= 86400) {
            throw DateTimeException("Invalid value for SecondOfDay: " + secondOfDay.toString())
        }
        let hour = Int32(secondOfDay / 3600)
        var remaining = secondOfDay % 3600
        let minute = Int32(remaining / 60)
        let second = Int32(remaining % 60)
        return LocalTime(hour, minute, second, 0)
    }

    /**
     * 判断本时间是否严格晚于另一时间。
     * @param other 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(other: LocalTime): Bool {
        return this.toNanoOfDay() > other.toNanoOfDay()
    }

    /**
     * 判断本时间是否严格早于另一时间。
     * @param other 比较对象
     * @return 早于返回 true
     */
    public func isBefore(other: LocalTime): Bool {
        return this.toNanoOfDay() < other.toNanoOfDay()
    }

    /**
     * 比较两个时间的先后。
     * @param other 比较对象
     * @return 早于返回 -1，相同返回 0，晚于返回 1
     */
    public func compareTo(other: LocalTime): Int32 {
        let a = this.toNanoOfDay()
        let b = other.toNanoOfDay()
        if (a < b) { return -1 }
        if (a > b) { return 1 }
        return 0
    }

    /**
     * 判断本时间是否与另一时间相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: LocalTime): Bool {
        return this.toNanoOfDay() == other.toNanoOfDay()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        let nod = this.toNanoOfDay()
        return nod ^ (nod >> 32)
    }

    /**
     * 返回 ISO-8601 时间字符串；秒与纳秒均为 0 时省略，纳秒非 0 时补全小数位。
     * @return 时间文本
     */
    public func toString(): String {
        var result = pad0(Int64(this.hour), 2)
        result = result + ":" + pad0(Int64(this.minute), 2)
        if (this.second > 0 || this.nano > 0) {
            result = result + ":" + pad0(Int64(this.second), 2)
            result = result + fracDot(this.nano)
        }
        return result
    }

    /**
     * 判断是否支持指定字段。
     * @param field 要检查的字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let name = field.name()
        return name == ChronoField.NANO_OF_SECOND.name() ||
               name == ChronoField.NANO_OF_DAY.name() ||
               name == ChronoField.MICRO_OF_SECOND.name() ||
               name == ChronoField.MICRO_OF_DAY.name() ||
               name == ChronoField.MILLI_OF_SECOND.name() ||
               name == ChronoField.MILLI_OF_DAY.name() ||
               name == ChronoField.SECOND_OF_MINUTE.name() ||
               name == ChronoField.SECOND_OF_DAY.name() ||
               name == ChronoField.MINUTE_OF_HOUR.name() ||
               name == ChronoField.MINUTE_OF_DAY.name() ||
               name == ChronoField.HOUR_OF_AMPM.name() ||
               name == ChronoField.HOUR_OF_DAY.name() ||
               name == ChronoField.AMPM_OF_DAY.name()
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
        if (name == ChronoField.HOUR_OF_DAY.name()) { return Int64(this.hour) }
        if (name == ChronoField.MINUTE_OF_HOUR.name()) { return Int64(this.minute) }
        if (name == ChronoField.SECOND_OF_MINUTE.name()) { return Int64(this.second) }
        if (name == ChronoField.NANO_OF_SECOND.name()) { return Int64(this.nano) }
        if (name == ChronoField.MICRO_OF_SECOND.name()) { return Int64(this.nano / 1000) }
        if (name == ChronoField.MILLI_OF_SECOND.name()) { return Int64(this.nano / 1000000) }
        if (name == ChronoField.HOUR_OF_AMPM.name()) { return Int64(this.hour % 12) }
        if (name == ChronoField.AMPM_OF_DAY.name()) { return Int64(this.hour / 12) }
        if (name == ChronoField.NANO_OF_DAY.name()) { return this.toNanoOfDay() }
        if (name == ChronoField.MICRO_OF_DAY.name()) { return this.toNanoOfDay() / 1000 }
        if (name == ChronoField.MILLI_OF_DAY.name()) { return this.toNanoOfDay() / 1000000 }
        if (name == ChronoField.SECOND_OF_DAY.name()) { return this.toSecondOfDay() }
        if (name == ChronoField.MINUTE_OF_DAY.name()) { return Int64(this.hour) * 60 + Int64(this.minute) }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 使用指定查询从本时间提取结果。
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
        return name == ChronoUnit.NANOS.name() ||
               name == ChronoUnit.MICROS.name() ||
               name == ChronoUnit.MILLIS.name() ||
               name == ChronoUnit.SECONDS.name() ||
               name == ChronoUnit.MINUTES.name() ||
               name == ChronoUnit.HOURS.name() ||
               name == ChronoUnit.HALF_DAYS.name()
    }

    /**
     * 使用调整器调整本时间。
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
        if (name == ChronoField.HOUR_OF_DAY.name()) { return this.withHour(Int32(newValue)) }
        if (name == ChronoField.MINUTE_OF_HOUR.name()) { return this.withMinute(Int32(newValue)) }
        if (name == ChronoField.SECOND_OF_MINUTE.name()) { return this.withSecond(Int32(newValue)) }
        if (name == ChronoField.NANO_OF_SECOND.name()) { return this.withNano(Int32(newValue)) }
        if (name == ChronoField.MICRO_OF_SECOND.name()) {
            return LocalTime.of(this.hour, this.minute, this.second, Int32(newValue * 1000) + this.nano % 1000)
        }
        if (name == ChronoField.MILLI_OF_SECOND.name()) {
            return LocalTime.of(this.hour, this.minute, this.second, Int32(newValue * 1000000) + this.nano % 1000000)
        }
        if (name == ChronoField.HOUR_OF_AMPM.name()) {
            return this.withHour(this.hour / 12 * 12 + Int32(newValue))
        }
        if (name == ChronoField.AMPM_OF_DAY.name()) {
            return this.withHour(Int32(newValue) * 12 + this.hour % 12)
        }
        if (name == ChronoField.NANO_OF_DAY.name()) { return LocalTime.ofNanoOfDay(newValue) }
        if (name == ChronoField.MICRO_OF_DAY.name()) { return LocalTime.ofNanoOfDay(newValue * 1000) }
        if (name == ChronoField.MILLI_OF_DAY.name()) { return LocalTime.ofNanoOfDay(newValue * 1000000) }
        if (name == ChronoField.SECOND_OF_DAY.name()) { return LocalTime.ofSecondOfDay(newValue) }
        if (name == ChronoField.MINUTE_OF_DAY.name()) {
            return LocalTime.of(Int32(newValue / 60), Int32(newValue % 60), this.second, this.nano)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 从时间对象中提取时间（读取其 NANO_OF_DAY 字段）。
     * @param temporal 待转换的时间对象
     * @return 对应的时间
     * @throws DateTimeException 当无法提取 NANO_OF_DAY 时
     */
    public static func from(temporal: TemporalAccessor): LocalTime {
        let nanoOfDay = temporal.getLong(ChronoField.NANO_OF_DAY)
        return LocalTime.ofNanoOfDay(nanoOfDay)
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
        if (name == ChronoUnit.NANOS.name()) { return this.plusNanos(amountToAdd) }
        if (name == ChronoUnit.MICROS.name()) { return this.plusNanos(amountToAdd * 1000) }
        if (name == ChronoUnit.MILLIS.name()) { return this.plusNanos(amountToAdd * 1000000) }
        if (name == ChronoUnit.SECONDS.name()) { return this.plusSeconds(amountToAdd) }
        if (name == ChronoUnit.MINUTES.name()) { return this.plusMinutes(amountToAdd) }
        if (name == ChronoUnit.HOURS.name()) { return this.plusHours(amountToAdd) }
        if (name == ChronoUnit.HALF_DAYS.name()) { return this.plusHours(amountToAdd * 12) }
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
     * 计算本时间到结束时间之间按指定单位的数量。
     * @param endExclusive 结束时间（不含）
     * @param unit 单位
     * @return 单位数量
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = LocalTime.from(endExclusive)
        let name = unit.name()
        let nanoDiff = end.toNanoOfDay() - this.toNanoOfDay()
        if (name == ChronoUnit.NANOS.name()) { return nanoDiff }
        if (name == ChronoUnit.MICROS.name()) { return nanoDiff / 1000 }
        if (name == ChronoUnit.MILLIS.name()) { return nanoDiff / 1000000 }
        if (name == ChronoUnit.SECONDS.name()) { return nanoDiff / 1000000000 }
        if (name == ChronoUnit.MINUTES.name()) { return nanoDiff / 60000000000 }
        if (name == ChronoUnit.HOURS.name()) { return nanoDiff / 3600000000000 }
        if (name == ChronoUnit.HALF_DAYS.name()) { return nanoDiff / 43200000000000 }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }
}
