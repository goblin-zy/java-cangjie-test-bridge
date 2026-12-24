package threeten4cj.time


/**
 * 表示一天中的上午（AM）或下午（PM）。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.AmPm}。仓颉无原生枚举，本类以
 * class 加静态常量模拟类型安全枚举，取值为 0（AM）或 1（PM）。实现 [TemporalAccessor]、
 * [TemporalAdjuster]，可读写 [ChronoField.AMPM_OF_DAY] 字段，并提供按小时换算等操作。
 */
public class AmPm <: ToString & TemporalAccessor & TemporalAdjuster {

    /** 上午（0-11 时）。 */
    public static let AM: AmPm = AmPm("AM", 0)
    /** 下午（12-23 时）。 */
    public static let PM: AmPm = AmPm("PM", 1)

    /** 全部取值，按数值顺序排列。 */
    public static let VALUES: Array<AmPm> = [AM, PM]

    // 名称与数值
    var amPmName: String
    var amPmValue: Int32

    init(name: String, value: Int32) {
        this.amPmName = name
        this.amPmValue = value
    }

    /**
     * 返回数值（AM 为 0、PM 为 1）。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.amPmValue
    }

    /**
     * 判断是否为上午。
     * @return 上午返回 true
     */
    public func isAm(): Bool {
        return this.amPmValue == 0
    }

    /**
     * 判断是否为下午。
     * @return 下午返回 true
     */
    public func isPm(): Bool {
        return this.amPmValue == 1
    }

    /**
     * 返回该半天起始的小时（AM 为 0、PM 为 12）。
     * @return 起始小时
     */
    public func startOfDay(): Int32 {
        return this.amPmValue * 12
    }

    /**
     * 判断是否支持指定字段（仅半天 AM_PM_OF_DAY）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        return field.name() == ChronoField.AMPM_OF_DAY.name()
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 取值范围
     */
    public func range(field: TemporalField): ValueRange {
        return field.range()
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func get(field: TemporalField): Int32 {
        if (field.name() == ChronoField.AMPM_OF_DAY.name()) {
            return this.amPmValue
        }
        throw UnsupportedTemporalTypeException("Unsupported field: " + field.name())
    }

    /**
     * 返回指定字段的 64 位整数值。
     * @param field 字段
     * @return 字段值
     */
    public func getLong(field: TemporalField): Int64 {
        return Int64(this.get(field))
    }

    /**
     * 按指定查询对象查询。
     * @param query 查询对象
     * @return 查询结果
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    /**
     * 将目标时间对象的半天字段调整为本对象的值。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        return temporal.withField(ChronoField.AMPM_OF_DAY, Int64(this.amPmValue))
    }

    /**
     * 比较两个半天。
     * @param other 比较对象
     * @return 数值差值
     */
    public func compareTo(other: AmPm): Int32 {
        return this.amPmValue - other.amPmValue
    }

    /**
     * 判断两个半天是否相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: AmPm): Bool {
        return this.amPmValue == other.amPmValue
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.amPmValue)
    }

    /**
     * 返回名称文本（AM/PM）。
     * @return 名称
     */
    public func toString(): String {
        return this.amPmName
    }

    /**
     * 按数值（0-1）返回对应常量。
     * @param amPm 数值
     * @return 对应的半天
     * @throws DateTimeException 当数值越界时
     */
    public static func of(amPm: Int32): AmPm {
        if (amPm < 0 || amPm > 1) {
            throw DateTimeException("Invalid value for AmPm: " + amPm.toString())
        }
        return VALUES[Int64(amPm)]
    }

    /**
     * 按天内小时（0-23）判断上午或下午。
     * @param hourOfDay 小时
     * @return 对应的半天
     * @throws DateTimeException 当小时越界时
     */
    public static func ofHour(hourOfDay: Int32): AmPm {
        if (hourOfDay < 0 || hourOfDay > 23) {
            throw DateTimeException("Invalid value for HourOfDay (valid 0 - 23): " + hourOfDay.toString())
        }
        return if (hourOfDay < 12) { AmPm.AM } else { AmPm.PM }
    }

    /**
     * 从时间访问对象读取半天字段构造。
     * @param temporal 时间访问对象
     * @return 对应的半天
     */
    public static func from(temporal: TemporalAccessor): AmPm {
        let same = temporal as AmPm
        match (same) {
            case Some(x) => return x
            case None => ()
        }
        return AmPm.of(Int32(temporal.getLong(ChronoField.AMPM_OF_DAY)))
    }

    /**
     * 返回显示名称。
     * @return 名称
     */
    public func getDisplayName(): String {
        return this.amPmName
    }
}
