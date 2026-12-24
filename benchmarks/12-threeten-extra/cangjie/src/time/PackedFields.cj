package threeten4cj.time

/**
 * 打包字段的常量集合，提供把日期/时间压缩为单个整数表示的字段。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.PackedFields}。打包字段将多个分量
 * （年、月、日或时、分、秒）按十进制位合并为一个整数，便于存储与比较。
 */
public class PackedFields {

    /** 打包日期，形如 yyyyMMdd（如 20260927），年份范围 1000-9999。 */
    public static let PACKED_DATE: PackedDateField = PackedDateField()
    /** 打包时分，形如 HHmm（如 0930）。 */
    public static let PACKED_HOUR_MIN: PackedHourMinField = PackedHourMinField()
    /** 打包时间，形如 HHmmss（如 093015）。 */
    public static let PACKED_TIME: PackedTimeField = PackedTimeField()
}

/**
 * 打包日期字段，将日期表示为 yyyyMMdd 形式的整数。
 *
 * 以 [ChronoUnit.DAYS] 为基本单位、[ChronoUnit.FOREVER] 为范围单位，取值范围 10000101-99991231；
 * 底层通过 [ChronoField.EPOCH_DAY] 与日期互转。
 */
public class PackedDateField <: ToString & TemporalField {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "PackedDate"
    }

    /**
     * 返回字段名。
     * @return 名称
     */
    public func name(): String { return "PackedDate" }

    /**
     * 返回基本单位（天）。
     * @return 单位
     */
    public func getBaseUnit(): TemporalUnit { return ChronoUnit.DAYS }

    /**
     * 返回范围单位（无固定范围）。
     * @return 单位
     */
    public func getRangeUnit(): TemporalUnit { return ChronoUnit.FOREVER }

    /**
     * 返回取值范围。
     * @return 范围
     */
    public func range(): ValueRange { return ValueRange.of(10000101, 99991231) }

    /**
     * 判断目标对象是否支持本字段（以是否支持历元日为准）。
     * @param temporal 时间访问对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(ChronoField.EPOCH_DAY)
    }

    /**
     * 从时间对象读取打包日期。
     * @param temporal 时间访问对象
     * @return yyyyMMdd 整数
     * @throws DateTimeException 当年份超出 1000-9999 时
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        let epochDay = Int64(temporal.get(ChronoField.EPOCH_DAY))
        let date = LocalDate.ofEpochDay(epochDay)
        let year = date.getYear()
        if (year < 1000 || year > 9999) {
            throw DateTimeException("Unable to obtain PackedDate from LocalDate: " + date.toString())
        }
        let moy = date.getMonthValue()
        let dom = date.getDayOfMonth()
        return Int64(year) * 10000 + Int64(moy) * 100 + Int64(dom)
    }

    /**
     * 将打包日期写回时间对象。
     * @param temporal 待调整对象
     * @param newValue yyyyMMdd 整数
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        this.range().checkValidValue(newValue, this)
        let year = Int32(newValue / 10000)
        let moy = Int32((newValue % 10000) / 100)
        let dom = Int32(newValue % 100)
        let date = LocalDate.of(year, moy, dom)
        return temporal.withField(ChronoField.EPOCH_DAY, date.toEpochDay())
    }
}

/**
 * 打包时分字段，将时与分表示为 HHmm 形式的整数。
 *
 * 以 [ChronoUnit.MINUTES] 为基本单位、[ChronoUnit.DAYS] 为范围单位，取值范围 0-2359；
 * 底层通过 [ChronoField.MINUTE_OF_DAY] 互转。
 */
public class PackedHourMinField <: ToString & TemporalField {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "PackedHourMin"
    }

    /**
     * 返回字段名。
     * @return 名称
     */
    public func name(): String { return "PackedHourMin" }

    /**
     * 返回基本单位（分钟）。
     * @return 单位
     */
    public func getBaseUnit(): TemporalUnit { return ChronoUnit.MINUTES }

    /**
     * 返回范围单位（天）。
     * @return 单位
     */
    public func getRangeUnit(): TemporalUnit { return ChronoUnit.DAYS }

    /**
     * 返回取值范围。
     * @return 范围
     */
    public func range(): ValueRange { return ValueRange.of(0, 2359) }

    /**
     * 判断目标对象是否支持本字段。
     * @param temporal 时间访问对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(ChronoField.MINUTE_OF_DAY)
    }

    /**
     * 从时间对象读取打包时分。
     * @param temporal 时间访问对象
     * @return HHmm 整数
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        let mod = Int64(temporal.get(ChronoField.MINUTE_OF_DAY))
        let hour = mod / 60
        let min = mod % 60
        return hour * 100 + min
    }

    /**
     * 将打包时分写回时间对象。
     * @param temporal 待调整对象
     * @param newValue HHmm 整数
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        this.range().checkValidValue(newValue, this)
        let hour = newValue / 100
        let min = newValue % 100
        var result = temporal.withField(ChronoField.HOUR_OF_DAY, hour)
        result = result.withField(ChronoField.MINUTE_OF_HOUR, min)
        return result
    }
}

/**
 * 打包时间字段，将时、分、秒表示为 HHmmss 形式的整数。
 *
 * 以 [ChronoUnit.SECONDS] 为基本单位、[ChronoUnit.DAYS] 为范围单位，取值范围 0-235959；
 * 底层通过 [ChronoField.SECOND_OF_DAY] 互转。
 */
public class PackedTimeField <: ToString & TemporalField {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "PackedTime"
    }

    /**
     * 返回字段名。
     * @return 名称
     */
    public func name(): String { return "PackedTime" }

    /**
     * 返回基本单位（秒）。
     * @return 单位
     */
    public func getBaseUnit(): TemporalUnit { return ChronoUnit.SECONDS }

    /**
     * 返回范围单位（天）。
     * @return 单位
     */
    public func getRangeUnit(): TemporalUnit { return ChronoUnit.DAYS }

    /**
     * 返回取值范围。
     * @return 范围
     */
    public func range(): ValueRange { return ValueRange.of(0, 235959) }

    /**
     * 判断目标对象是否支持本字段。
     * @param temporal 时间访问对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(ChronoField.SECOND_OF_DAY)
    }

    /**
     * 从时间对象读取打包时间。
     * @param temporal 时间访问对象
     * @return HHmmss 整数
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        let sod = Int64(temporal.get(ChronoField.SECOND_OF_DAY))
        let hour = sod / 3600
        let min = (sod / 60) % 60
        let sec = sod % 60
        return hour * 10000 + min * 100 + sec
    }

    /**
     * 将打包时间写回时间对象。
     * @param temporal 待调整对象
     * @param newValue HHmmss 整数
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        this.range().checkValidValue(newValue, this)
        let hour = newValue / 10000
        let min = (newValue % 10000) / 100
        let sec = newValue % 100
        let sod = 3600 * hour + 60 * min + sec
        return temporal.withField(ChronoField.SECOND_OF_DAY, sod)
    }
}
