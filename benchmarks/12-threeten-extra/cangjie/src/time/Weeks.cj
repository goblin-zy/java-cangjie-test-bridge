package threeten4cj.time

import std.regex.Regex

/**
 * 以"周"为单一单位的时间量，例如 {@code P3W}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Weeks}。本类为不可变值类型，
 * 仅保存周数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [Period] 转换等操作。
 */
public class Weeks <: ToString & TemporalAmount {

    /** 零周常量。 */
    public static let ZERO: Weeks = Weeks(0)
    /** 一周常量。 */
    public static let ONE: Weeks = Weeks(1)

    // 周数
    var weeks: Int32

    init(weeks: Int32) {
        this.weeks = weeks
    }

    /**
     * 按周数创建。
     * @param weeks 周数
     * @return 对应的时间量
     */
    public static func of(weeks: Int32): Weeks {
        return Weeks(weeks)
    }

    /**
     * 返回周数。
     * @return 周数
     */
    public func getWeeks(): Int32 {
        return this.weeks
    }

    /**
     * 返回本时间量的数值（即周数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.weeks
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.weeks == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.weeks < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Weeks): Weeks {
        return Weeks(this.weeks + other.weeks)
    }

    /**
     * 返回加上指定周数后的结果。
     * @param weeks 周数，可为负
     * @return 相加后的时间量
     */
    public func plus(weeks: Int32): Weeks {
        return Weeks(this.weeks + weeks)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Weeks): Weeks {
        return Weeks(this.weeks - other.weeks)
    }

    /**
     * 返回减去指定周数后的结果。
     * @param weeks 周数，可为负
     * @return 相减后的时间量
     */
    public func minus(weeks: Int32): Weeks {
        return Weeks(this.weeks - weeks)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Weeks {
        return Weeks(this.weeks * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Weeks {
        return Weeks(-this.weeks)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Weeks {
        return if (this.weeks < 0) { Weeks(-this.weeks) } else { this }
    }

    /**
     * 返回定义本时间量的单位（周）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.WEEKS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是周时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.WEEKS.name()) {
            return Int64(this.weeks)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.weeks), ChronoUnit.WEEKS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.weeks), ChronoUnit.WEEKS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 周数差值
     */
    public func compareTo(other: Weeks): Int32 {
        if (this.weeks == other.weeks) { return 0 }
        return if (this.weeks < other.weeks) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Weeks): Bool {
        return this.weeks == other.weeks
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.weeks)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code P3W}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "P" + this.weeks.toString() + "W"
    }

    /**
     * 计算两个时间对象之间的周数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Weeks {
        return Weeks.of(Int32(startInclusive.until(endExclusive, ChronoUnit.WEEKS)))
    }

    /**
     * 从其他时间量转换为周数；非整周的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整周数时
     */
    public static func from(amount: TemporalAmount): Weeks {
        let same = amount as Weeks
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.WEEKS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole weeks: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Weeks.of(total)
    }

    /**
     * 将 ISO-8601 文本（仅周 W 部分）解析为周数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析时
     */
    public static func parse(text: String): Weeks {
        let re = Regex("(?i)^([-+]?)P([-+]?[0-9]+)W$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                return Weeks.of(parseAmtInt(safeGroup({ => m.matchString(2) })) * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Weeks", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Weeks {
        if (divisor == 1) {
            return this
        }
        return Weeks.of(this.weeks / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.weeks > 0
    }

    /**
     * 转换为以周为单位的 [Period]。
     * @return 对应的时间量
     */
    public func toPeriod(): Period {
        return Period.ofWeeks(this.weeks)
    }
}
