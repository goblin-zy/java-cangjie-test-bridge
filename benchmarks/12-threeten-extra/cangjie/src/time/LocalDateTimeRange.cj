package threeten4cj.time

/**
 * 两个 [LocalDateTime] 之间的日期时间区间，采用半开区间 {@code [start, end)}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.LocalDateTimeRange}。本类为不可变值类型，
 * 端点不含时区。提供包含、重叠、相邻、交集、并集、跨度与端点更换等操作。
 */
public class LocalDateTimeRange <: ToString {

    // 起始（含）、结束（不含）
    var startDateTime: LocalDateTime
    var endDateTime: LocalDateTime

    init(start: LocalDateTime, end: LocalDateTime) {
        this.startDateTime = start
        this.endDateTime = end
    }

    /**
     * 按起始、结束日期时间创建。
     * @param start 起始日期时间（含）
     * @param end 结束日期时间（不含）
     * @return 对应的区间
     */
    public static func of(start: LocalDateTime, end: LocalDateTime): LocalDateTimeRange {
        return LocalDateTimeRange(start, end)
    }

    /**
     * 返回起始日期时间。
     * @return 起始日期时间
     */
    public func getStart(): LocalDateTime {
        return this.startDateTime
    }

    /**
     * 返回结束日期时间。
     * @return 结束日期时间
     */
    public func getEnd(): LocalDateTime {
        return this.endDateTime
    }

    /**
     * 判断区间是否为空（起始与结束相同）。
     * @return 为空返回 true
     */
    public func isEmpty(): Bool {
        return this.startDateTime.isEqual(this.endDateTime)
    }

    /**
     * 判断指定日期时间是否落在区间内（含起始、不含结束）。
     * @param dateTime 待判断日期时间
     * @return 包含返回 true
     */
    public func contains(dateTime: LocalDateTime): Bool {
        return !this.startDateTime.isAfter(dateTime) && dateTime.isBefore(this.endDateTime)
    }

    /**
     * 判断两区间是否存在非空重叠。
     * @param other 比较区间
     * @return 重叠返回 true
     */
    public func overlaps(other: LocalDateTimeRange): Bool {
        return this.startDateTime.isBefore(other.endDateTime) && other.startDateTime.isBefore(this.endDateTime)
    }

    /**
     * 判断两区间是否相邻（端点相接但不重叠）。
     * @param other 比较区间
     * @return 相邻返回 true
     */
    public func abuts(other: LocalDateTimeRange): Bool {
        return this.startDateTime.isEqual(other.endDateTime) || other.startDateTime.isEqual(this.endDateTime)
    }

    /**
     * 返回两区间的交集。
     * @param other 比较区间
     * @return 交集区间
     * @throws DateTimeException 当两区间不重叠时
     */
    public func intersection(other: LocalDateTimeRange): LocalDateTimeRange {
        if (!this.overlaps(other)) {
            throw DateTimeException("Ranges do not overlap")
        }
        let start = if (this.startDateTime.isAfter(other.startDateTime)) { this.startDateTime } else { other.startDateTime }
        let end = if (this.endDateTime.isBefore(other.endDateTime)) { this.endDateTime } else { other.endDateTime }
        return LocalDateTimeRange(start, end)
    }

    /**
     * 返回两区间的并集（仅当重叠或相邻时成立）。
     * @param other 比较区间
     * @return 并集区间
     * @throws DateTimeException 当两区间既不重叠也不相邻时
     */
    public func union(other: LocalDateTimeRange): LocalDateTimeRange {
        if (!this.overlaps(other) && !this.abuts(other)) {
            throw DateTimeException("Ranges do not overlap or abut")
        }
        let start = if (this.startDateTime.isBefore(other.startDateTime)) { this.startDateTime } else { other.startDateTime }
        let end = if (this.endDateTime.isAfter(other.endDateTime)) { this.endDateTime } else { other.endDateTime }
        return LocalDateTimeRange(start, end)
    }

    /**
     * 返回同时覆盖两区间的最小区间（即使分离也成立）。
     * @param other 比较区间
     * @return 跨度区间
     */
    public func span(other: LocalDateTimeRange): LocalDateTimeRange {
        let start = if (this.startDateTime.isBefore(other.startDateTime)) { this.startDateTime } else { other.startDateTime }
        let end = if (this.endDateTime.isAfter(other.endDateTime)) { this.endDateTime } else { other.endDateTime }
        return LocalDateTimeRange(start, end)
    }

    /**
     * 更换起始日期时间，返回新区间。
     * @param start 新起始
     * @return 调整后的区间
     */
    public func withStart(start: LocalDateTime): LocalDateTimeRange {
        return LocalDateTimeRange(start, this.endDateTime)
    }

    /**
     * 更换结束日期时间，返回新区间。
     * @param end 新结束
     * @return 调整后的区间
     */
    public func withEnd(end: LocalDateTime): LocalDateTimeRange {
        return LocalDateTimeRange(this.startDateTime, end)
    }

    /**
     * 返回以 {@code /} 分隔两端点的文本。
     * @return 区间文本
     */
    public func toString(): String {
        return this.startDateTime.toString() + "/" + this.endDateTime.toString()
    }
}
