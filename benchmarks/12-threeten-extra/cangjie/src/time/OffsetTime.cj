package threeten4cj.time

/**
 * 带 UTC/GMT 偏移量的时间，例如 {@code 10:15:30+01:00}，不含日期与时区规则。
 *
 * 对应 Java 的 {@code java.time.OffsetTime}，由 [LocalTime] 与 [ZoneOffset] 组合而成。
 * 本类为不可变值类型，实现 [TemporalAccessor] 与 [TemporalAdjuster]。
 */
public class OffsetTime <: ToString & TemporalAccessor & TemporalAdjuster {

    // 本地时间、UTC 偏移
    var otTime: LocalTime
    var otOffset: ZoneOffset

    init(time: LocalTime, offset: ZoneOffset) {
        this.otTime = time
        this.otOffset = offset
    }

    /**
     * 按本地时间与偏移创建。
     * @param time 本地时间
     * @param offset UTC 偏移
     * @return 对应的偏移时间
     */
    public static func of(time: LocalTime, offset: ZoneOffset): OffsetTime {
        return OffsetTime(time, offset)
    }

    /**
     * 返回当前时间（以 UTC 偏移表示）。
     * @return 当前偏移时间
     */
    public static func now(): OffsetTime {
        let zone = ZoneId.systemDefault()
        let ldt = LocalDateTime.now()
        let offset = zone.getRules().getOffset(ldt)
        return OffsetTime(ldt.toLocalTime(), offset)
    }

    /**
     * 返回本地时间部分。
     * @return 本地时间
     */
    public func toLocalTime(): LocalTime {
        return this.otTime
    }

    /**
     * 返回偏移部分。
     * @return 偏移
     */
    public func getOffset(): ZoneOffset {
        return this.otOffset
    }

    /**
     * 返回小时（0-23）。
     * @return 小时
     */
    public func getHour(): Int32 {
        return this.otTime.getHour()
    }

    /**
     * 返回分钟（0-59）。
     * @return 分钟
     */
    public func getMinute(): Int32 {
        return this.otTime.getMinute()
    }

    /**
     * 返回秒（0-59）。
     * @return 秒
     */
    public func getSecond(): Int32 {
        return this.otTime.getSecond()
    }

    /**
     * 在保持本地时间不变的前提下更换偏移。
     * @param offset 新偏移
     * @return 调整后的偏移时间
     */
    public func withOffsetSameLocal(offset: ZoneOffset): OffsetTime {
        return OffsetTime(this.otTime, offset)
    }

    /**
     * 判断是否支持指定字段（本地时间字段或 OFFSET_SECONDS）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return this.otTime.isSupported(field) || field.name() == ChronoField.OFFSET_SECONDS.name()
    }

    /**
     * 返回指定字段的合法范围。
     * @param field 字段
     * @return 字段范围
     */
    public func range(field: TemporalField): ValueRange {
        if (field.name() == ChronoField.OFFSET_SECONDS.name()) {
            return field.range()
        }
        if (this.otTime.isSupported(field)) {
            return this.otTime.range(field)
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 以 Int32 读取指定字段。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        return Int32(this.getLong(field))
    }

    /**
     * 以 Int64 读取指定字段；OFFSET_SECONDS 返回偏移秒数，其余委托给本地时间。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不支持时
     */
    public func getLong(field: TemporalField): Int64 {
        if (field.name() == ChronoField.OFFSET_SECONDS.name()) {
            return Int64(this.otOffset.getTotalSeconds())
        }
        return this.otTime.getLong(field)
    }

    /**
     * 使用指定查询从本偏移时间提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将指定时间对象的时、分、秒调整为本偏移时间对应的值。
     * @param temporal 待调整的时间对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        var t = temporal
        if (t.isSupported(ChronoField.OFFSET_SECONDS)) {
            t = t.withField(ChronoField.OFFSET_SECONDS, Int64(this.otOffset.getTotalSeconds()))
        }
        if (t.isSupported(ChronoField.NANO_OF_DAY)) {
            t = t.withField(ChronoField.NANO_OF_DAY, this.otTime.getLong(ChronoField.NANO_OF_DAY))
        }
        return t
    }

    /**
     * 比较两个偏移时间（比较本地时间）。
     * @param other 比较对象
     * @return 早于返回负，相同返回 0，晚于返回正
     */
    public func compareTo(other: OffsetTime): Int32 {
        let thisLocal = this.otTime.getLong(ChronoField.NANO_OF_DAY)
        let otherLocal = other.otTime.getLong(ChronoField.NANO_OF_DAY)
        let thisEff = thisLocal - Int64(this.otOffset.getTotalSeconds()) * 1000000000
        let otherEff = otherLocal - Int64(other.otOffset.getTotalSeconds()) * 1000000000
        if (thisEff < otherEff) { return -1 }
        if (thisEff > otherEff) { return 1 }
        // 有效时间相同，再按本地时间（纳秒）比较
        if (thisLocal < otherLocal) { return -1 }
        if (thisLocal > otherLocal) { return 1 }
        return 0
    }

    /**
     * 判断两个偏移时间是否相等（本地时间与偏移均相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: OffsetTime): Bool {
        return this.otTime.equals(other.otTime) && this.otOffset.getTotalSeconds() == other.otOffset.getTotalSeconds()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.otTime.hashCode() ^ Int64(this.otOffset.getTotalSeconds())
    }

    /**
     * 返回 ISO-8601 偏移时间字符串，如 {@code 10:15:30+01:00}。
     * @return 偏移时间文本
     */
    public func toString(): String {
        return this.otTime.toString() + this.otOffset.toString()
    }
}
