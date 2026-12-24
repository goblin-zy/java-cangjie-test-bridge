package threeten4cj.time

/**
 * 相对格林尼治/UTC 的时区偏移量，例如 {@code +08:00}、{@code -05:00}，零偏移用 {@code Z} 表示。
 *
 * 对应 Java 的 {@code java.time.ZoneOffset}。本类为不可变值类型，取值范围为 -18:00 到 +18:00；
 * 实现 [TemporalAccessor] 与 [TemporalAdjuster]（可调整时间对象的 OFFSET_SECONDS 字段）。
 */
public class ZoneOffset <: ToString & TemporalAccessor & TemporalAdjuster {

    /** UTC 零偏移常量。 */
    public static let UTC: ZoneOffset = ZoneOffset(0)
    /** 最小偏移（-18:00）。 */
    public static let MIN: ZoneOffset = ZoneOffset(-64800)
    /** 最大偏移（+18:00）。 */
    public static let MAX: ZoneOffset = ZoneOffset(64800)

    // 偏移总秒数
    var totalSeconds: Int32

    init(totalSeconds: Int32) {
        this.totalSeconds = totalSeconds
    }

    /**
     * 按小时创建偏移。
     * @param hours 小时（-18 到 18）
     * @return 对应的偏移
     * @throws DateTimeException 当小时非法时
     */
    public static func ofHours(hours: Int32): ZoneOffset {
        return ZoneOffset.ofHoursMinutesSeconds(hours, 0, 0)
    }

    /**
     * 按小时、分钟创建偏移。
     * @param hours 小时
     * @param minutes 分钟
     * @return 对应的偏移
     * @throws DateTimeException 当参数非法时
     */
    public static func ofHoursMinutes(hours: Int32, minutes: Int32): ZoneOffset {
        return ZoneOffset.ofHoursMinutesSeconds(hours, minutes, 0)
    }

    /**
     * 按小时、分钟、秒创建偏移，校验各部分范围与符号一致性。
     * @param hours 小时（-18 到 18）
     * @param minutes 分钟（-59 到 59）
     * @param seconds 秒（-59 到 59）
     * @return 对应的偏移
     * @throws DateTimeException 当任一参数非法或符号不一致时
     */
    public static func ofHoursMinutesSeconds(hours: Int32, minutes: Int32, seconds: Int32): ZoneOffset {
        if (hours < -18 || hours > 18) {
            throw DateTimeException("Zone offset hours not in valid range: " + hours.toString())
        }
        if (hours == 18 && (minutes != 0 || seconds != 0)) {
            throw DateTimeException("Zone offset too large")
        }
        if (hours == -18 && (minutes != 0 || seconds != 0)) {
            throw DateTimeException("Zone offset too large")
        }
        if (minutes < -59 || minutes > 59) {
            throw DateTimeException("Zone offset minutes not in valid range: " + minutes.toString())
        }
        if (seconds < -59 || seconds > 59) {
            throw DateTimeException("Zone offset seconds not in valid range: " + seconds.toString())
        }
        if ((hours > 0 && minutes < 0) || (hours < 0 && minutes > 0)) {
            throw DateTimeException("Zone offset minutes and hours have different signs")
        }
        if ((hours > 0 && seconds < 0) || (hours < 0 && seconds > 0)) {
            throw DateTimeException("Zone offset seconds and hours have different signs")
        }
        if ((minutes > 0 && seconds < 0) || (minutes < 0 && seconds > 0)) {
            throw DateTimeException("Zone offset seconds and minutes have different signs")
        }
        let totalSeconds = hours * 3600 + minutes * 60 + seconds
        if (totalSeconds < -64800 || totalSeconds > 64800) {
            throw DateTimeException("Zone offset not in valid range: -18:00 to +18:00")
        }
        return ZoneOffset(totalSeconds)
    }

    /**
     * 按偏移总秒数创建。
     * @param totalSeconds 总秒数（-64800 到 64800）
     * @return 对应的偏移
     * @throws DateTimeException 当秒数越界时
     */
    public static func ofTotalSeconds(totalSeconds: Int32): ZoneOffset {
        if (totalSeconds < -64800 || totalSeconds > 64800) {
            throw DateTimeException("Zone offset not in valid range: -18:00 to +18:00")
        }
        return ZoneOffset(totalSeconds)
    }

    /**
     * 将偏移标识字符串（如 {@code Z}、{@code +08:00}、{@code -05:30:15}）解析为偏移。
     * @param offsetId 偏移标识
     * @return 对应的偏移
     * @throws DateTimeException 当格式不合法时
     */
    public static func of(offsetId: String): ZoneOffset {
        if (offsetId == "Z") {
            return UTC
        }
        if (offsetId.size < 2) {
            throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + offsetId)
        }
        let firstChar = offsetId[0]
        var sign: Int32 = 1
        if (firstChar == 43) {
            sign = 1
        } else if (firstChar == 45) {
            sign = -1
        } else {
            throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + offsetId)
        }
        var hours: Int32 = 0
        var minutes: Int32 = 0
        var seconds: Int32 = 0
        let len = offsetId.size
        match (len) {
            case 2 =>
                hours = ZoneOffset.parseNumber(offsetId, 1, 2)
            case 3 =>
                hours = ZoneOffset.parseNumber(offsetId, 1, 3)
            case 5 =>
                hours = ZoneOffset.parseNumber(offsetId, 1, 3)
                minutes = ZoneOffset.parseNumber(offsetId, 3, 5)
            case 6 =>
                if (offsetId[3] != 58) {
                    throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + offsetId)
                }
                hours = ZoneOffset.parseNumber(offsetId, 1, 3)
                minutes = ZoneOffset.parseNumber(offsetId, 4, 6)
            case 7 =>
                hours = ZoneOffset.parseNumber(offsetId, 1, 3)
                minutes = ZoneOffset.parseNumber(offsetId, 3, 5)
                seconds = ZoneOffset.parseNumber(offsetId, 5, 7)
            case 9 =>
                if (offsetId[3] != 58 || offsetId[6] != 58) {
                    throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + offsetId)
                }
                hours = ZoneOffset.parseNumber(offsetId, 1, 3)
                minutes = ZoneOffset.parseNumber(offsetId, 4, 6)
                seconds = ZoneOffset.parseNumber(offsetId, 7, 9)
            case _ =>
                throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + offsetId)
        }
        return ZoneOffset.ofHoursMinutesSeconds(sign * hours, sign * minutes, sign * seconds)
    }

    /**
     * 从字符串的指定区间解析两位数字。
     * @param str 待解析字符串
     * @param start 起始下标（含）
     * @param end 结束下标（不含）
     * @return 解析得到的数值
     * @throws DateTimeException 当区间内含非数字字符时
     */
    static func parseNumber(str: String, start: Int64, end: Int64): Int32 {
        var result: Int32 = 0
        var i = start
        while (i < end) {
            let ch = str[i]
            if (ch < 48 || ch > 57) {
                throw DateTimeException("Invalid ID for ZoneOffset, invalid format: " + str)
            }
            result = result * 10 + (Int32(ch) - 48)
            i = i + 1
        }
        return result
    }

    /**
     * 返回偏移总秒数。
     * @return 总秒数
     */
    public func getTotalSeconds(): Int32 {
        return this.totalSeconds
    }

    /**
     * 返回偏移标识字符串。
     * @return 标识
     */
    public func getId(): String {
        return this.toString()
    }

    /**
     * 比较两个偏移。
     * @param other 比较对象
     * @return 偏移秒数差值
     */
    public func compareTo(other: ZoneOffset): Int64 {
        return Int64(this.totalSeconds) - Int64(other.totalSeconds)
    }

    /**
     * 返回偏移标识字符串，零偏移返回 {@code Z}，否则形如 {@code +08:00}。
     * @return 偏移文本
     */
    public func toString(): String {
        if (this.totalSeconds == 0) {
            return "Z"
        }
        var result = ""
        var totalSecs = this.totalSeconds
        if (totalSecs < 0) {
            result = result + "-"
            totalSecs = -totalSecs
        } else {
            result = result + "+"
        }
        let hours = totalSecs / 3600
        let minutes = (totalSecs % 3600) / 60
        let seconds = totalSecs % 60
        if (hours < 10) { result = result + "0" }
        result = result + hours.toString()
        result = result + ":"
        if (minutes < 10) { result = result + "0" }
        result = result + minutes.toString()
        if (seconds != 0) {
            result = result + ":"
            if (seconds < 10) { result = result + "0" }
            result = result + seconds.toString()
        }
        return result
    }

    /**
     * 判断是否支持指定字段（仅 OFFSET_SECONDS）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let name = field.name()
        return name == ChronoField.OFFSET_SECONDS.name()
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
     * 以 Int64 读取指定字段。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不支持时
     */
    public func getLong(field: TemporalField): Int64 {
        let name = field.name()
        if (name == ChronoField.OFFSET_SECONDS.name()) { return Int64(this.totalSeconds) }
        throw UnsupportedTemporalTypeException("Unsupported field: " + name)
    }

    /**
     * 使用指定查询从本偏移提取结果。
     * @param query 查询
     * @return 查询结果，无结果返回 None
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将指定时间对象的偏移调整为本偏移。
     * @param temporal 待调整的时间对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.OFFSET_SECONDS, Int64(this.totalSeconds))
    }

    /**
     * 判断两个偏移是否相等（总偏移秒数相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: ZoneOffset): Bool {
        return this.totalSeconds == other.totalSeconds
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.totalSeconds)
    }
}
