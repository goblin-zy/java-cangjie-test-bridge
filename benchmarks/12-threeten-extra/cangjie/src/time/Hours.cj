package threeten4cj.time

import std.regex.Regex

/**
 * 以"小时"为单一单位的时间量，例如 {@code PT3H}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Hours}。本类为不可变值类型，
 * 仅保存小时数；实现 [TemporalAmount]，可整体加到/减出时间对象，并提供算术、比较、
 * 解析与向 [TimeDuration] 转换等操作。
 */
public class Hours <: ToString & TemporalAmount {

    /** 零小时常量。 */
    public static let ZERO: Hours = Hours(0)
    /** 一小时常量。 */
    public static let ONE: Hours = Hours(1)

    // 小时数
    var hours: Int32

    init(hours: Int32) {
        this.hours = hours
    }

    /**
     * 按小时数创建。
     * @param hours 小时数
     * @return 对应的时间量
     */
    public static func of(hours: Int32): Hours {
        return Hours(hours)
    }

    /**
     * 返回小时数。
     * @return 小时数
     */
    public func getHours(): Int32 {
        return this.hours
    }

    /**
     * 返回本时间量的数值（即小时数）。
     * @return 数值
     */
    public func getAmount(): Int32 {
        return this.hours
    }

    /**
     * 判断是否为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.hours == 0
    }

    /**
     * 判断是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.hours < 0
    }

    /**
     * 返回与另一时间量相加后的结果。
     * @param other 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(other: Hours): Hours {
        return Hours(this.hours + other.hours)
    }

    /**
     * 返回加上指定小时数后的结果。
     * @param hours 小时数，可为负
     * @return 相加后的时间量
     */
    public func plus(hours: Int32): Hours {
        return Hours(this.hours + hours)
    }

    /**
     * 返回与另一时间量相减后的结果。
     * @param other 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(other: Hours): Hours {
        return Hours(this.hours - other.hours)
    }

    /**
     * 返回减去指定小时数后的结果。
     * @param hours 小时数，可为负
     * @return 相减后的时间量
     */
    public func minus(hours: Int32): Hours {
        return Hours(this.hours - hours)
    }

    /**
     * 返回乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Hours {
        return Hours(this.hours * scalar)
    }

    /**
     * 返回取反后的结果。
     * @return 取反后的时间量
     */
    public func negated(): Hours {
        return Hours(-this.hours)
    }

    /**
     * 返回绝对值。
     * @return 非负的时间量
     */
    public func abs(): Hours {
        return if (this.hours < 0) { Hours(-this.hours) } else { this }
    }

    /**
     * 返回定义本时间量的单位（小时）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.HOURS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不是小时时
     */
    public func get(unit: TemporalUnit): Int64 {
        if (unit.name() == ChronoUnit.HOURS.name()) {
            return Int64(this.hours)
        }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + unit.name())
    }

    /**
     * 将本时间量加到时间对象上。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        return temporal.plusUnit(Int64(this.hours), ChronoUnit.HOURS)
    }

    /**
     * 从时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        return temporal.minusUnit(Int64(this.hours), ChronoUnit.HOURS)
    }

    /**
     * 比较两个时间量。
     * @param other 比较对象
     * @return 小时数差值
     */
    public func compareTo(other: Hours): Int32 {
        if (this.hours == other.hours) { return 0 }
        return if (this.hours < other.hours) { -1 } else { 1 }
    }

    /**
     * 判断两个时间量是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: Hours): Bool {
        return this.hours == other.hours
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.hours)
    }

    /**
     * 返回 ISO-8601 文本，如 {@code PT3H}。
     * @return 时间量文本
     */
    public func toString(): String {
        return "PT" + this.hours.toString() + "H"
    }

    /**
     * 计算两个时间对象之间的小时数。
     * @param startInclusive 起始时间（含）
     * @param endExclusive 结束时间（不含）
     * @return 对应的时间量
     */
    public static func between(startInclusive: Temporal, endExclusive: Temporal): Hours {
        return Hours.of(Int32(startInclusive.until(endExclusive, ChronoUnit.HOURS)))
    }

    /**
     * 从其他时间量转换为小时数；非整小时的部分会导致异常。
     * @param amount 待转换的时间量
     * @return 对应的时间量
     * @throws DateTimeException 当无法换算为整小时数时
     */
    public static func from(amount: TemporalAmount): Hours {
        let same = amount as Hours
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        var total: Int32 = 0
        for (unit in amount.getUnits()) {
            let v = amount.get(unit)
            if (v != 0) {
                let conv = Temporals.convertAmount(v, unit, ChronoUnit.HOURS)
                if (conv[1] != 0) {
                    throw DateTimeException("Amount could not be converted to whole hours: " + v.toString() + " " + unit.name())
                }
                total = total + Int32(conv[0])
            }
        }
        return Hours.of(total)
    }

    /**
     * 将 ISO-8601 文本（可含天 D 与小时 H 部分，一天按 24 小时计）解析。
     * @param text 待解析文本
     * @return 对应的时间量
     * @throws DateTimeParseException 当文本无法解析或天、小时均缺失时
     */
    public static func parse(text: String): Hours {
        let re = Regex("(?i)^([-+]?)P(?:([-+]?[0-9]+)D)?(?:T(?:([-+]?[0-9]+)H)?)?$")
        let mo = re.find(text, group: true)
        match (mo) {
            case Some(m) =>
                let sign = negSign(safeGroup({ => m.matchString(1) }))
                let ds = safeGroup({ => m.matchString(2) })
                let hs = safeGroup({ => m.matchString(3) })
                if (ds.size == 0 && hs.size == 0) {
                    throw DateTimeParseException("Text cannot be parsed to Hours", text, 0)
                }
                var total: Int32 = 0
                if (ds.size > 0) {
                    total = total + parseAmtInt(ds) * 24
                }
                if (hs.size > 0) {
                    total = total + parseAmtInt(hs)
                }
                return Hours.of(total * sign)
            case None =>
                throw DateTimeParseException("Text cannot be parsed to Hours", text, 0)
        }
    }

    /**
     * 返回除以标量后的结果（向零取整）。
     * @param divisor 除数（非零）
     * @return 缩放后的时间量
     */
    public func dividedBy(divisor: Int32): Hours {
        if (divisor == 1) {
            return this
        }
        return Hours.of(this.hours / divisor)
    }

    /**
     * 判断是否为正。
     * @return 为正返回 true
     */
    public func isPositive(): Bool {
        return this.hours > 0
    }

    /**
     * 转换为相同时长的 [TimeDuration]。
     * @return 对应的时长
     */
    public func toDuration(): TimeDuration {
        return TimeDuration.ofHours(Int64(this.hours))
    }

    /**
     * 转换为相同时长的 [TimeDuration]（与 [toDuration] 等价）。
     * @return 对应的时长
     */
    public func toPeriod(): TimeDuration {
        return this.toDuration()
    }
}
