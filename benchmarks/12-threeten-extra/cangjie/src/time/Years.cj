package threeten4cj.time

import std.regex.Regex

/**
 * 以"年"为单一单位的时间量，例如 {@code P2Y}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Years}。本类为不可变值类型，
 * 仅保存年数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [Period] 转换等操作。
 */
public class Years <: ToString & TemporalAmount {

    /** 零年常量。 */
    public static let ZERO: Years = Years(0)
    /** 一年常量。 */
    public static let ONE: Years = Years(1)

    // 年数
    var years: Int32

    init(years: Int32) {
        this.years = years
    }

    /**
     * 按年数创建。
     * @param years 年数
     * @return 对应的时间量
     */
    public static func of(years: Int32): Years {
        return Years(years)
    }

    /**
     * 返回年数。
     * @return 年数
     */
    public func getYears(): Int32 {
        return this.years
    }

    /**
     * 返回本时间量的数值（即年数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.years
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.years == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.years < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Years): Years {
        return Years(this.years + other.years)
    }

    /**
     * 返回加上指定年数后的结果。
     * @param years 年数，可为负
     * @return 相加后的时间量
     */
    public func plus(years: Int32): Years {
        return Years(this.years + years)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Years): Years {
        return Years(this.years - other.years)
    }

    /**
     * 返回减去指定年数后的结果。
     * @param years 年数，可为负
     * @return 相减后的时间量
     */
    public func minus(years: Int32): Years {
        return Years(this.years - years)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Years {
        return Years(this.years * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Years {
        return Years(-this.years)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Years {
        return if (this.years < 0) { Years(-this.years) } else { this }
    }

    /**
     * 返回定义本时间量的单位（年）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.YEARS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是年时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.YEARS.name()) {
            return Int64(this.years)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.years), ChronoUnit.YEARS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.years), ChronoUnit.YEARS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 年数差值
     */
    public func compareTo(other: Years): Int32 {
        if (this.years == other.years) { return 0 }
        return if (this.years < other.years) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Years): Bool {
        return this.years == other.years
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.years)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code P2Y}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "P" + this.years.toString() + "Y"
    }

    /**
     * 计算两个时间对象之间的年数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Years {
        return Years.of(Int32(startInclusive.until(endExclusive, ChronoUnit.YEARS)))
    }

    /**
     * 从其他时间量转换为年数；非整年的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整年数时
     */
    public static func from(amount: TemporalAmount): Years {
        let same = amount as Years
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.YEARS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole years: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Years.of(total)
    }

    /**
     * 将 ISO-8601 文本（仅年 Y 部分）解析为年数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析时
     */
    public static func parse(text: String): Years {
        let re = Regex("(?i)^([-+]?)P([-+]?[0-9]+)Y$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                return Years.of(parseAmtInt(safeGroup({ => m.matchString(2) })) * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Years", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Years {
        if (divisor == 1) {
            return this
        }
        return Years.of(this.years / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.years > 0
    }

    /**
     * 转换为以年为单位的 [Period]。
     * @return 对应的时间量
     */
    public func toPeriod(): Period {
        return Period.ofYears(this.years)
    }
}
