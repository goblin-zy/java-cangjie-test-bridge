package threeten4cj.time

/**
 * 两个 [LocalDate] 之间的日期区间，采用半开区间 {@code [start, end)}，即含起始、不含结束。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.LocalDateRange}。本类为不可变值类型；
 * 端点取 [LocalDate.MIN]/[LocalDate.MAX] 时表示该侧无界。提供从日期/年月/半年/季度/周
 * 等对象构造，以及包含、相邻、重叠、相接、交集、并集、跨度、天数计算与端点更换等操作。
 */
public class LocalDateRange <: ToString {

    /** 从最小到最大日期的全区间（两侧均无界）。 */
    public static let ALL: LocalDateRange = LocalDateRange(LocalDate.MIN, LocalDate.MAX)

    // 起始（含）、结束（不含）
    var startDate: LocalDate
    var endDate: LocalDate

    init(start: LocalDate, end: LocalDate) {
        this.startDate = start
        this.endDate = end
    }

    /**
     * 按起始、结束日期创建。
     * @param start 起始日期（含）
     * @param end 结束日期（不含）
     * @return 对应的区间
     */
    public static func of(start: LocalDate, end: LocalDate): LocalDateRange {
        if (start.compareTo(end) > 0) {
            throw DateTimeException("The start date must be before the end date")
        }
        return LocalDateRange(start, end)
    }

    /**
     * 按两个都包含的闭区间创建（结束日期加一天转为半开区间）。
     * @param start 起始日期（含）
     * @param end 结束日期（含）
     * @return 对应的区间
     */
    public static func ofClosed(start: LocalDate, end: LocalDate): LocalDateRange {
        let endExclusive = if (end.compareTo(LocalDate.MAX) == 0) { LocalDate.MAX } else { end.plusDays(1) }
        return LocalDateRange(start, endExclusive)
    }

    /**
     * 从日期、年月、半年、季度、周等时间对象转换为覆盖其范围的区间。
     * @param temporal 待转换的时间对象
     * @return 对应的区间
     * @throws DateTimeException 当对象类型无法识别时
     */
    public static func from(temporal: Temporal): LocalDateRange {
        match (temporal as LocalDate) {
            case Some(d) => return LocalDateRange.ofClosed(d, d)
            case None => ()
        }
        match (temporal as YearMonth) {
            case Some(ym) => return LocalDateRange.ofClosed(ym.atDay(1), ym.atEndOfMonth())
            case None => ()
        }
        match (temporal as YearHalf) {
            case Some(yh) => return LocalDateRange.ofClosed(yh.atDay(1), yh.atEndOfHalf())
            case None => ()
        }
        match (temporal as YearQuarter) {
            case Some(yq) => return LocalDateRange.ofClosed(yq.atDay(1), yq.atEndOfQuarter())
            case None => ()
        }
        match (temporal as YearWeek) {
            case Some(yw) =>
                return LocalDateRange.ofClosed(yw.atDay(DayOfWeek.MONDAY), yw.atDay(DayOfWeek.SUNDAY))
            case None => ()
        }
        throw DateTimeException("Unknown Temporal type")
    }

    /**
     * 创建位于指定日期的空区间（起始与结束相同）。
     * @param date 日期
     * @return 空区间
     */
    public static func ofEmpty(date: LocalDate): LocalDateRange {
        return LocalDateRange(date, date)
    }

    /**
     * 返回两侧均无界的区间。
     * @return 无界区间
     */
    public static func ofUnbounded(): LocalDateRange {
        return LocalDateRange.ALL
    }

    /**
     * 创建起始无界、到指定日期结束的区间。
     * @param end 结束日期
     * @return 对应的区间
     */
    public static func ofUnboundedStart(end: LocalDate): LocalDateRange {
        return LocalDateRange(LocalDate.MIN, end)
    }

    /**
     * 创建从指定日期开始、结束无界的区间。
     * @param start 起始日期
     * @return 对应的区间
     */
    public static func ofUnboundedEnd(start: LocalDate): LocalDateRange {
        return LocalDateRange(start, LocalDate.MAX)
    }

    /**
     * 将以 {@code /} 分隔两个日期的文本解析为区间。
     * @param text 区间文本
     * @return 对应的区间
     * @throws DateTimeParseException 当缺少 {@code /} 或任一端点无法解析时
     */
    public static func parse(text: String): LocalDateRange {
        let slashOpt = text.indexOf("/")
        match (slashOpt) {
            case Some(slashIdx) =>
                let startStr = text[0..slashIdx]
                let endStr = text[slashIdx + 1..text.size]
                let start = LocalDate.parse(startStr)
                let end = LocalDate.parse(endStr)
                return LocalDateRange(start, end)
            case None =>
                throw DateTimeParseException("LocalDateRange cannot be parsed, no forward slash found", text, 0)
        }
    }

    /**
     * 返回起始日期。
     * @return 起始日期
     */
    public func getStart(): LocalDate {
        return this.startDate
    }

    /**
     * 返回结束日期（不含）。
     * @return 结束日期
     */
    public func getEnd(): LocalDate {
        return this.endDate
    }

    /**
     * 返回包含的最后一天（结束日期减一天）。
     * @return 结束日期（含）
     */
    public func getEndInclusive(): LocalDate {
        if (this.endDate.compareTo(LocalDate.MAX) == 0) {
            return LocalDate.MAX
        }
        return this.endDate.minusDays(1)
    }

    /**
     * 判断区间是否为空（起始与结束相同）。
     * @return 为空返回 true
     */
    public func isEmpty(): Bool {
        return this.startDate.compareTo(this.endDate) == 0
    }

    /**
     * 判断起始是否无界。
     * @return 无界返回 true
     */
    public func isUnboundedStart(): Bool {
        return this.startDate.compareTo(LocalDate.MIN) == 0
    }

    /**
     * 判断结束是否无界。
     * @return 无界返回 true
     */
    public func isUnboundedEnd(): Bool {
        return this.endDate.compareTo(LocalDate.MAX) == 0
    }

    /**
     * 判断整个区间是否位于指定日期之后（起始不早于该日期）。
     * @param date 比较日期
     * @return 位于之后返回 true
     */
    public func isAfter(date: LocalDate): Bool {
        return this.startDate.compareTo(date) > 0
    }

    /**
     * 判断整个区间是否位于指定日期之前（结束不晚于该日期）。
     * @param date 比较日期
     * @return 位于之前返回 true
     */
    public func isBefore(date: LocalDate): Bool {
        return this.endDate.compareTo(date) <= 0 && this.startDate.compareTo(date) < 0
    }

    /**
     * 判断指定日期是否落在区间内（含起始、不含结束）。
     * @param date 待判断日期
     * @return 包含返回 true
     */
    public func contains(date: LocalDate): Bool {
        return this.startDate.compareTo(date) <= 0 &&
            (date.compareTo(this.endDate) < 0 || this.isUnboundedEnd())
    }

    /**
     * 判断本区间是否完全包围另一区间（端点可相等）。
     * @param other 比较区间
     * @return 包围返回 true
     */
    public func encloses(other: LocalDateRange): Bool {
        return this.startDate.compareTo(other.startDate) <= 0 && other.endDate.compareTo(this.endDate) <= 0
    }

    /**
     * 判断两区间是否相邻（端点相接但不重叠）。
     * @param other 比较区间
     * @return 相邻返回 true
     */
    public func abuts(other: LocalDateRange): Bool {
        return (this.endDate.compareTo(other.startDate) == 0) != (this.startDate.compareTo(other.endDate) == 0)
    }

    /**
     * 判断两区间是否相接（相等或存在交集）。
     * @param other 比较区间
     * @return 相接返回 true
     */
    public func isConnected(other: LocalDateRange): Bool {
        return this.equals(other) || (this.startDate.compareTo(other.endDate) <= 0 && other.startDate.compareTo(this.endDate) <= 0)
    }

    /**
     * 判断两区间是否存在非空重叠。
     * @param other 比较区间
     * @return 重叠返回 true
     */
    public func overlaps(other: LocalDateRange): Bool {
        return this.equals(other) || (this.startDate.compareTo(other.endDate) < 0 && other.startDate.compareTo(this.endDate) < 0)
    }

    /**
     * 返回两区间的交集。
     * @param other 比较区间
     * @return 交集区间
     * @throws DateTimeException 当两区间不相接时
     */
    public func intersection(other: LocalDateRange): LocalDateRange {
        if (!this.isConnected(other)) {
            throw DateTimeException("Ranges do not connect: " + this.toString() + " and " + other.toString())
        }
        let cmpStart = this.startDate.compareTo(other.startDate)
        let cmpEnd = this.endDate.compareTo(other.endDate)
        if (cmpStart >= 0 && cmpEnd <= 0) {
            return this
        } else if (cmpStart <= 0 && cmpEnd >= 0) {
            return other
        } else {
            let newStart = if (cmpStart >= 0) { this.startDate } else { other.startDate }
            let newEnd = if (cmpEnd <= 0) { this.endDate } else { other.endDate }
            return LocalDateRange(newStart, newEnd)
        }
    }

    /**
     * 返回两区间的并集（仅当相接时成立）。
     * @param other 比较区间
     * @return 并集区间
     * @throws DateTimeException 当两区间不相接时
     */
    public func union(other: LocalDateRange): LocalDateRange {
        if (!this.isConnected(other)) {
            throw DateTimeException("Ranges do not connect: " + this.toString() + " and " + other.toString())
        }
        let cmpStart = this.startDate.compareTo(other.startDate)
        let cmpEnd = this.endDate.compareTo(other.endDate)
        if (cmpStart >= 0 && cmpEnd <= 0) {
            return other
        } else if (cmpStart <= 0 && cmpEnd >= 0) {
            return this
        } else {
            let newStart = if (cmpStart >= 0) { other.startDate } else { this.startDate }
            let newEnd = if (cmpEnd <= 0) { other.endDate } else { this.endDate }
            return LocalDateRange(newStart, newEnd)
        }
    }

    /**
     * 返回同时覆盖两区间的最小区间（即使分离也成立）。
     * @param other 比较区间
     * @return 跨度区间
     */
    public func span(other: LocalDateRange): LocalDateRange {
        let cmpStart = this.startDate.compareTo(other.startDate)
        let cmpEnd = this.endDate.compareTo(other.endDate)
        let newStart = if (cmpStart >= 0) { other.startDate } else { this.startDate }
        let newEnd = if (cmpEnd <= 0) { other.endDate } else { this.endDate }
        return LocalDateRange(newStart, newEnd)
    }

    /**
     * 更换起始日期，返回新区间。
     * @param start 新起始
     * @return 调整后的区间
     */
    public func withStart(start: LocalDate): LocalDateRange {
        return LocalDateRange(start, this.endDate)
    }

    /**
     * 更换结束日期（不含），返回新区间。
     * @param end 新结束
     * @return 调整后的区间
     */
    public func withEnd(end: LocalDate): LocalDateRange {
        return LocalDateRange(this.startDate, end)
    }

    /**
     * 更换包含的最后一天（结束日期加一天），返回新区间。
     * @param end 新的结束日期（含）
     * @return 调整后的区间
     */
    public func withEndInclusive(end: LocalDate): LocalDateRange {
        let endExclusive = if (end.compareTo(LocalDate.MAX) == 0) { LocalDate.MAX } else { end.plusDays(1) }
        return LocalDateRange(this.startDate, endExclusive)
    }

    /**
     * 返回区间跨越的天数。
     * @return 天数
     */
    public func lengthInDays(): Int64 {
        if (this.isUnboundedStart() || this.isUnboundedEnd()) {
            return 2147483647
        }
        return this.endDate.toEpochDay() - this.startDate.toEpochDay()
    }

    /**
     * 转换为以天为单位的 [Period]。
     * @return 对应的时间量
     */
    public func toPeriod(): Period {
        return Period.ofDays(Int32(this.endDate.toEpochDay() - this.startDate.toEpochDay()))
    }

    /**
     * 判断两区间是否相等（两端点均相同）。
     * @param other 比较区间
     * @return 相等返回 true
     */
    public func equals(other: LocalDateRange): Bool {
        return this.startDate.compareTo(other.startDate) == 0 && this.endDate.compareTo(other.endDate) == 0
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.startDate.toEpochDay() * 1000000 + this.endDate.toEpochDay()
    }

    /**
     * 返回以 {@code /} 分隔两端点的文本。
     * @return 区间文本
     */
    public func toString(): String {
        return this.startDate.toString() + "/" + this.endDate.toString()
    }
}
