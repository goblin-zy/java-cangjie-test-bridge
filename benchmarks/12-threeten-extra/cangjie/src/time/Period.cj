package threeten4cj.time

/**
 * 基于日期的时间量，以年、月、日表示，例如 {@code P1Y2M3D}。
 *
 * 对应 Java 的 {@code java.time.Period}，表示日期之间以日历单位计量的差值。
 * 本类为不可变值类型，所有运算均返回新实例；实现 [TemporalAmount]，可整体加到日期对象上。
 *
 * 注意"月"为估计时长（不同月份天数不同），因此 Period 不能像 [TimeDuration] 那样精确换算为秒。
 */
public class Period <: ToString & TemporalAmount {

    /** 零时长常量。 */
    public static let ZERO: Period = Period(0, 0, 0)

    // 年、月、日数量
    var years: Int32
    var months: Int32
    var days: Int32

    init(years: Int32, months: Int32, days: Int32) {
        this.years = years
        this.months = months
        this.days = days
    }

    /**
     * 按年、月、日创建时间量。
     * @param years 年
     * @param months 月
     * @param days 日
     * @return 对应的时间量
     */
    public static func of(years: Int32, months: Int32, days: Int32): Period {
        return Period(years, months, days)
    }

    /**
     * 创建仅含年数的时间量。
     * @param years 年
     * @return 对应的时间量
     */
    public static func ofYears(years: Int32): Period {
        return Period(years, 0, 0)
    }

    /**
     * 创建仅含月数的时间量。
     * @param months 月
     * @return 对应的时间量
     */
    public static func ofMonths(months: Int32): Period {
        return Period(0, months, 0)
    }

    /**
     * 创建仅含周数的时间量（以 7 倍天存储）。
     * @param weeks 周
     * @return 对应的时间量
     */
    public static func ofWeeks(weeks: Int32): Period {
        return Period(0, 0, weeks * 7)
    }

    /**
     * 创建仅含天数的时间量。
     * @param days 日
     * @return 对应的时间量
     */
    public static func ofDays(days: Int32): Period {
        return Period(0, 0, days)
    }

    /**
     * 返回年数。
     * @return 年
     */
    public func getYears(): Int32 {
        return this.years
    }

    /**
     * 返回月数。
     * @return 月
     */
    public func getMonths(): Int32 {
        return this.months
    }

    /**
     * 返回天数。
     * @return 日
     */
    public func getDays(): Int32 {
        return this.days
    }

    /**
     * 判断三部分是否全为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.years == 0 && this.months == 0 && this.days == 0
    }

    /**
     * 判断任一部分是否为负。
     * @return 含负值返回 true
     */
    public func isNegative(): Bool {
        return this.years < 0 || this.months < 0 || this.days < 0
    }

    /**
     * 设置年数，返回新时间量。
     * @param years 新年
     * @return 调整后的时间量
     */
    public func withYears(years: Int32): Period {
        return Period(years, this.months, this.days)
    }

    /**
     * 设置月数，返回新时间量。
     * @param months 新月
     * @return 调整后的时间量
     */
    public func withMonths(months: Int32): Period {
        return Period(this.years, months, this.days)
    }

    /**
     * 设置天数，返回新时间量。
     * @param days 新日
     * @return 调整后的时间量
     */
    public func withDays(days: Int32): Period {
        return Period(this.years, this.months, days)
    }

    /**
     * 返回与另一时间量逐部分相加后的结果。
     * @param periodToAdd 要加的时间量
     * @return 相加后的时间量
     */
    public func plus(periodToAdd: Period): Period {
        return Period(this.years + periodToAdd.years, this.months + periodToAdd.months, this.days + periodToAdd.days)
    }

    /**
     * 返回加上指定年数后的时间量。
     * @param yearsToAdd 年数，可为负
     * @return 调整后的时间量
     */
    public func plusYears(yearsToAdd: Int32): Period {
        return Period(this.years + yearsToAdd, this.months, this.days)
    }

    /**
     * 返回加上指定月数后的时间量。
     * @param monthsToAdd 月数，可为负
     * @return 调整后的时间量
     */
    public func plusMonths(monthsToAdd: Int32): Period {
        return Period(this.years, this.months + monthsToAdd, this.days)
    }

    /**
     * 返回加上指定天数后的时间量。
     * @param daysToAdd 天数，可为负
     * @return 调整后的时间量
     */
    public func plusDays(daysToAdd: Int32): Period {
        return Period(this.years, this.months, this.days + daysToAdd)
    }

    /**
     * 返回与另一时间量逐部分相减后的结果。
     * @param periodToSubtract 要减的时间量
     * @return 相减后的时间量
     */
    public func minus(periodToSubtract: Period): Period {
        return Period(this.years - periodToSubtract.years, this.months - periodToSubtract.months, this.days - periodToSubtract.days)
    }

    /**
     * 返回减去指定年数后的时间量。
     * @param yearsToSubtract 年数，可为负
     * @return 调整后的时间量
     */
    public func minusYears(yearsToSubtract: Int32): Period {
        return this.plusYears(-yearsToSubtract)
    }

    /**
     * 返回减去指定月数后的时间量。
     * @param monthsToSubtract 月数，可为负
     * @return 调整后的时间量
     */
    public func minusMonths(monthsToSubtract: Int32): Period {
        return this.plusMonths(-monthsToSubtract)
    }

    /**
     * 返回减去指定天数后的时间量。
     * @param daysToSubtract 天数，可为负
     * @return 调整后的时间量
     */
    public func minusDays(daysToSubtract: Int32): Period {
        return this.plusDays(-daysToSubtract)
    }

    /**
     * 返回三部分统一乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的时间量
     */
    public func multipliedBy(scalar: Int32): Period {
        return Period(this.years * scalar, this.months * scalar, this.days * scalar)
    }

    /**
     * 返回取反后的时间量。
     * @return 取反后的时间量
     */
    public func negated(): Period {
        return this.multipliedBy(-1)
    }

    /**
     * 将年、月归一化（月数超过 12 的部分进位为年），日保持不变。
     * @return 归一化后的时间量
     */
    public func normalized(): Period {
        var totalMonths = Int64(this.years) * 12 + Int64(this.months)
        let normalizedYears = Int32(totalMonths / 12)
        let normalizedMonths = Int32(totalMonths % 12)
        return Period(normalizedYears, normalizedMonths, this.days)
    }

    /**
     * 返回年与月合计的总月数。
     * @return 总月数
     */
    public func toTotalMonths(): Int64 {
        return Int64(this.years) * 12 + Int64(this.months)
    }

    /**
     * 计算两个日期之间的时间量，结果为完整的年、月与剩余日。
     * @param start 起始日期（含）
     * @param end 结束日期（不含）
     * @return 对应的时间量
     */
    public static func between(start: LocalDate, end: LocalDate): Period {
        var totalMonths = (Int64(end.getYear()) * 12 + Int64(end.getMonthValue() - 1)) -
            (Int64(start.getYear()) * 12 + Int64(start.getMonthValue() - 1))
        var days = end.getDayOfMonth() - start.getDayOfMonth()
        if (totalMonths > 0 && days < 0) {
            totalMonths = totalMonths - 1
            let calc = start.plusMonths(totalMonths)
            days = Int32(end.toEpochDay() - calc.toEpochDay())
        } else if (totalMonths < 0 && days > 0) {
            totalMonths = totalMonths + 1
            days = days - end.lengthOfMonth()
        }
        let years = Int32(totalMonths / 12)
        let months = Int32(totalMonths % 12)
        return Period(years, months, days)
    }

    /**
     * 将 ISO-8601 时间量字符串（如 {@code P1Y2M3D}）解析。
     * @param text 时间量文本
     * @return 解析得到的时间量
     * @throws DateTimeParseException 当文本格式不合法时
     */
    public static func parse(text: String): Period {
        if (text.size < 2) {
            throw DateTimeParseException("Text cannot be parsed to a Period", text, 0)
        }
        var pos: Int64 = 0
        var overallNeg = false
        let c0 = text[0]
        if (c0 == 45) {
            overallNeg = true
            pos = 1
        } else if (c0 == 43) {
            pos = 1
        }
        if (pos >= text.size || (text[pos] != 80 && text[pos] != 112)) {
            throw DateTimeParseException("Period must start with P", text, Int32(pos))
        }
        pos++
        var years: Int64 = 0
        var months: Int64 = 0
        var weeks: Int64 = 0
        var days: Int64 = 0
        var count = 0
        while (pos < text.size) {
            var segNeg = false
            if (text[pos] == 45) {
                segNeg = true
                pos++
            } else if (text[pos] == 43) {
                pos++
            }
            let numStart = pos
            var num: Int64 = 0
            while (pos < text.size && text[pos] >= 48 && text[pos] <= 57) {
                num = num * 10 + (Int64(text[pos]) - 48)
                pos++
            }
            if (pos == numStart) {
                throw DateTimeParseException("Expected number in Period", text, Int32(pos))
            }
            if (segNeg) { num = -num }
            if (pos >= text.size) {
                throw DateTimeParseException("Missing unit in Period", text, Int32(pos))
            }
            let unit = text[pos]
            pos++
            if (unit == 89 || unit == 121) {
                years = num
            } else if (unit == 77 || unit == 109) {
                months = num
            } else if (unit == 87 || unit == 119) {
                weeks = num
            } else if (unit == 68 || unit == 100) {
                days = num
            } else {
                throw DateTimeParseException("Invalid unit in Period", text, Int32(pos))
            }
            count++
        }
        if (count == 0) {
            throw DateTimeParseException("Text cannot be parsed to a Period", text, 0)
        }
        days = days + weeks * 7
        if (overallNeg) {
            years = -years
            months = -months
            days = -days
        }
        if (years < -2147483648 || years > 2147483647 ||
            months < -2147483648 || months > 2147483647 ||
            days < -2147483648 || days > 2147483647) {
            throw DateTimeParseException("Period value out of 32-bit range", text, 0)
        }
        return Period(Int32(years), Int32(months), Int32(days))
    }

    /**
     * 返回 ISO-8601 时间量字符串；零时长返回 {@code P0D}。
     * @return 时间量文本
     */
    public func toString(): String {
        if (this.isZero()) {
            return "P0D"
        }
        var result = "P"
        if (this.years != 0) {
            result = result + this.years.toString() + "Y"
        }
        if (this.months != 0) {
            result = result + this.months.toString() + "M"
        }
        if (this.days != 0) {
            result = result + this.days.toString() + "D"
        }
        return result
    }

    /**
     * 返回定义本时间量的单位（年、月、日）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.YEARS, ChronoUnit.MONTHS, ChronoUnit.DAYS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func get(unit: TemporalUnit): Int64 {
        let name = unit.name()
        if (name == ChronoUnit.YEARS.name()) { return Int64(this.years) }
        if (name == ChronoUnit.MONTHS.name()) { return Int64(this.months) }
        if (name == ChronoUnit.DAYS.name()) { return Int64(this.days) }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }

    /**
     * 将本时间量加到指定时间对象上（零值部分跳过）。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        var result = temporal
        if (this.years != 0) {
            result = result.plusUnit(Int64(this.years), ChronoUnit.YEARS)
        }
        if (this.months != 0) {
            result = result.plusUnit(Int64(this.months), ChronoUnit.MONTHS)
        }
        if (this.days != 0) {
            result = result.plusUnit(Int64(this.days), ChronoUnit.DAYS)
        }
        return result
    }

    /**
     * 从指定时间对象中减去本时间量。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        var result = temporal
        if (this.years != 0) {
            result = result.minusUnit(Int64(this.years), ChronoUnit.YEARS)
        }
        if (this.months != 0) {
            result = result.minusUnit(Int64(this.months), ChronoUnit.MONTHS)
        }
        if (this.days != 0) {
            result = result.minusUnit(Int64(this.days), ChronoUnit.DAYS)
        }
        return result
    }
}
