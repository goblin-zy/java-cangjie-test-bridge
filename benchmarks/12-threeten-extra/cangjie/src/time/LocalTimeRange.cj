package threeten4cj.time

/**
 * 一天之内两个 [LocalTime] 之间的区间，采用半开区间 {@code [start, end)}。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.LocalTimeRange}。本类为不可变值类型，
 * 端点不含日期与时区，所有比较以天内纳秒进行。提供包含、重叠、相邻、交集、并集、跨度
 * 与端点更换等操作。
 */
public class LocalTimeRange <: ToString {

    // 起始（含）、结束（不含）
    var startTime: LocalTime
    var endTime: LocalTime

    init(start: LocalTime, end: LocalTime) {
        this.startTime = start
        this.endTime = end
    }

    /**
     * 按起始、结束时间创建。
     * @param start 起始时间（含）
     * @param end 结束时间（不含）
     * @return 对应的区间
     */
    public static func of(start: LocalTime, end: LocalTime): LocalTimeRange {
        return LocalTimeRange(start, end)
    }

    /**
     * 返回起始时间。
     * @return 起始时间
     */
    public func getStart(): LocalTime {
        return this.startTime
    }

    /**
     * 返回结束时间。
     * @return 结束时间
     */
    public func getEnd(): LocalTime {
        return this.endTime
    }

    /**
     * 判断区间是否为空（起始与结束相同）。
     * @return 为空返回 true
     */
    public func isEmpty(): Bool {
        return this.startTime.toNanoOfDay() == this.endTime.toNanoOfDay()
    }

    /**
     * 判断指定时间是否落在区间内（含起始、不含结束）。
     * @param time 待判断时间
     * @return 包含返回 true
     */
    public func contains(time: LocalTime): Bool {
        return this.startTime.toNanoOfDay() <= time.toNanoOfDay() && time.toNanoOfDay() < this.endTime.toNanoOfDay()
    }

    /**
     * 判断两区间是否存在非空重叠。
     * @param other 比较区间
     * @return 重叠返回 true
     */
    public func overlaps(other: LocalTimeRange): Bool {
        return this.startTime.toNanoOfDay() < other.endTime.toNanoOfDay() && other.startTime.toNanoOfDay() < this.endTime.toNanoOfDay()
    }

    /**
     * 判断两区间是否相邻（端点相接但不重叠）。
     * @param other 比较区间
     * @return 相邻返回 true
     */
    public func abuts(other: LocalTimeRange): Bool {
        return this.startTime.toNanoOfDay() == other.endTime.toNanoOfDay() || other.startTime.toNanoOfDay() == this.endTime.toNanoOfDay()
    }

    /**
     * 返回两区间的交集。
     * @param other 比较区间
     * @return 交集区间
     * @throws DateTimeException 当两区间不重叠时
     */
    public func intersection(other: LocalTimeRange): LocalTimeRange {
        if (!this.overlaps(other)) {
            throw DateTimeException("Ranges do not overlap")
        }
        let start = if (this.startTime.toNanoOfDay() > other.startTime.toNanoOfDay()) { this.startTime } else { other.startTime }
        let end = if (this.endTime.toNanoOfDay() < other.endTime.toNanoOfDay()) { this.endTime } else { other.endTime }
        return LocalTimeRange(start, end)
    }

    /**
     * 返回两区间的并集（仅当重叠或相邻时成立）。
     * @param other 比较区间
     * @return 并集区间
     * @throws DateTimeException 当两区间既不重叠也不相邻时
     */
    public func union(other: LocalTimeRange): LocalTimeRange {
        if (!this.overlaps(other) && !this.abuts(other)) {
            throw DateTimeException("Ranges do not overlap or abut")
        }
        let start = if (this.startTime.toNanoOfDay() < other.startTime.toNanoOfDay()) { this.startTime } else { other.startTime }
        let end = if (this.endTime.toNanoOfDay() > other.endTime.toNanoOfDay()) { this.endTime } else { other.endTime }
        return LocalTimeRange(start, end)
    }

    /**
     * 返回同时覆盖两区间的最小区间（即使分离也成立）。
     * @param other 比较区间
     * @return 跨度区间
     */
    public func span(other: LocalTimeRange): LocalTimeRange {
        let start = if (this.startTime.toNanoOfDay() < other.startTime.toNanoOfDay()) { this.startTime } else { other.startTime }
        let end = if (this.endTime.toNanoOfDay() > other.endTime.toNanoOfDay()) { this.endTime } else { other.endTime }
        return LocalTimeRange(start, end)
    }

    /**
     * 更换起始时间，返回新区间。
     * @param start 新起始
     * @return 调整后的区间
     */
    public func withStart(start: LocalTime): LocalTimeRange {
        return LocalTimeRange(start, this.endTime)
    }

    /**
     * 更换结束时间，返回新区间。
     * @param end 新结束
     * @return 调整后的区间
     */
    public func withEnd(end: LocalTime): LocalTimeRange {
        return LocalTimeRange(this.startTime, end)
    }

    /**
     * 返回以 {@code /} 分隔两端点的文本。
     * @return 区间文本
     */
    public func toString(): String {
        return this.startTime.toString() + "/" + this.endTime.toString()
    }
}
