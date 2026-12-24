package threeten4cj.time

import std.convert.*

/**
 * 协调世界时（UTC）时刻，以修正儒略日（Modified Julian Day）与日内纳秒表示。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.scale.UtcInstant}。
 * 该表示能够表达正闰秒：闰秒当天日内纳秒可达到或超过 86400 秒对应的纳秒数。
 * 不可变值类型。
 */
public class UtcInstant <: ToString {

    // 修正儒略日与日内纳秒
    var mjDay: Int64
    var nanoOfDay: Int64

    init(mjDay: Int64, nanoOfDay: Int64) {
        this.mjDay = mjDay
        this.nanoOfDay = nanoOfDay
    }

    /**
     * 将数值补零为两位字符串。
     * @param v 数值
     * @return 两位字符串
     */
    static func pad2(v: Int64): String {
        return if (v < 10) { "0" + v.toString() } else { v.toString() }
    }

    /**
     * 将数值补零为九位字符串。
     * @param v 数值
     * @return 九位字符串
     */
    static func pad9(v: Int64): String {
        var s = v.toString()
        if (v < 10) { s = "00000000" + s }
        else if (v < 100) { s = "0000000" + s }
        else if (v < 1000) { s = "000000" + s }
        else if (v < 10000) { s = "00000" + s }
        else if (v < 100000) { s = "0000" + s }
        else if (v < 1000000) { s = "000" + s }
        else if (v < 10000000) { s = "00" + s }
        else if (v < 100000000) { s = "0" + s }
        return s
    }

    /**
     * 按修正儒略日与日内纳秒创建，并校验有效性。
     * @param mjDay 修正儒略日
     * @param nanoOfDay 日内纳秒
     * @return 时刻
     */
    public static func ofModifiedJulianDay(mjDay: Int64, nanoOfDay: Int64): UtcInstant {
        UtcRules.system().validateModifiedJulianDay(mjDay, nanoOfDay)
        return UtcInstant(mjDay, nanoOfDay)
    }

    /**
     * 将 UTC 时间线上的 [Instant] 转换为 UTC 时刻。
     * @param instant UTC 时刻
     * @return UTC 时刻
     */
    public static func of(instant: Instant): UtcInstant {
        return UtcRules.system().convertToUtc(instant)
    }

    /**
     * 将 [TaiInstant] 转换为 UTC 时刻。
     * @param instant TAI 时刻
     * @return UTC 时刻
     */
    public static func of(instant: TaiInstant): UtcInstant {
        return UtcRules.system().convertToUtc(instant)
    }

    /**
     * 返回当前 UTC 时刻。
     * @return 时刻
     */
    public static func now(): UtcInstant {
        return UtcInstant.of(Instant.now())
    }

    /**
     * 解析形如 "2008-12-23T12:34:56.789Z" 的文本。
     * @param text 文本
     * @return 时刻
     * @throws DateTimeParseException 当格式不正确时
     */
    public static func parse(text: String): UtcInstant {
        // 仅接受以 Z 结尾的 UTC 文本，最短形如 "2000-01-01T00:00:00Z"（20 字符）
        if (text.size < 20 || !text.endsWith("Z")) {
            throw DateTimeParseException("Invalid UTC instant format", text, 0)
        }
        // 位置 10 必须为日期与时间的分隔符 'T'（ASCII 84）
        if (text[10] != 84) {
            throw DateTimeParseException("Invalid UTC instant format", text, 10)
        }
        let ld = LocalDate.parse(text[0..10])
        let timePart = text[11..text.size - 1]
        let comps = timePart.split(":")
        if (comps.size < 3) {
            throw DateTimeParseException("Invalid UTC instant time", text, 11)
        }
        let hh = Int64.parse(comps[0])
        let mm = Int64.parse(comps[1])
        let secParts = comps[2].split(".")
        let ss = Int64.parse(secParts[0])
        var nano: Int64 = 0
        if (secParts.size > 1) {
            let fs = secParts[1]
            // 秒小数最多 9 位，超出应拒绝而非截断
            if (fs.size > 9) {
                throw DateTimeParseException("Fraction too long", text, 0)
            }
            var padded = fs
            while (padded.size < 9) { padded = padded + "0" }
            nano = Int64.parse(padded)
        }
        // 24:00:00 表示次日 00:00:00，而非当日闰秒
        if (hh == 24) {
            if (mm != 0 || ss != 0 || nano != 0) {
                throw DateTimeParseException("Invalid time-of-day", text, 11)
            }
            let nextMjd = ld.plusDays(1).toEpochDay() + 40587
            return UtcInstant.ofModifiedJulianDay(nextMjd, 0)
        }
        if (hh < 0 || hh > 23 || mm < 0 || mm > 59 || ss < 0 || ss > 60) {
            throw DateTimeParseException("Invalid time-of-day", text, 11)
        }
        // 秒值 60 仅允许出现在 23:59，且当日必须确有闰秒（由 ofModifiedJulianDay 校验）
        if (ss == 60 && (hh != 23 || mm != 59)) {
            throw DateTimeParseException("Invalid leap second", text, 11)
        }
        let nanoOfDay = (hh * 3600 + mm * 60 + ss) * 1000000000 + nano
        let mjd = ld.toEpochDay() + 40587
        return UtcInstant.ofModifiedJulianDay(mjd, nanoOfDay)
    }

    /**
     * 返回修正儒略日。
     * @return 修正儒略日
     */
    public func getModifiedJulianDay(): Int64 {
        return this.mjDay
    }

    /**
     * 返回替换修正儒略日后的副本。
     * @param mjDay 新修正儒略日
     * @return 时刻
     */
    public func withModifiedJulianDay(mjDay: Int64): UtcInstant {
        return UtcInstant.ofModifiedJulianDay(mjDay, this.nanoOfDay)
    }

    /**
     * 返回日内纳秒。
     * @return 纳秒
     */
    public func getNanoOfDay(): Int64 {
        return this.nanoOfDay
    }

    /**
     * 返回替换日内纳秒后的副本。
     * @param nanoOfDay 新日内纳秒
     * @return 时刻
     */
    public func withNanoOfDay(nanoOfDay: Int64): UtcInstant {
        return UtcInstant.ofModifiedJulianDay(this.mjDay, nanoOfDay)
    }

    /**
     * 判断当前时刻是否落在闰秒（日内纳秒达到或超过 86400 秒）。
     * @return 是闰秒返回 true
     */
    public func isLeapSecond(): Bool {
        return this.nanoOfDay >= 86400 * 1000000000
    }

    /**
     * 返回加上指定时长后的副本（经 TAI 时间线计算以正确处理闰秒）。
     * @param duration 时长
     * @return 时刻
     */
    public func plus(duration: TimeDuration): UtcInstant {
        return UtcInstant.of(this.toTaiInstant().plus(duration))
    }

    /**
     * 返回减去指定时长后的副本。
     * @param duration 时长
     * @return 时刻
     */
    public func minus(duration: TimeDuration): UtcInstant {
        return UtcInstant.of(this.toTaiInstant().minus(duration))
    }

    /**
     * 返回到另一 UTC 时刻之间的时长（经 TAI 时间线计算）。
     * @param utcInstant 另一时刻
     * @return 时长
     */
    public func durationUntil(utcInstant: UtcInstant): TimeDuration {
        return this.toTaiInstant().durationUntil(utcInstant.toTaiInstant())
    }

    /**
     * 转换为 UTC 时间线上的 [Instant]。
     * @return UTC 时刻
     */
    public func toInstant(): Instant {
        return UtcRules.system().convertToInstant(this)
    }

    /**
     * 转换为 [TaiInstant]。
     * @return TAI 时刻
     */
    public func toTaiInstant(): TaiInstant {
        return UtcRules.system().convertToTai(this)
    }

    /**
     * 与另一时刻比较先后。
     * @param other 另一时刻
     * @return 早于返回负值、相等返回 0、晚于返回正值
     */
    public func compareTo(other: UtcInstant): Int64 {
        if (this.mjDay != other.mjDay) {
            return this.mjDay - other.mjDay
        }
        return this.nanoOfDay - other.nanoOfDay
    }

    /**
     * 判断是否晚于另一时刻。
     * @param other 另一时刻
     * @return 晚于返回 true
     */
    public func isAfter(other: UtcInstant): Bool {
        return this.compareTo(other) > 0
    }

    /**
     * 判断是否早于另一时刻。
     * @param other 另一时刻
     * @return 早于返回 true
     */
    public func isBefore(other: UtcInstant): Bool {
        return this.compareTo(other) < 0
    }

    /**
     * 判断是否与另一时刻相等。
     * @param other 另一时刻
     * @return 相等返回 true
     */
    public func equals(other: UtcInstant): Bool {
        return this.mjDay == other.mjDay && this.nanoOfDay == other.nanoOfDay
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        // 先折叠高低 32 位再取模，避免乘法在溢出检查下抛异常
        let a = ((this.mjDay >> 32) ^ this.mjDay) % 2147483647
        let b = ((this.nanoOfDay >> 32) ^ this.nanoOfDay) % 2147483647
        return a + 51 * b
    }

    /**
     * 返回 ISO-8601 形式的 UTC 文本，闰秒渲染为秒值 60。
     * @return 文本
     */
    public func toString(): String {
        let date = LocalDate.ofEpochDay(this.mjDay - 40587)
        var sod = this.nanoOfDay / 1000000000
        var hour = sod / 3600
        var minute = (sod / 60) % 60
        var second = sod % 60
        let nanoVal = this.nanoOfDay % 1000000000
        // 闰秒：将 24:00:00 改写为 23:59:60
        if (hour == 24) {
            hour = 23
            minute = 59
            second = 60
        }
        var result = date.toString() + "T" + pad2(hour) + ":" + pad2(minute) + ":" + pad2(second)
        result = result + fracDot(Int32(nanoVal))
        return result + "Z"
    }
}
