package threeten4cj.time

import std.convert.*

/**
 * 国际原子时（TAI，Temps Atomique International）时刻。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.scale.TaiInstant}。
 * 以 TAI 自 1958 年起的整秒数与秒内纳秒表示，不包含闰秒跳变，时间线连续均匀。
 * 不可变值类型。
 */
public class TaiInstant <: ToString {

    // 整秒与秒内纳秒
    var seconds: Int64
    var nano: Int32

    init(seconds: Int64, nano: Int32) {
        this.seconds = seconds
        this.nano = nano
    }

    /**
     * 按 TAI 整秒与纳秒调整量创建，纳秒超出整秒时进位。
     * @param taiSeconds TAI 整秒
     * @param nanoAdjustment 纳秒调整量（可为负）
     * @return 时刻
     */
    public static func ofTaiSeconds(taiSeconds: Int64, nanoAdjustment: Int64): TaiInstant {
        let secs = taiSeconds + floorDiv(nanoAdjustment, 1000000000)
        let nos = Int32(floorMod(nanoAdjustment, 1000000000))
        return TaiInstant(secs, nos)
    }

    /**
     * 将 UTC 时间线上的 [Instant] 转换为 TAI 时刻。
     * @param instant UTC 时刻
     * @return TAI 时刻
     */
    public static func of(instant: Instant): TaiInstant {
        return UtcRules.system().convertToTai(instant)
    }

    /**
     * 将 [UtcInstant] 转换为 TAI 时刻。
     * @param instant UTC 时刻
     * @return TAI 时刻
     */
    public static func of(instant: UtcInstant): TaiInstant {
        return UtcRules.system().convertToTai(instant)
    }

    /**
     * 按指定 UTC 规则返回当前 TAI 时刻。
     * @param rules UTC 规则
     * @return 时刻
     */
    public static func now(rules: UtcRules): TaiInstant {
        return rules.convertToTai(Instant.now())
    }

    /**
     * 解析形如 "12345.123456789s(TAI)" 的文本。
     * @param text 文本
     * @return 时刻
     * @throws DateTimeParseException 当格式不正确或纳秒不足 9 位时
     */
    public static func parse(text: String): TaiInstant {
        let suffix = "s(TAI)"
        if (!text.endsWith(suffix)) {
            throw DateTimeParseException("TAI instant must end with s(TAI)", text, 0)
        }
        let body = text[0..text.size - suffix.size]
        let dot = body.indexOf(".")
        match (dot) {
            case Some(di) =>
                let secs = Int64.parse(body[0..di])
                var ns = body[di + 1..body.size]
                if (ns.size != 9) {
                    throw DateTimeParseException("Nanoseconds must have exactly 9 digits", text, Int32(di))
                }
                let nanos = Int64.parse(ns)
                return TaiInstant.ofTaiSeconds(secs, nanos)
            case None =>
                throw DateTimeParseException("TAI instant must contain a dot", text, 0)
        }
    }

    /**
     * 返回 TAI 整秒数。
     * @return 秒
     */
    public func getTaiSeconds(): Int64 {
        return this.seconds
    }

    /**
     * 返回替换整秒后的副本。
     * @param taiSeconds 新整秒
     * @return 时刻
     */
    public func withTaiSeconds(taiSeconds: Int64): TaiInstant {
        return TaiInstant(taiSeconds, this.nano)
    }

    /**
     * 返回秒内纳秒。
     * @return 纳秒
     */
    public func getNano(): Int32 {
        return this.nano
    }

    /**
     * 返回替换秒内纳秒后的副本。
     * @param nanoOfSecond 新纳秒
     * @return 时刻
     */
    public func withNano(nanoOfSecond: Int32): TaiInstant {
        if (nanoOfSecond < 0 || nanoOfSecond > 999999999) {
            throw DateTimeException("Invalid nano-of-second")
        }
        return TaiInstant(this.seconds, nanoOfSecond)
    }

    /**
     * 返回加上指定时长后的副本。
     * @param duration 时长
     * @return 时刻
     */
    public func plus(duration: TimeDuration): TaiInstant {
        let secsToAdd = duration.getSeconds()
        let nanosToAdd = duration.getNano()
        if (secsToAdd == 0 && nanosToAdd == 0) {
            return this
        }
        let secs = this.seconds + secsToAdd
        let nanoAdjustment = Int64(this.nano) + Int64(nanosToAdd)
        return TaiInstant.ofTaiSeconds(secs, nanoAdjustment)
    }

    /**
     * 返回减去指定时长后的副本。
     * @param duration 时长
     * @return 时刻
     */
    public func minus(duration: TimeDuration): TaiInstant {
        let secsToSubtract = duration.getSeconds()
        let nanosToSubtract = duration.getNano()
        if (secsToSubtract == 0 && nanosToSubtract == 0) {
            return this
        }
        let secs = this.seconds - secsToSubtract
        let nanoAdjustment = Int64(this.nano) - Int64(nanosToSubtract)
        return TaiInstant.ofTaiSeconds(secs, nanoAdjustment)
    }

    /**
     * 返回到另一时刻之间的时长。
     * @param otherInstant 另一时刻
     * @return 时长
     */
    public func durationUntil(otherInstant: TaiInstant): TimeDuration {
        let durSecs = otherInstant.seconds - this.seconds
        let durNanos = Int64(otherInstant.nano) - Int64(this.nano)
        return TimeDuration.ofSeconds(durSecs, durNanos)
    }

    /**
     * 转换为 UTC 时间线上的 [Instant]。
     * @return UTC 时刻
     */
    public func toInstant(): Instant {
        return UtcRules.system().convertToInstant(this)
    }

    /**
     * 转换为 [UtcInstant]。
     * @return UTC 时刻
     */
    public func toUtcInstant(): UtcInstant {
        return UtcRules.system().convertToUtc(this)
    }

    /**
     * 与另一时刻比较先后。
     * @param other 另一时刻
     * @return 早于返回负值、相等返回 0、晚于返回正值
     */
    public func compareTo(other: TaiInstant): Int64 {
        if (this.seconds != other.seconds) {
            return this.seconds - other.seconds
        }
        return Int64(this.nano - other.nano)
    }

    /**
     * 判断是否晚于另一时刻。
     * @param other 另一时刻
     * @return 晚于返回 true
     */
    public func isAfter(other: TaiInstant): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一时刻。
     * @param other 另一时刻
     * @return 早于返回 true
     */
    public func isBefore(other: TaiInstant): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 判断是否与另一时刻相等。
     * @param other 另一时刻
     * @return 相等返回 true
     */
    public func equals(other: TaiInstant): Bool {
        return this.seconds == other.seconds && this.nano == other.nano
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        let a = ((this.seconds >> 32) ^ this.seconds) % 2147483647
        return a + 51 * Int64(this.nano)
    }

    /**
     * 返回形如 "12345.123456789s(TAI)" 的文本。
     * @return 文本
     */
    public func toString(): String {
        return this.seconds.toString() + "." + UtcInstant.pad9(Int64(this.nano)) + "s(TAI)"
    }
}
