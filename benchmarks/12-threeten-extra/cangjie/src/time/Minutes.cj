package threeten4cj.time

import std.regex.Regex

/**
 * 以"分钟"为单一单位的时间量，例如 {@code PT10M}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Minutes}。本类为不可变值类型，
 * 仅保存分钟数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [TimeDuration] 转换等操作。
 */
public class Minutes <: ToString & TemporalAmount {

    /** 零分钟常量。 */
    public static let ZERO: Minutes = Minutes(0)
    /** 一分钟常量。 */
    public static let ONE: Minutes = Minutes(1)

    // 分钟数
    var minutes: Int32

    init(minutes: Int32) {
        this.minutes = minutes
    }

    /**
     * 按分钟数创建。
     * @param minutes 分钟数
     * @return 对应的时间量
     */
    public static func of(minutes: Int32): Minutes {
        return Minutes(minutes)
    }

    /**
     * 返回分钟数。
     * @return 分钟数
     */
    public func getMinutes(): Int32 {
        return this.minutes
    }

    /**
     * 返回本时间量的数值（即分钟数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.minutes
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.minutes == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.minutes < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Minutes): Minutes {
        return Minutes(this.minutes + other.minutes)
    }

    /**
     * 返回加上指定分钟数后的结果。
     * @param minutes 分钟数，可为负
     * @return 相加后的时间量
     */
    public func plus(minutes: Int32): Minutes {
        return Minutes(this.minutes + minutes)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Minutes): Minutes {
        return Minutes(this.minutes - other.minutes)
    }

    /**
     * 返回减去指定分钟数后的结果。
     * @param minutes 分钟数，可为负
     * @return 相减后的时间量
     */
    public func minus(minutes: Int32): Minutes {
        return Minutes(this.minutes - minutes)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Minutes {
        return Minutes(this.minutes * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Minutes {
        return Minutes(-this.minutes)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Minutes {
        return if (this.minutes < 0) { Minutes(-this.minutes) } else { this }
    }

    /**
     * 返回定义本时间量的单位（分钟）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.MINUTES]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是分钟时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.MINUTES.name()) {
            return Int64(this.minutes)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.minutes), ChronoUnit.MINUTES)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.minutes), ChronoUnit.MINUTES)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 分钟数差值
     */
    public func compareTo(other: Minutes): Int32 {
        if (this.minutes == other.minutes) { return 0 }
        return if (this.minutes < other.minutes) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Minutes): Bool {
        return this.minutes == other.minutes
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.minutes)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code PT10M}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "PT" + this.minutes.toString() + "M"
    }

    /**
     * 按小时数创建时间量（一小时按 60 分钟计）。
     * @param hours 小时数
     * @return 对应的时间量
     */
    public static func ofHours(hours: Int32): Minutes {
        return Minutes(hours * 60)
    }

    /**
     * 计算两个时间对象之间的分钟数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Minutes {
        return Minutes.of(Int32(startInclusive.until(endExclusive, ChronoUnit.MINUTES)))
    }

    /**
     * 从其他时间量转换为分钟数；非整分钟的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整分钟数时
     */
    public static func from(amount: TemporalAmount): Minutes {
        let same = amount as Minutes
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.MINUTES)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole minutes: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Minutes.of(total)
    }

    /**
     * 将 ISO-8601 文本（可含天 D、小时 H、分钟 M 部分）解析为分钟数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析或各部分均缺失时
     */
    public static func parse(text: String): Minutes {
        let re = Regex("(?i)^([-+]?)P(?:([-+]?[0-9]+)D)?(?:T(?:([-+]?[0-9]+)H)?(?:([-+]?[0-9]+)M)?)?$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                let ds = safeGroup({ => m.matchString(2) })
                let hs = safeGroup({ => m.matchString(3) })
                let ms = safeGroup({ => m.matchString(4) })
                if (ds.size == 0 && hs.size == 0 && ms.size == 0) {
                    throw DateTimeParseException("Text cannot be parsed to Minutes", text, 0)
                }
                var total: Int32 = 0
                if (ds.size > 0) {
                    total = total + parseAmtInt(ds) * 1440
                }
                if (hs.size > 0) {
                    total = total + parseAmtInt(hs) * 60
                }
                if (ms.size > 0) {
                    total = total + parseAmtInt(ms)
                }
                return Minutes.of(total * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Minutes", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Minutes {
        if (divisor == 1) {
            return this
        }
        return Minutes.of(this.minutes / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.minutes > 0
    }

    /**
     * 转换为相同时长的 [TimeDuration]。
     * @return 对应的时长
     */
    public func toDuration(): TimeDuration {
        return TimeDuration.ofMinutes(Int64(this.minutes))
    }
}
