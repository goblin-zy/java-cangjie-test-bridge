package threeten4cj.time

import std.time.DateTime

/**
 * UTC 时间轴上的瞬时时刻，精度到纳秒，例如 {@code 2026-09-27T02:15:30.123Z}。
 *
 * 对应 Java 的 {@code java.time.Instant}，以自 Unix 纪元（1970-01-01T00:00:00Z）起的秒数
 * 与秒内纳秒表示，不含时区。本类为不可变值类型，所有调整、加减操作均返回新实例；
 * 同时实现 [Temporal] 接口。
 *
 * 取值范围为 [MIN] 到 [MAX]。
 */
public class Instant <: ToString & Temporal {

    /** Unix 纪元时刻（1970-01-01T00:00:00Z）。 */
    public static let EPOCH: Instant = Instant(0, 0)
    /** 支持的最小时刻。 */
    public static let MIN: Instant = Instant(-31557014167219200, 0)
    /** 支持的最大时刻。 */
    public static let MAX: Instant = Instant(31556889864403199, 999999999)

    // 自纪元起的秒数、秒内纳秒（0-999999999）
    var seconds: Int64
    var nanos: Int32

    init(seconds: Int64, nanos: Int32) {
        this.seconds = seconds
        this.nanos = nanos
    }

    /**
     * 按自纪元起的秒数创建时刻（纳秒为 0）。
     * @param epochSecond 纪元秒
     * @return 对应的时刻
     */
    public static func ofEpochSecond(epochSecond: Int64): Instant {
        return create(epochSecond, 0)
    }

    /**
     * 按纪元秒与纳秒调整量创建时刻，纳秒调整量的整秒部分进位到秒。
     * @param epochSecond 纪元秒
     * @param nanoAdjustment 纳秒调整量，可为负
     * @return 对应的时刻
     * @throws DateTimeException 当结果超出 [MIN]、[MAX] 范围时
     */
    public static func ofEpochSecond(epochSecond: Int64, nanoAdjustment: Int64): Instant {
        let secs = epochSecond + floorDiv(nanoAdjustment, 1000000000)
        let nos = Int32(floorMod(nanoAdjustment, 1000000000))
        return create(secs, nos)
    }

    // 统一构造入口，校验秒数落在 MIN/MAX 范围内（与上游 create 一致）。
    static func create(secs: Int64, nos: Int32): Instant {
        if (secs < MIN.seconds || secs > MAX.seconds) {
            throw DateTimeException("Instant exceeds minimum or maximum instant")
        }
        return Instant(secs, nos)
    }

    /**
     * 按自纪元起的毫秒数创建时刻。
     * @param epochMilli 纪元毫秒
     * @return 对应的时刻
     */
    public static func ofEpochMilli(epochMilli: Int64): Instant {
        let secs = epochMilli / 1000
        let millis = epochMilli % 1000
        var nanos = Int32(millis * 1000000)
        var adjustedSecs = secs
        if (nanos < 0) {
            nanos = nanos + 1000000000
            adjustedSecs = adjustedSecs - 1
        }
        return Instant(adjustedSecs, nanos)
    }

    /**
     * 返回系统时钟的当前时刻。
     * @return 当前时刻
     */
    public static func now(): Instant {
        let nowUtc = DateTime.nowUTC()
        let d = nowUtc.toUnixTimeStamp()
        let secs = d.toSeconds()
        let totalNanos = d.toNanoseconds()
        let nanos = totalNanos - secs * 1000000000
        return Instant(secs, Int32(nanos))
    }

    /**
     * 将 ISO-8601 时刻字符串（如 {@code 2026-09-27T02:15:30Z}）解析为时刻。
     * @param text 时刻文本
     * @return 解析得到的时刻
     * @throws DateTimeParseException 当文本格式不合法时
     */
    public static func parse(text: String): Instant {
        let dt = DateTime.parse(text)
        let d = dt.toUnixTimeStamp()
        let secs = d.toSeconds()
        let totalNanos = d.toNanoseconds()
        let nanos = totalNanos - secs * 1000000000
        return Instant(secs, Int32(nanos))
    }

    /**
     * 从时间对象中提取时刻（读取 INSTANT_SECONDS 与 NANO_OF_SECOND 字段）。
     * @param temporal 待转换的时间对象
     * @return 对应的时刻
     * @throws DateTimeException 当无法提取所需字段时
     */
    public static func from(temporal: TemporalAccessor): Instant {
        let secs = temporal.getLong(ChronoField.INSTANT_SECONDS)
        let nanos = temporal.getLong(ChronoField.NANO_OF_SECOND)
        return Instant.ofEpochSecond(secs, nanos)
    }

    /**
     * 返回自纪元起的秒数。
     * @return 纪元秒
     */
    public func getEpochSecond(): Int64 {
        return this.seconds
    }

    /**
     * 返回秒内纳秒（0-999999999）。
     * @return 纳秒
     */
    public func getNano(): Int32 {
        return this.nanos
    }

    /**
     * 转换为自纪元起的毫秒数，纳秒部分直接截断（不四舍五入）。
     * @return 纪元毫秒
     */
    public func toEpochMilli(): Int64 {
        return this.seconds * 1000 + Int64(this.nanos) / 1000000
    }

    /**
     * 设置纪元秒，返回新时刻。
     * @param epochSecond 新纪元秒
     * @return 调整后的时刻
     */
    public func withEpochSecond(epochSecond: Int64): Instant {
        return Instant(epochSecond, this.nanos)
    }

    /**
     * 设置秒内纳秒，返回新时刻。
     * @param nanoOfSecond 新纳秒（0-999999999）
     * @return 调整后的时刻
     * @throws DateTimeException 当纳秒超出范围时
     */
    public func withNano(nanoOfSecond: Int32): Instant {
        if (nanoOfSecond < 0 || nanoOfSecond > 999999999) {
            throw DateTimeException("Invalid value for NanoOfSecond: " + nanoOfSecond.toString())
        }
        return Instant(this.seconds, nanoOfSecond)
    }

    /**
     * 返回加上指定秒数后的时刻。
     * @param secondsToAdd 秒数，可为负
     * @return 调整后的时刻
     */
    public func plusSeconds(secondsToAdd: Int64): Instant {
        if (secondsToAdd == 0) {
            return this
        }
        return create(this.seconds + secondsToAdd, this.nanos)
    }

    /**
     * 返回加上指定毫秒数后的时刻。
     * @param millisToAdd 毫秒数，可为负
     * @return 调整后的时刻
     */
    public func plusMillis(millisToAdd: Int64): Instant {
        return this.plusNanos(millisToAdd * 1000000)
    }

    /**
     * 返回加上指定纳秒数后的时刻。
     * @param nanosToAdd 纳秒数，可为负
     * @return 调整后的时刻
     */
    public func plusNanos(nanosToAdd: Int64): Instant {
        if (nanosToAdd == 0) {
            return this
        }
        // 先分离入参的整秒与秒内纳秒，避免与当前纳秒直接相加导致溢出。
        let otherSecs = floorDiv(nanosToAdd, 1000000000)
        let otherNanos = floorMod(nanosToAdd, 1000000000)
        var totalSecs = this.seconds + otherSecs
        var totalNanos = Int64(this.nanos) + otherNanos
        totalSecs = totalSecs + floorDiv(totalNanos, 1000000000)
        totalNanos = floorMod(totalNanos, 1000000000)
        return create(totalSecs, Int32(totalNanos))
    }

    /**
     * 返回减去指定秒数后的时刻。
     * @param secondsToSubtract 秒数，可为负
     * @return 调整后的时刻
     */
    public func minusSeconds(secondsToSubtract: Int64): Instant {
        return this.plusSeconds(-secondsToSubtract)
    }

    /**
     * 返回减去指定毫秒数后的时刻。
     * @param millisToSubtract 毫秒数，可为负
     * @return 调整后的时刻
     */
    public func minusMillis(millisToSubtract: Int64): Instant {
        return this.plusMillis(-millisToSubtract)
    }

    /**
     * 返回减去指定纳秒数后的时刻。
     * @param nanosToSubtract 纳秒数，可为负
     * @return 调整后的时刻
     */
    public func minusNanos(nanosToSubtract: Int64): Instant {
        return this.plusNanos(-nanosToSubtract)
    }

    /**
     * 判断本时刻是否严格晚于另一时刻（先比秒，再比纳秒）。
     * @param otherInstant 比较对象
     * @return 晚于返回 true
     */
    public func isAfter(otherInstant: Instant): Bool {
        let thisCompare = this.seconds - otherInstant.seconds
        if (thisCompare > 0) { return true }
        if (thisCompare < 0) { return false }
        return this.nanos > otherInstant.nanos
    }

    /**
     * 判断本时刻是否严格早于另一时刻。
     * @param otherInstant 比较对象
     * @return 早于返回 true
     */
    public func isBefore(otherInstant: Instant): Bool {
        let thisCompare = this.seconds - otherInstant.seconds
        if (thisCompare < 0) { return true }
        if (thisCompare > 0) { return false }
        return this.nanos < otherInstant.nanos
    }

    /**
     * 比较两个时刻的先后。
     * @param other 比较对象
     * @return 早于返回 -1，相同返回 0，晚于返回 1
     */
    public func compareTo(other: Instant): Int64 {
        if (this.seconds > other.seconds) { return 1 }
        if (this.seconds < other.seconds) { return -1 }
        if (this.nanos > other.nanos) { return 1 }
        if (this.nanos < other.nanos) { return -1 }
        return 0
    }

    /**
     * 返回 ISO-8601 时刻字符串，以 {@code Z} 结尾表示 UTC。
     * @return 时刻文本
     */
    public func toString(): String {
        // 用 floor 拆分，保证负秒也能落到正确的 UTC 日期与日内秒。
        let epochDay = floorDiv(this.seconds, 86400)
        let secsOfDay = floorMod(this.seconds, 86400)
        let date = LocalDate.ofEpochDay(epochDay)
        let hour = secsOfDay / 3600
        let minute = (secsOfDay % 3600) / 60
        let second = secsOfDay % 60
        var result = date.toString() + "T" + pad0(hour, 2) + ":" + pad0(minute, 2) + ":" + pad0(second, 2)
        result = result + fracDot(this.nanos)
        return result + "Z"
    }

    /**
     * 判断是否支持指定字段。
     * @param field 要检查的字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let name = field.name()
        return name == ChronoField.NANO_OF_SECOND.name() ||
               name == ChronoField.MICRO_OF_SECOND.name() ||
               name == ChronoField.MILLI_OF_SECOND.name() ||
               name == ChronoField.INSTANT_SECONDS.name()
    }

    /**
     * 返回指定字段的合法取值范围。
     * @param field 要查询的字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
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
        if (name == ChronoField.NANO_OF_SECOND.name()) { return Int64(this.nanos) }
        if (name == ChronoField.INSTANT_SECONDS.name()) { return this.seconds }
        if (name == ChronoField.MICRO_OF_SECOND.name()) { return Int64(this.nanos) / 1000 }
        if (name == ChronoField.MILLI_OF_SECOND.name()) { return Int64(this.nanos) / 1000000 }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 使用指定查询从本时刻提取结果。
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
               name == ChronoUnit.HALF_DAYS.name() ||
               name == ChronoUnit.DAYS.name()
    }

    /**
     * 使用调整器调整本时刻。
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
        if (name == ChronoField.NANO_OF_SECOND.name()) { return this.withNano(Int32(newValue)) }
        if (name == ChronoField.MICRO_OF_SECOND.name()) { return this.withNano(Int32(newValue * 1000)) }
        if (name == ChronoField.MILLI_OF_SECOND.name()) { return this.withNano(Int32(newValue * 1000000)) }
        if (name == ChronoField.INSTANT_SECONDS.name()) { return Instant(newValue, this.nanos) }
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
        if (name == ChronoUnit.NANOS.name()) { return this.plusNanos(amountToAdd) }
        if (name == ChronoUnit.MICROS.name()) { return this.plusNanos(amountToAdd * 1000) }
        if (name == ChronoUnit.MILLIS.name()) { return this.plusMillis(amountToAdd) }
        if (name == ChronoUnit.SECONDS.name()) { return this.plusSeconds(amountToAdd) }
        if (name == ChronoUnit.MINUTES.name()) { return this.plusSeconds(amountToAdd * 60) }
        if (name == ChronoUnit.HOURS.name()) { return this.plusSeconds(amountToAdd * 3600) }
        if (name == ChronoUnit.HALF_DAYS.name()) { return this.plusSeconds(amountToAdd * 43200) }
        if (name == ChronoUnit.DAYS.name()) { return this.plusSeconds(amountToAdd * 86400) }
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
     * 计算本时刻到结束时刻之间按指定单位的数量。
     * @param endExclusive 结束时刻（不含）
     * @param unit 单位
     * @return 单位数量
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    // 计算到另一时刻的完整整秒差，结合纳秒差对边界做修正（与上游 secondsUntil 一致）。
    func secondsUntil(end: Instant): Int64 {
        var secsDiff = end.seconds - this.seconds
        let nanosDiff = end.nanos - this.nanos
        if (secsDiff > 0 && nanosDiff < 0) {
            secsDiff = secsDiff - 1
        }
        if (secsDiff < 0 && nanosDiff > 0) {
            secsDiff = secsDiff + 1
        }
        return secsDiff
    }

    /**
     * 计算本时刻到结束时刻之间按指定单位的数量。
     * @param endExclusive 结束时刻（不含）
     * @param unit 单位
     * @return 单位数量
     * @throws UnsupportedTemporalTypeException 当单位不支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let end = Instant.from(endExclusive)
        let name = unit.name()
        let secs = this.secondsUntil(end)
        let nd = Int64(end.nanos - this.nanos)
        if (name == ChronoUnit.NANOS.name()) {
            return secs * 1000000000 + nd
        }
        if (name == ChronoUnit.MICROS.name()) {
            return (secs * 1000000000 + nd) / 1000
        }
        if (name == ChronoUnit.MILLIS.name()) {
            return secs * 1000 + nd / 1000000
        }
        if (name == ChronoUnit.SECONDS.name()) { return secs }
        if (name == ChronoUnit.MINUTES.name()) { return secs / 60 }
        if (name == ChronoUnit.HOURS.name()) { return secs / 3600 }
        if (name == ChronoUnit.HALF_DAYS.name()) { return secs / 43200 }
        if (name == ChronoUnit.DAYS.name()) { return secs / 86400 }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }
}
