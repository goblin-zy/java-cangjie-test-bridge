package threeten4cj.time

import std.regex.Regex

/**
 * 以"月"为单一单位的时间量，例如 {@code P6M}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Months}。本类为不可变值类型，
 * 仅保存月数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [Period] 转换等操作。
 */
public class Months <: ToString & TemporalAmount {

    /** 零月常量。 */
    public static let ZERO: Months = Months(0)
    /** 一月常量。 */
    public static let ONE: Months = Months(1)

    // 月数
    var months: Int32

    init(months: Int32) {
        this.months = months
    }

    /**
     * 按月数创建。
     * @param months 月数
     * @return 对应的时间量
     */
    public static func of(months: Int32): Months {
        return Months(months)
    }

    /**
     * 返回月数。
     * @return 月数
     */
    public func getMonths(): Int32 {
        return this.months
    }

    /**
     * 返回本时间量的数值（即月数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.months
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.months == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.months < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Months): Months {
        return Months(this.months + other.months)
    }

    /**
     * 返回加上指定月数后的结果。
     * @param months 月数，可为负
     * @return 相加后的时间量
     */
    public func plus(months: Int32): Months {
        return Months(this.months + months)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Months): Months {
        return Months(this.months - other.months)
    }

    /**
     * 返回减去指定月数后的结果。
     * @param months 月数，可为负
     * @return 相减后的时间量
     */
    public func minus(months: Int32): Months {
        return Months(this.months - months)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Months {
        return Months(this.months * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Months {
        return Months(-this.months)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Months {
        return if (this.months < 0) { Months(-this.months) } else { this }
    }

    /**
     * 返回定义本时间量的单位（月）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.MONTHS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是月时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.MONTHS.name()) {
            return Int64(this.months)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.months), ChronoUnit.MONTHS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.months), ChronoUnit.MONTHS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 月数差值
     */
    public func compareTo(other: Months): Int32 {
        if (this.months == other.months) { return 0 }
        return if (this.months < other.months) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Months): Bool {
        return this.months == other.months
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.months)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code P6M}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "P" + this.months.toString() + "M"
    }

    /**
     * 按年数创建时间量（一年按 12 个月计）。
     * @param years 年数
     * @return 对应的时间量
     */
    public static func ofYears(years: Int32): Months {
        return Months(years * 12)
    }

    /**
     * 计算两个时间对象之间的月数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Months {
        return Months.of(Int32(startInclusive.until(endExclusive, ChronoUnit.MONTHS)))
    }

    /**
     * 从其他时间量转换为月数；非整月的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整月数时
     */
    public static func from(amount: TemporalAmount): Months {
        let same = amount as Months
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.MONTHS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole months: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Months.of(total)
    }

    /**
     * 将 ISO-8601 文本（可含年 Y、月 M 部分）解析为月数。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析或年、月均缺失时
     */
    public static func parse(text: String): Months {
        let re = Regex("(?i)^([-+]?)P(?:([-+]?[0-9]+)Y)?(?:([-+]?[0-9]+)M)?$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                let ys = safeGroup({ => m.matchString(2) })
                let ms = safeGroup({ => m.matchString(3) })
                if (ys.size == 0 && ms.size == 0) {
                    throw DateTimeParseException("Text cannot be parsed to Months", text, 0)
                }
                var total: Int32 = 0
                if (ys.size > 0) {
                    total = total + parseAmtInt(ys) * 12
                }
                if (ms.size > 0) {
                    total = total + parseAmtInt(ms)
                }
                return Months.of(total * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Months", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Months {
        if (divisor == 1) {
            return this
        }
        return Months.of(this.months / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.months > 0
    }

    /**
     * 转换为以月为单位的 [Period]。
     * @return 对应的时间量
     */
    public func toPeriod(): Period {
        return Period.ofMonths(this.months)
    }
}
