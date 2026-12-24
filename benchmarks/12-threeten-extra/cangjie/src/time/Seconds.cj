package threeten4cj.time

import std.regex.Regex

/**
 * 以"秒"为单一单位的时间量，例如 {@code PT30S}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Seconds}。本类为不可变值类型，
 * 仅保存秒数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [TimeDuration] 转换等操作。
 */
public class Seconds <: ToString & TemporalAmount {

    /** 零秒常量。 */
    public static let ZERO: Seconds = Seconds(0)
    /** 一秒常量。 */
    public static let ONE: Seconds = Seconds(1)

    // 秒数
    var seconds: Int32

    init(seconds: Int32) {
        this.seconds = seconds
    }

    /**
     * 按秒数创建。
     * @param seconds 秒数
     * @return 对应的时间量
     */
    public static func of(seconds: Int32): Seconds {
        return Seconds(seconds)
    }

    /**
     * 返回秒数。
     * @return 秒数
     */
    public func getSeconds(): Int32 {
        return this.seconds
    }

    /**
     * 返回本时间量的数值（即秒数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.seconds
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.seconds == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.seconds < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Seconds): Seconds {
        return Seconds(this.seconds + other.seconds)
    }

    /**
     * 返回加上指定秒数后的结果。
     * @param seconds 秒数，可为负
     * @return 相加后的时间量
     */
    public func plus(seconds: Int32): Seconds {
        return Seconds(this.seconds + seconds)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Seconds): Seconds {
        return Seconds(this.seconds - other.seconds)
    }

    /**
     * 返回减去指定秒数后的结果。
     * @param seconds 秒数，可为负
     * @return 相减后的时间量
     */
    public func minus(seconds: Int32): Seconds {
        return Seconds(this.seconds - seconds)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Seconds {
        return Seconds(this.seconds * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Seconds {
        return Seconds(-this.seconds)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Seconds {
        return if (this.seconds < 0) { Seconds(-this.seconds) } else { this }
    }

    /**
     * 返回定义本时间量的单位（秒）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.SECONDS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是秒时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.SECONDS.name()) {
            return Int64(this.seconds)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.seconds), ChronoUnit.SECONDS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.seconds), ChronoUnit.SECONDS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 秒数差值
     */
    public func compareTo(other: Seconds): Int32 {
        if (this.seconds == other.seconds) { return 0 }
        return if (this.seconds < other.seconds) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Seconds): Bool {
        return this.seconds == other.seconds
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.seconds)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code PT30S}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "PT" + this.seconds.toString() + "S"
    }

    /**
     * 按分钟数创建时间量（一分钟按 60 秒计）。
     * @param minutes 分钟数
     * @return 对应的时间量
     */
    public static func ofMinutes(minutes: Int32): Seconds {
        return Seconds(minutes * 60)
    }

    /**
     * 按小时数创建时间量（一小时按 3600 秒计）。
     * @param hours 小时数
     * @return 对应的时间量
     */
    public static func ofHours(hours: Int32): Seconds {
        return Seconds(hours * 3600)
    }

    /**
     * 计算两个时间对象之间的秒数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Seconds {
        return Seconds.of(Int32(startInclusive.until(endExclusive, ChronoUnit.SECONDS)))
    }

    /**
     * 从其他时间量转换为秒数；非整秒的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整秒数时
     */
    public static func from(amount: TemporalAmount): Seconds {
        let same = amount as Seconds
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.SECONDS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole seconds: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Seconds.of(total)
    }

    /**
     * 将 ISO-8601 文本（可含天 D、小时 H、分钟 M、秒 S 部分）解析为秒数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析或各部分均缺失时
     */
    public static func parse(text: String): Seconds {
        let re = Regex("(?i)^([-+]?)P(?:([-+]?[0-9]+)D)?(?:T(?:([-+]?[0-9]+)H)?(?:([-+]?[0-9]+)M)?(?:([-+]?[0-9]+)S)?)?$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                let ds = safeGroup({ => m.matchString(2) })
                let hs = safeGroup({ => m.matchString(3) })
                let ms = safeGroup({ => m.matchString(4) })
                let ss = safeGroup({ => m.matchString(5) })
                if (ds.size == 0 && hs.size == 0 && ms.size == 0 && ss.size == 0) {
                    throw DateTimeParseException("Text cannot be parsed to Seconds", text, 0)
                }
                var total: Int32 = 0
                if (ds.size > 0) {
                    total = total + parseAmtInt(ds) * 86400
                }
                if (hs.size > 0) {
                    total = total + parseAmtInt(hs) * 3600
                }
                if (ms.size > 0) {
                    total = total + parseAmtInt(ms) * 60
                }
                if (ss.size > 0) {
                    total = total + parseAmtInt(ss)
                }
                return Seconds.of(total * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Seconds", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Seconds {
        if (divisor == 1) {
            return this
        }
        return Seconds.of(this.seconds / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.seconds > 0
    }

    /**
     * 转换为相同时长的 [TimeDuration]。
     * @return 对应的时长
     */
    public func toDuration(): TimeDuration {
        return TimeDuration.ofSeconds(Int64(this.seconds))
    }
}
