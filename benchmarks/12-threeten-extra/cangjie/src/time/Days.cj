package threeten4cj.time

import std.regex.Regex

/**
 * 以"天"为单一单位的时间量，例如 {@code P5D}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Days}。本类为不可变值类型，
 * 仅保存天数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [Period] 转换等操作。
 */
public class Days <: ToString & TemporalAmount {

    /** 零天常量。 */
    public static let ZERO: Days = Days(0)
    /** 一天常量。 */
    public static let ONE: Days = Days(1)

    // 天数
    var days: Int32

    init(days: Int32) {
        this.days = days
    }

    /**
     * 按天数创建。
     * @param days 天数
     * @return 对应的时间量
     */
    public static func of(days: Int32): Days {
        return Days(days)
    }

    /**
     * 返回天数。
     * @return 天数
     */
    public func getDays(): Int32 {
        return this.days
    }

    /**
     * 返回本时间量的数值（即天数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.days
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.days == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.days < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Days): Days {
        return Days(this.days + other.days)
    }

    /**
     * 返回加上指定天数后的结果。
     * @param days 天数，可为负
     * @return 相加后的时间量
     */
    public func plus(days: Int32): Days {
        return Days(this.days + days)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Days): Days {
        return Days(this.days - other.days)
    }

    /**
     * 返回减去指定天数后的结果。
     * @param days 天数，可为负
     * @return 相减后的时间量
     */
    public func minus(days: Int32): Days {
        return Days(this.days - days)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Days {
        return Days(this.days * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Days {
        return Days(-this.days)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Days {
        return if (this.days < 0) { Days(-this.days) } else { this }
    }

    /**
     * 返回定义本时间量的单位（天）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.DAYS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是天时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.DAYS.name()) {
            return Int64(this.days)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.days), ChronoUnit.DAYS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.days), ChronoUnit.DAYS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 天数差值
     */
    public func compareTo(other: Days): Int32 {
        if (this.days == other.days) { return 0 }
        return if (this.days < other.days) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Days): Bool {
        return this.days == other.days
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.days)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code P5D}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "P" + this.days.toString() + "D"
    }

    /**
     * 按周数创建时间量（一周按 7 天计）。
     * @param weeks 周数
     * @return 对应的时间量
     */
    public static func ofWeeks(weeks: Int32): Days {
        return Days(weeks * 7)
    }

    /**
     * 计算两个时间对象之间的天数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Days {
        return Days.of(Int32(startInclusive.until(endExclusive, ChronoUnit.DAYS)))
    }

    /**
     * 从其他时间量转换为天数；非整天的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整天数时
     */
    public static func from(amount: TemporalAmount): Days {
        let same = amount as Days
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.DAYS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole days: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Days.of(total)
    }

    /**
     * 将 ISO-8601 文本（可含周 W 与天 D 部分）解析为天数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析或周、天均缺失时
     */
    public static func parse(text: String): Days {
        let re = Regex("(?i)^([-+]?)P(?:([-+]?[0-9]+)W)?(?:([-+]?[0-9]+)D)?$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                let w = safeGroup({ => m.matchString(2) })
                let d = safeGroup({ => m.matchString(3) })
                if (w.size == 0 && d.size == 0) {
                    throw DateTimeParseException("Text cannot be parsed to Days", text, 0)
                }
                var total: Int32 = 0
                if (d.size > 0) {
                    total = total + parseAmtInt(d)
                }
                if (w.size > 0) {
                    total = total + parseAmtInt(w) * 7
                }
                return Days.of(total * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Days", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Days {
        if (divisor == 1) {
            return this
        }
        return Days.of(this.days / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.days > 0
    }

    /**
     * 转换为以天为单位的 [Period]。
     * @return 对应的时间量
     */
    public func toPeriod(): Period {
        return Period.ofDays(this.days)
    }
}
