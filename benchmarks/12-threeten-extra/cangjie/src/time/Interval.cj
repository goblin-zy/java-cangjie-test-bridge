package threeten4cj.time

/**
 * UTC 时间轴上两个时刻之间的区间，采用半开区间 {@code [start, end)}，即含起始、不含结束。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Interval}。本类为不可变值类型，
 * 端点为 [Instant]；当端点取 [Instant.MIN]/[Instant.MAX] 时表示该侧无界。提供包含、
 * 相邻、重叠、相接、交集、并集、跨度以及端点移动等操作。
 */
public class Interval <: ToString {

    /** 从最小到最大时刻的全区间（两侧均无界）。 */
    public static let ALL: Interval = Interval(Instant.MIN, Instant.MAX)

    // 起始（含）、结束（不含）
    var startInstant: Instant
    var endInstant: Instant

    init(start: Instant, end: Instant) {
        this.startInstant = start
        this.endInstant = end
    }

    /**
     * 按起始、结束时刻创建。
     * @param start 起始时刻（含）
     * @param end 结束时刻（不含）
     * @return 对应的区间
     */
    public static func of(start: Instant, end: Instant): Interval {
        if (start.compareTo(end) > 0) {
            throw DateTimeException("The start instant must be before the end instant")
        }
        return Interval(start, end)
    }

    /**
     * 按起始时刻与时长创建（结束 = 起始 + 时长）。
     * @param start 起始时刻
     * @param duration 时长
     * @return 对应的区间
     */
    public static func of(start: Instant, duration: TimeDuration): Interval {
        let end = start.plusSeconds(duration.getSeconds()).plusNanos(Int64(duration.getNano()))
        return Interval(start, end)
    }

    /**
     * 按时长与结束时刻创建（起始 = 结束 - 时长）。
     * @param duration 时长
     * @param end 结束时刻
     * @return 对应的区间
     */
    public static func of(duration: TimeDuration, end: Instant): Interval {
        let start = end.minusSeconds(duration.getSeconds()).minusNanos(Int64(duration.getNano()))
        return Interval(start, end)
    }

    /**
     * 创建从指定时刻开始、结束无界的区间。
     * @param start 起始时刻
     * @return 对应的区间
     */
    public static func startingAt(start: Instant): Interval {
        return Interval.ALL.withStart(start)
    }

    /**
     * 创建起始无界、到指定时刻结束的区间。
     * @param end 结束时刻
     * @return 对应的区间
     */
    public static func endingAt(end: Instant): Interval {
        return Interval.ALL.withEnd(end)
    }

    /**
     * 将以 {@code /} 分隔两个时刻的 ISO-8601 文本解析为区间。
     * @param text 区间文本
     * @return 对应的区间
     * @throws DateTimeParseException 当缺少 {@code /} 或任一端点无法解析时
     */
    public static func parse(text: String): Interval {
        let slashOpt = text.indexOf("/")
        match (slashOpt) {
            case Some(slashIdx) =>
                let leftStr = text[0..slashIdx]
                let rightStr = text[slashIdx + 1..text.size]
                if (leftStr.size > 0 && leftStr[0] == UInt8(80)) {
                    let duration = TimeDuration.parse(leftStr)
                    let end = Instant.parse(rightStr)
                    return Interval.of(duration, end)
                }
                if (rightStr.size > 0 && rightStr[0] == UInt8(80)) {
                    let start = Instant.parse(leftStr)
                    let duration = TimeDuration.parse(rightStr)
                    return Interval.of(start, duration)
                }
                let start = Instant.parse(leftStr)
                let end = Instant.parse(rightStr)
                return Interval.of(start, end)
            case None =>
                throw DateTimeParseException("Interval cannot be parsed, no forward slash found", text, 0)
        }
    }


    /**
     * 返回起始时刻。
     * @return 起始时刻
     */
    public func getStart(): Instant {
        return this.startInstant
    }

    /**
     * 返回结束时刻。
     * @return 结束时刻
     */
    public func getEnd(): Instant {
        return this.endInstant
    }

    /**
     * 判断区间是否为空（起始与结束相同）。
     * @return 为空返回 true
     */
    public func isEmpty(): Bool {
        return this.startInstant.compareTo(this.endInstant) == 0
    }

    /**
     * 判断起始是否无界（等于 Instant.MIN）。
     * @return 无界返回 true
     */
    public func isUnboundedStart(): Bool {
        return this.startInstant.compareTo(Instant.MIN) == 0
    }

    /**
     * 判断结束是否无界（等于 Instant.MAX）。
     * @return 无界返回 true
     */
    public func isUnboundedEnd(): Bool {
        return this.endInstant.compareTo(Instant.MAX) == 0
    }

    /**
     * 判断整个区间是否位于指定时刻之后（起始不早于该时刻）。
     * @param instant 比较时刻
     * @return 位于之后返回 true
     */
    public func isAfter(instant: Instant): Bool {
        return this.startsAfter(instant)
    }

    /**
     * 判断整个区间是否位于指定时刻之前（结束不晚于该时刻）。
     * @param instant 比较时刻
     * @return 位于之前返回 true
     */
    public func isBefore(instant: Instant): Bool {
        return this.endsAtOrBefore(instant) && this.startsBefore(instant)
    }

    /**
     * 判断本区间是否完全位于另一区间之后（不相邻且不相等）。
     * @param other 比较区间
     * @return 位于之后返回 true
     */
    public func isAfterInterval(other: Interval): Bool {
        return this.startInstant.compareTo(other.endInstant) >= 0 && !this.equals(other)
    }

    /**
     * 判断本区间是否完全位于另一区间之前。
     * @param other 比较区间
     * @return 位于之前返回 true
     */
    public func isBeforeInterval(other: Interval): Bool {
        return this.endInstant.compareTo(other.startInstant) <= 0 && !this.equals(other)
    }

    /**
     * 判断指定时刻是否落在本区间内（含起始、不含结束）。
     * @param instant 待判断时刻
     * @return 包含返回 true
     */
    public func contains(instant: Instant): Bool {
        return this.startsAtOrBefore(instant) && this.endsAfter(instant)
    }

    /**
     * 判断本区间是否完全包围另一区间（端点可相等）。
     * @param other 比较区间
     * @return 包围返回 true
     */
    public func encloses(other: Interval): Bool {
        return this.startInstant.compareTo(other.startInstant) <= 0 && other.endInstant.compareTo(this.endInstant) <= 0
    }

    /**
     * 判断两区间是否相邻（端点相接但不重叠），恰有一对端点相等。
     * @param other 比较区间
     * @return 相邻返回 true
     */
    public func abuts(other: Interval): Bool {
        return (this.endInstant.compareTo(other.startInstant) == 0) != (this.startInstant.compareTo(other.endInstant) == 0)
    }

    /**
     * 判断两区间是否相接（相等或存在交集，即不分离）。
     * @param other 比较区间
     * @return 相接返回 true
     */
    public func isConnected(other: Interval): Bool {
        return this.equals(other) || (this.startInstant.compareTo(other.endInstant) <= 0 && other.startInstant.compareTo(this.endInstant) <= 0)
    }

    /**
     * 判断两区间是否存在非空重叠。
     * @param other 比较区间
     * @return 重叠返回 true
     */
    public func overlaps(other: Interval): Bool {
        return this.equals(other) || (this.startInstant.compareTo(other.endInstant) < 0 && other.startInstant.compareTo(this.endInstant) < 0)
    }

    /**
     * 返回两区间的交集。
     * @param other 比较区间
     * @return 交集区间
     * @throws DateTimeException 当两区间不相接时
     */
    public func intersection(other: Interval): Interval {
        if (!this.isConnected(other)) {
            throw DateTimeException("Intervals do not connect: " + this.toString() + " and " + other.toString())
        }
        let cmpStart = this.startInstant.compareTo(other.startInstant)
        let cmpEnd = this.endInstant.compareTo(other.endInstant)
        if (cmpStart >= 0 && cmpEnd <= 0) {
            return this
        } else if (cmpStart <= 0 && cmpEnd >= 0) {
            return other
        } else {
            let newStart = if (cmpStart >= 0) { this.startInstant } else { other.startInstant }
            let newEnd = if (cmpEnd <= 0) { this.endInstant } else { other.endInstant }
            return Interval(newStart, newEnd)
        }
    }

    /**
     * 返回两区间的并集（仅当相接时成立）。
     * @param other 比较区间
     * @return 并集区间
     * @throws DateTimeException 当两区间不相接时
     */
    public func union(other: Interval): Interval {
        if (!this.isConnected(other)) {
            throw DateTimeException("Intervals do not connect: " + this.toString() + " and " + other.toString())
        }
        let cmpStart = this.startInstant.compareTo(other.startInstant)
        let cmpEnd = this.endInstant.compareTo(other.endInstant)
        if (cmpStart >= 0 && cmpEnd <= 0) {
            return other
        } else if (cmpStart <= 0 && cmpEnd >= 0) {
            return this
        } else {
            let newStart = if (cmpStart >= 0) { other.startInstant } else { this.startInstant }
            let newEnd = if (cmpEnd <= 0) { other.endInstant } else { this.endInstant }
            return Interval(newStart, newEnd)
        }
    }

    /**
     * 返回同时覆盖两区间的最小区间（即使两区间分离也成立）。
     * @param other 比较区间
     * @return 跨度区间
     */
    public func span(other: Interval): Interval {
        let cmpStart = this.startInstant.compareTo(other.startInstant)
        let cmpEnd = this.endInstant.compareTo(other.endInstant)
        let newStart = if (cmpStart >= 0) { other.startInstant } else { this.startInstant }
        let newEnd = if (cmpEnd <= 0) { other.endInstant } else { this.endInstant }
        return Interval(newStart, newEnd)
    }

    /**
     * 判断起始是否严格早于指定时刻。
     * @param instant 比较时刻
     * @return 早于返回 true
     */
    public func startsBefore(instant: Instant): Bool {
        return this.startInstant.compareTo(instant) < 0
    }

    /**
     * 判断起始是否不晚于指定时刻。
     * @param instant 比较时刻
     * @return 不晚于返回 true
     */
    public func startsAtOrBefore(instant: Instant): Bool {
        return this.startInstant.compareTo(instant) <= 0
    }

    /**
     * 判断起始是否严格晚于指定时刻。
     * @param instant 比较时刻
     * @return 晚于返回 true
     */
    public func startsAfter(instant: Instant): Bool {
        return this.startInstant.compareTo(instant) > 0
    }

    /**
     * 判断起始是否不早于指定时刻。
     * @param instant 比较时刻
     * @return 不早于返回 true
     */
    public func startsAtOrAfter(instant: Instant): Bool {
        return this.startInstant.compareTo(instant) >= 0
    }

    /**
     * 判断结束是否严格早于指定时刻。
     * @param instant 比较时刻
     * @return 早于返回 true
     */
    public func endsBefore(instant: Instant): Bool {
        return this.endInstant.compareTo(instant) < 0
    }

    /**
     * 判断结束是否不晚于指定时刻。
     * @param instant 比较时刻
     * @return 不晚于返回 true
     */
    public func endsAtOrBefore(instant: Instant): Bool {
        return this.endInstant.compareTo(instant) <= 0 && !this.isUnboundedEnd()
    }

    /**
     * 判断结束是否严格晚于指定时刻。
     * @param instant 比较时刻
     * @return 晚于返回 true
     */
    public func endsAfter(instant: Instant): Bool {
        return this.endInstant.compareTo(instant) > 0 || this.isUnboundedEnd()
    }

    /**
     * 判断结束是否不早于指定时刻。
     * @param instant 比较时刻
     * @return 不早于返回 true
     */
    public func endsAtOrAfter(instant: Instant): Bool {
        return this.endInstant.compareTo(instant) >= 0
    }

    /**
     * 更换起始时刻，返回新区间。
     * @param start 新起始
     * @return 调整后的区间
     */
    public func withStart(start: Instant): Interval {
        return Interval(start, this.endInstant)
    }

    /**
     * 更换结束时刻，返回新区间。
     * @param end 新结束
     * @return 调整后的区间
     */
    public func withEnd(end: Instant): Interval {
        return Interval(this.startInstant, end)
    }

    /**
     * 将起始时刻加上指定时长，返回新区间。
     * @param amount 时长
     * @return 调整后的区间
     */
    public func plusStart(amount: TimeDuration): Interval {
        return Interval(this.startInstant.plusSeconds(amount.getSeconds()).plusNanos(Int64(amount.getNano())), this.endInstant)
    }

    /**
     * 将结束时刻加上指定时长，返回新区间。
     * @param amount 时长
     * @return 调整后的区间
     */
    public func plusEnd(amount: TimeDuration): Interval {
        return Interval(this.startInstant, this.endInstant.plusSeconds(amount.getSeconds()).plusNanos(Int64(amount.getNano())))
    }

    /**
     * 将起始时刻减去指定时长，返回新区间。
     * @param amount 时长
     * @return 调整后的区间
     */
    public func minusStart(amount: TimeDuration): Interval {
        return Interval(this.startInstant.minusSeconds(amount.getSeconds()).minusNanos(Int64(amount.getNano())), this.endInstant)
    }

    /**
     * 将结束时刻减去指定时长，返回新区间。
     * @param amount 时长
     * @return 调整后的区间
     */
    public func minusEnd(amount: TimeDuration): Interval {
        return Interval(this.startInstant, this.endInstant.minusSeconds(amount.getSeconds()).minusNanos(Int64(amount.getNano())))
    }

    /**
     * 返回区间的时长（结束减起始）。
     * @return 对应的时长
     */
    public func toDuration(): TimeDuration {
        return TimeDuration.ofSeconds(this.endInstant.getEpochSecond() - this.startInstant.getEpochSecond(), Int64(this.endInstant.getNano() - this.startInstant.getNano()))
    }

    /**
     * 判断两区间是否相等（两端点均相同）。
     * @param other 比较区间
     * @return 相等返回 true
     */
    public func equals(other: Interval): Bool {
        return this.startInstant.compareTo(other.startInstant) == 0 && this.endInstant.compareTo(other.endInstant) == 0
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.startInstant.getEpochSecond() * 1000000000 + Int64(this.startInstant.getNano()) + this.endInstant.getEpochSecond() * 1000000000 + Int64(this.endInstant.getNano())
    }

    /**
     * 返回以 {@code /} 分隔两端点的 ISO-8601 文本。
     * @return 区间文本
     */
    public func toString(): String {
        return this.startInstant.toString() + "/" + this.endInstant.toString()
    }
}
