package threeten4cj.time

/**
 * 基于时间的时间量，以秒与纳秒表示，例如 {@code PT10.5S}。
 *
 * 对应 Java 的 {@code java.time.Duration}，表示两个时间点之间的时长，精度到纳秒。
 * 本类为不可变值类型，所有运算均返回新实例；实现 [TemporalAmount]，可整体加到时间对象上。
 * 内部归一化后秒内纳秒始终为 0-999999999 的非负值，符号由秒数承担。
 */
public class TimeDuration <: ToString & TemporalAmount {

    /** 时长为零的常量。 */
    public static let ZERO: TimeDuration = TimeDuration(0, 0)

    // 秒数、秒内纳秒（0-999999999）
    var seconds: Int64
    var nanos: Int32

    init(seconds: Int64, nanos: Int32) {
        this.seconds = seconds
        this.nanos = nanos
    }

    // 统一构造入口：纳秒调整量的整秒部分向下取整进位，秒内纳秒归一为非负（与上游 create 一致）。
    static func create(seconds: Int64, nanoAdjustment: Int64): TimeDuration {
        let secs = seconds + floorDiv(nanoAdjustment, 1000000000)
        let nos = Int32(floorMod(nanoAdjustment, 1000000000))
        return TimeDuration(secs, nos)
    }

    /**
     * 按天数创建时长。
     * @param days 天数
     * @return 对应的时长
     */
    public static func ofDays(days: Int64): TimeDuration {
        return create(days * 86400, 0)
    }

    /**
     * 按小时数创建时长。
     * @param hours 小时数
     * @return 对应的时长
     */
    public static func ofHours(hours: Int64): TimeDuration {
        return create(hours * 3600, 0)
    }

    /**
     * 按分钟数创建时长。
     * @param minutes 分钟数
     * @return 对应的时长
     */
    public static func ofMinutes(minutes: Int64): TimeDuration {
        return create(minutes * 60, 0)
    }

    /**
     * 按秒数创建时长（纳秒为 0）。
     * @param seconds 秒数
     * @return 对应的时长
     */
    public static func ofSeconds(seconds: Int64): TimeDuration {
        return TimeDuration(seconds, 0)
    }

    /**
     * 按秒数与纳秒调整量创建时长，纳秒整秒部分进位。
     * @param seconds 秒数
     * @param nanoAdjustment 纳秒调整量，可为负
     * @return 对应的时长
     */
    public static func ofSeconds(seconds: Int64, nanoAdjustment: Int64): TimeDuration {
        return create(seconds, nanoAdjustment)
    }

    /**
     * 按毫秒数创建时长。
     * @param millis 毫秒数
     * @return 对应的时长
     */
    public static func ofMillis(millis: Int64): TimeDuration {
        return create(floorDiv(millis, 1000), floorMod(millis, 1000) * 1000000)
    }

    /**
     * 按纳秒数创建时长。
     * @param nanos 纳秒数
     * @return 对应的时长
     */
    public static func ofNanos(nanos: Int64): TimeDuration {
        return create(floorDiv(nanos, 1000000000), floorMod(nanos, 1000000000))
    }

    /**
     * 返回秒数部分。
     * @return 秒
     */
    public func getSeconds(): Int64 {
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
     * 将时长换算为整天数（向零取整）。
     * @return 天数
     */
    public func toDays(): Int64 {
        return this.seconds / 86400
    }

    /**
     * 将时长换算为整小时数（向零取整）。
     * @return 小时数
     */
    public func toHours(): Int64 {
        return this.seconds / 3600
    }

    /**
     * 将时长换算为整分钟数（向零取整）。
     * @return 分钟数
     */
    public func toMinutes(): Int64 {
        return this.seconds / 60
    }

    /**
     * 将时长换算为毫秒数，纳秒部分直接截断。
     * @return 毫秒数
     */
    public func toMillis(): Int64 {
        return this.seconds * 1000 + Int64(this.nanos) / 1000000
    }

    /**
     * 将时长换算为纳秒数。
     * @return 纳秒数
     */
    public func toNanos(): Int64 {
        return this.seconds * 1000000000 + Int64(this.nanos)
    }

    /**
     * 判断时长是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.seconds == 0 && this.nanos == 0
    }

    /**
     * 判断时长是否为负（不含零）。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.seconds < 0
    }

    /**
     * 设置秒数部分，返回新时长。
     * @param seconds 新秒数
     * @return 调整后的时长
     */
    public func withSeconds(seconds: Int64): TimeDuration {
        return TimeDuration(seconds, this.nanos)
    }

    /**
     * 设置纳秒部分，返回新时长。
     * @param nanos 新纳秒（0-999999999）
     * @return 调整后的时长
     * @throws DateTimeException 当纳秒超出范围时
     */
    public func withNanos(nanos: Int32): TimeDuration {
        if (nanos < 0 || nanos > 999999999) {
            throw DateTimeException("Invalid value for NanoOfSecond: " + nanos.toString())
        }
        return create(this.seconds, Int64(nanos))
    }

    /**
     * 返回与另一时长相加后的结果。
     * @param duration 要加的时长
     * @return 相加后的时长
     */
    public func plus(duration: TimeDuration): TimeDuration {
        return create(this.seconds + duration.seconds, Int64(this.nanos) + Int64(duration.nanos))
    }

    /**
     * 返回加上指定天数后的时长。
     * @param daysToAdd 天数，可为负
     * @return 调整后的时长
     */
    public func plusDays(daysToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofDays(daysToAdd))
    }

    /**
     * 返回加上指定小时数后的时长。
     * @param hoursToAdd 小时数，可为负
     * @return 调整后的时长
     */
    public func plusHours(hoursToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofHours(hoursToAdd))
    }

    /**
     * 返回加上指定分钟数后的时长。
     * @param minutesToAdd 分钟数，可为负
     * @return 调整后的时长
     */
    public func plusMinutes(minutesToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofMinutes(minutesToAdd))
    }

    /**
     * 返回加上指定秒数后的时长。
     * @param secondsToAdd 秒数，可为负
     * @return 调整后的时长
     */
    public func plusSeconds(secondsToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofSeconds(secondsToAdd))
    }

    /**
     * 返回加上指定毫秒数后的时长。
     * @param millisToAdd 毫秒数，可为负
     * @return 调整后的时长
     */
    public func plusMillis(millisToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofMillis(millisToAdd))
    }

    /**
     * 返回加上指定纳秒数后的时长。
     * @param nanosToAdd 纳秒数，可为负
     * @return 调整后的时长
     */
    public func plusNanos(nanosToAdd: Int64): TimeDuration {
        return this.plus(TimeDuration.ofNanos(nanosToAdd))
    }

    /**
     * 返回减去另一时长后的结果。
     * @param duration 要减的时长
     * @return 相减后的时长
     */
    public func minus(duration: TimeDuration): TimeDuration {
        return this.plus(duration.negated())
    }

    /**
     * 返回减去指定天数后的时长。
     * @param daysToSubtract 天数，可为负
     * @return 调整后的时长
     */
    public func minusDays(daysToSubtract: Int64): TimeDuration {
        return this.plusDays(-daysToSubtract)
    }

    /**
     * 返回减去指定小时数后的时长。
     * @param hoursToSubtract 小时数，可为负
     * @return 调整后的时长
     */
    public func minusHours(hoursToSubtract: Int64): TimeDuration {
        return this.plusHours(-hoursToSubtract)
    }

    /**
     * 返回减去指定分钟数后的时长。
     * @param minutesToSubtract 分钟数，可为负
     * @return 调整后的时长
     */
    public func minusMinutes(minutesToSubtract: Int64): TimeDuration {
        return this.plusMinutes(-minutesToSubtract)
    }

    /**
     * 返回减去指定秒数后的时长。
     * @param secondsToSubtract 秒数，可为负
     * @return 调整后的时长
     */
    public func minusSeconds(secondsToSubtract: Int64): TimeDuration {
        return this.plusSeconds(-secondsToSubtract)
    }

    /**
     * 返回减去指定毫秒数后的时长。
     * @param millisToSubtract 毫秒数，可为负
     * @return 调整后的时长
     */
    public func minusMillis(millisToSubtract: Int64): TimeDuration {
        return this.plusMillis(-millisToSubtract)
    }

    /**
     * 返回减去指定纳秒数后的时长。
     * @param nanosToSubtract 纳秒数，可为负
     * @return 调整后的时长
     */
    public func minusNanos(nanosToSubtract: Int64): TimeDuration {
        return this.plusNanos(-nanosToSubtract)
    }

    /**
     * 返回时长乘以标量后的结果。
     * @param multiplicand 乘数，可为负
     * @return 缩放后的时长
     * @throws ArithmeticException 当结果溢出时（与上游一致）
     */
    public func multipliedBy(multiplicand: Int64): TimeDuration {
        if (multiplicand == 0) {
            return ZERO
        }
        if (multiplicand == 1) {
            return this
        }
        return create(this.seconds * multiplicand, Int64(this.nanos) * multiplicand)
    }

    /**
     * 返回时长除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时长
     * @throws ArithmeticException 当除数为零时
     */
    public func dividedBy(divisor: Int64): TimeDuration {
        if (divisor == 0) {
            throw ArithmeticException("Cannot divide by zero")
        }
        if (divisor == 1) {
            return this
        }
        // 分两段除以除数，避免先换算成总纳秒时溢出，结果与总纳秒直接除一致。
        let secsQuotient = this.seconds / divisor
        let secsRemainder = this.seconds % divisor
        let restNanos = secsRemainder * 1000000000 + Int64(this.nanos)
        let extraNanos = restNanos / divisor
        return create(secsQuotient, extraNanos)
    }

    /**
     * 返回取反后的时长。
     * @return 取反后的时长
     */
    public func negated(): TimeDuration {
        return create(-this.seconds, -Int64(this.nanos))
    }

    /**
     * 返回时长的绝对值。
     * @return 非负的时长
     */
    public func abs(): TimeDuration {
        if (this.isNegative()) {
            return this.negated()
        }
        return this
    }

    /**
     * 比较两个时长。
     * @param other 比较对象
     * @return 早于返回 -1，相同返回 0，晚于返回 1
     */
    public func compareTo(other: TimeDuration): Int64 {
        let secsDiff = this.seconds - other.seconds
        if (secsDiff != 0) {
            return secsDiff
        }
        let nd = Int64(this.nanos) - Int64(other.nanos)
        if (nd > 0) { return 1 }
        if (nd < 0) { return -1 }
        return 0
    }

    /**
     * 将 ISO-8601 时长字符串（如 {@code PT1H30M}、{@code PT0.5S}、{@code -PT0.5S}）解析为时长。
     * 时、分、秒各段均可带小数，秒的小数最多 9 位。
     * @param text 时长文本
     * @return 解析得到的时长
     * @throws DateTimeParseException 当文本格式不合法时
     */
    public static func parse(text: String): TimeDuration {
        var t = text
        var neg = false
        if (t.size > 0 && (t[0] == 45 || t[0] == 43)) {
            if (t[0] == 45) {
                neg = true
            }
            t = t[1..t.size]
        }
        if (t.size < 1 || !(t[0] == 80 || t[0] == 112)) {
            throw DateTimeParseException("TimeDuration must start with P", text, 0)
        }
        var i: Int64 = 1
        var inTime = false
        var seen = false
        // 是否出现过 'T' 以及 'T' 之后是否至少解析出一个时间单位。
        // JDK 要求出现 'T' 时必须跟随至少一个时/分/秒段，例如 "P1DT" 是非法的。
        var tSeen = false
        var timeUnitSeen = false
        var totalSecs: Int64 = 0
        var totalNanos: Int64 = 0
        while (i < t.size) {
            let lead = t[i]
            if (lead == 84 || lead == 116) {
                inTime = true
                tSeen = true
                i = i + 1
                continue
            }
            var segNeg = false
            if (t[i] == 45) {
                segNeg = true
                i = i + 1
            } else if (t[i] == 43) {
                i = i + 1
            }
            if (i >= t.size || !(t[i] >= 48 && t[i] <= 57)) {
                throw DateTimeParseException("Expected a number in duration", text, Int32(i))
            }
            var num: Int64 = 0
            while (i < t.size && t[i] >= 48 && t[i] <= 57) {
                num = num * 10 + Int64(Int32(t[i]) - 48)
                i = i + 1
            }
            var frac: Int64 = 0
            var fracDigits: Int64 = 0
            if (i < t.size && (t[i] == 46 || t[i] == 44)) {
                i = i + 1
                while (i < t.size && t[i] >= 48 && t[i] <= 57 && fracDigits < 9) {
                    frac = frac * 10 + Int64(Int32(t[i]) - 48)
                    fracDigits = fracDigits + 1
                    i = i + 1
                }
                if (i < t.size && t[i] >= 48 && t[i] <= 57) {
                    throw DateTimeParseException("Too many fraction digits", text, Int32(i))
                }
            }
            if (i >= t.size) {
                throw DateTimeParseException("Missing duration unit", text, Int32(i))
            }
            let unit = t[i]
            i = i + 1
            let segSign: Int64 = if (segNeg) { -1 } else { 1 }
            if (unit == 68 || unit == 100) {
                if (inTime || fracDigits > 0) {
                    throw DateTimeParseException("Invalid day section", text, Int32(i))
                }
                totalSecs = totalSecs + segSign * num * 86400
                seen = true
            } else if (unit == 72 || unit == 104) {
                if (!inTime || fracDigits > 0) {
                    throw DateTimeParseException("Invalid hour section", text, Int32(i))
                }
                totalSecs = totalSecs + segSign * num * 3600
                seen = true
                timeUnitSeen = true
            } else if (unit == 77 || unit == 109) {
                if (!inTime || fracDigits > 0) {
                    throw DateTimeParseException("Invalid minute section", text, Int32(i))
                }
                totalSecs = totalSecs + segSign * num * 60
                seen = true
                timeUnitSeen = true
            } else if (unit == 83 || unit == 115) {
                if (!inTime) {
                    throw DateTimeParseException("Invalid second section", text, Int32(i))
                }
                var nanoPart: Int64 = 0
                if (fracDigits > 0) {
                    var scale: Int64 = 1
                    var k: Int64 = 0
                    while (k < 9 - fracDigits) {
                        scale = scale * 10
                        k = k + 1
                    }
                    nanoPart = frac * scale
                }
                totalSecs = totalSecs + segSign * num
                totalNanos = totalNanos + segSign * nanoPart
                seen = true
                timeUnitSeen = true
            } else {
                throw DateTimeParseException("Invalid duration unit", text, Int32(i - 1))
            }
        }
        if (!seen) {
            throw DateTimeParseException("Duration must contain at least one section", text, 0)
        }
        if (tSeen && !timeUnitSeen) {
            throw DateTimeParseException("Duration must contain a time section after T", text, 0)
        }
        var d = create(totalSecs, totalNanos)
        if (neg) {
            d = d.negated()
        }
        return d
    }

    /**
     * 将时长截断到指定时间单位的整数倍（小于一个单位的部分向零舍弃）。
     * @param unit 截断单位，须为时间单位
     * @return 截断后的时长
     * @throws UnsupportedTemporalTypeException 当单位不是时间单位时
     */
    public func truncatedTo(unit: TemporalUnit): TimeDuration {
        if (unit.isDateBased()) {
            throw UnsupportedTemporalTypeException("Unit must be time-based")
        }
        let unitNanos = unit.getDuration().toNanos()
        let n = this.toNanos()
        let truncated = n / unitNanos * unitNanos
        return TimeDuration.ofNanos(truncated)
    }

    /**
     * 返回 ISO-8601 时长字符串，如 {@code PT1H30M10.5S}；零时长返回 {@code PT0S}。
     * 负时长的每个数值段前各自带负号，如 {@code PT-2H-30M}、{@code PT-0.5S}。
     * @return 时长文本
     */
    public func toString(): String {
        if (this.isZero()) {
            return "PT0S"
        }
        var absSec: Int64
        var absNano: Int32
        var neg = false
        if (this.seconds < 0) {
            neg = true
            // 绝对值 = (-seconds-1) 秒 + (1e9-nanos) 纳秒，再归一化，避免直接对秒乘 1e9。
            absSec = -this.seconds - 1
            absNano = Int32(1000000000 - Int64(this.nanos))
            absSec = absSec + floorDiv(Int64(absNano), 1000000000)
            absNano = Int32(floorMod(Int64(absNano), 1000000000))
        } else {
            absSec = this.seconds
            absNano = this.nanos
        }
        let hours = absSec / 3600
        let remSec = absSec % 3600
        let minutes = remSec / 60
        let secs = remSec % 60
        var buf = "PT"
        let sign = if (neg) { "-" } else { "" }
        if (hours != 0) {
            buf = buf + sign + hours.toString() + "H"
        }
        if (minutes != 0) {
            buf = buf + sign + minutes.toString() + "M"
        }
        if (secs != 0 || absNano != 0 || (hours == 0 && minutes == 0)) {
            buf = buf + sign + secs.toString() + fracDotTrim(absNano) + "S"
        }
        return buf
    }

    /**
     * 返回定义本时长的单位（秒、纳秒）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.SECONDS, ChronoUnit.NANOS]
    }

    /**
     * 返回本时长在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func get(unit: TemporalUnit): Int64 {
        let name = unit.name()
        if (name == ChronoUnit.SECONDS.name()) { return this.seconds }
        if (name == ChronoUnit.NANOS.name()) { return Int64(this.nanos) }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }

    /**
     * 将本时长加到指定时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(this.seconds, ChronoUnit.SECONDS).plusUnit(Int64(this.nanos), ChronoUnit.NANOS)
    }

    /**
     * 从指定时间对象中减去本时长。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(this.seconds, ChronoUnit.SECONDS).minusUnit(Int64(this.nanos), ChronoUnit.NANOS)
    }
}
