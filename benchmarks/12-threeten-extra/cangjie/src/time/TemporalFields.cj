package threeten4cj.time

/**
 * 半年相关字段与单位的常量集合。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.TemporalFields}，提供半年内日期、
 * 年中半年两个扩展字段以及"半年"单位。
 */
public class TemporalFields {

    /** 半年内第几天（H1 为 1-181/182，H2 为 1-184）。 */
    public static let DAY_OF_HALF: DayOfHalfField = DayOfHalfField()
    /** 年中第几个半年（1-2）。 */
    public static let HALF_OF_YEAR: HalfOfYearField = HalfOfYearField()
    /** 半年单位（等于 6 个月）。 */
    public static let HALF_YEARS: HalfUnit = HalfUnit()
}

/**
 * 半年内日期字段。
 *
 * 以 [ChronoUnit.DAYS] 为基本单位、[TemporalFields.HALF_YEARS] 为范围单位，取值范围约
 * 1-184（随闰年与上下半年变化）；上半年直接取年内日期，下半年减去上半年天数。
 */
public class DayOfHalfField <: ToString & TemporalField {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "DayOfHalf"
    }

    /**
     * 返回字段名。
     * @return 名称
     */
    public func name(): String { return "DayOfHalf" }

    /**
     * 返回基本单位（天）。
     * @return 单位
     */
    public func getBaseUnit(): TemporalUnit { return ChronoUnit.DAYS }

    /**
     * 返回范围单位（半年）。
     * @return 单位
     */
    public func getRangeUnit(): TemporalUnit { return TemporalFields.HALF_YEARS }

    /**
     * 返回取值范围。
     * @return 范围
     */
    public func range(): ValueRange { return ValueRange.of(1, 181, 184) }

    /**
     * 判断目标对象是否支持本字段（需同时支持年内日期、月份与年份）。
     * @param temporal 时间访问对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(ChronoField.DAY_OF_YEAR) &&
               temporal.isSupported(ChronoField.MONTH_OF_YEAR) &&
               temporal.isSupported(ChronoField.YEAR)
    }

    /**
     * 从时间对象读取半年内日期。
     * @param temporal 时间访问对象
     * @return 半年内第几天
     * @throws UnsupportedTemporalTypeException 当所需字段不受支持时
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        if (!this.isSupportedBy(temporal)) {
            throw UnsupportedTemporalTypeException("Unsupported field: DayOfHalf")
        }
        let doy = Int64(temporal.get(ChronoField.DAY_OF_YEAR))
        let moy = Int64(temporal.get(ChronoField.MONTH_OF_YEAR))
        let year = temporal.get(ChronoField.YEAR)
        // 上半年：年内日期即半年内日期；下半年：减去上半年天数（闰年 182、平年 181）
        if (moy <= 6) {
            return doy
        }
        let leap = LocalDate.isLeapYear(year)
        return doy - 181 - (if (leap) { 1 } else { 0 })
    }

    /**
     * 将半年内日期写回时间对象。
     * @param temporal 待调整对象
     * @param newValue 半年内第几天
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        this.range().checkValidValue(newValue, this)
        let curValue = this.getFrom(temporal)
        let currentDoy = Int64(temporal.get(ChronoField.DAY_OF_YEAR))
        return temporal.withField(ChronoField.DAY_OF_YEAR, currentDoy + (newValue - curValue))
    }
}

/**
 * 年中半年字段，取值 1（上半年）或 2（下半年）。
 *
 * 以 [TemporalFields.HALF_YEARS] 为基本单位、[ChronoUnit.YEARS] 为范围单位；按月份是否
 * 不晚于 6 月判断。
 */
public class HalfOfYearField <: ToString & TemporalField {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "HalfOfYear"
    }

    /**
     * 返回字段名。
     * @return 名称
     */
    public func name(): String { return "HalfOfYear" }

    /**
     * 返回基本单位（半年）。
     * @return 单位
     */
    public func getBaseUnit(): TemporalUnit { return TemporalFields.HALF_YEARS }

    /**
     * 返回范围单位（年）。
     * @return 单位
     */
    public func getRangeUnit(): TemporalUnit { return ChronoUnit.YEARS }

    /**
     * 返回取值范围。
     * @return 范围
     */
    public func range(): ValueRange { return ValueRange.of(1, 2) }

    /**
     * 判断目标对象是否支持本字段（以是否支持月份为准）。
     * @param temporal 时间访问对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: TemporalAccessor): Bool {
        return temporal.isSupported(ChronoField.MONTH_OF_YEAR)
    }

    /**
     * 从时间对象读取年中半年。
     * @param temporal 时间访问对象
     * @return 1 或 2
     * @throws UnsupportedTemporalTypeException 当月份字段不受支持时
     */
    public func getFrom(temporal: TemporalAccessor): Int64 {
        if (!this.isSupportedBy(temporal)) {
            throw UnsupportedTemporalTypeException("Unsupported field: HalfOfYear")
        }
        let moy = Int64(temporal.get(ChronoField.MONTH_OF_YEAR))
        return if (moy <= 6) { 1 } else { 2 }
    }

    /**
     * 将年中半年写回时间对象（相差一个半年即移动 6 个月）。
     * @param temporal 待调整对象
     * @param newValue 1 或 2
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal, newValue: Int64): Temporal {
        this.range().checkValidValue(newValue, this)
        let curValue = this.getFrom(temporal)
        if (newValue == curValue) {
            return temporal
        }
        let delta = newValue - curValue
        return temporal.plusUnit(delta * 6, ChronoUnit.MONTHS)
    }
}

/**
 * 半年单位，一个半年等于 6 个月。
 *
 * 基于日期的估算单位，时长按回归年的一半估算。
 */
public class HalfUnit <: ToString & TemporalUnit {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "HalfYears"
    }

    /**
     * 返回单位名。
     * @return 名称
     */
    public func name(): String { return "HalfYears" }

    /**
     * 返回估算时长，为回归年时长的一半。
     * @return 时长（[TimeDuration]）
     */
    public func getDuration(): TimeDuration { return TimeDuration.ofSeconds(31556952 / 2) }

    /**
     * 时长为估算值。
     * @return 恒为 true
     */
    public func isDurationEstimated(): Bool { return true }

    /**
     * 属于基于日期的单位。
     * @return 恒为 true
     */
    public func isDateBased(): Bool { return true }

    /**
     * 不属于基于时间的单位。
     * @return 恒为 false
     */
    public func isTimeBased(): Bool { return false }

    /**
     * 判断目标对象是否支持本单位（以是否支持月份为准）。
     * @param temporal 时间对象
     * @return 支持返回 true
     */
    public func isSupportedBy(temporal: Temporal): Bool {
        return temporal.isSupported(ChronoField.MONTH_OF_YEAR)
    }

    /**
     * 将指定数量的半年加到时间对象（一个半年为 6 个月）。
     * @param temporal 待调整对象
     * @param amount 半年数
     * @return 调整后的时间对象
     */
    public func addTo(temporal: Temporal, amount: Int64): Temporal {
        return temporal.plusUnit(amount * 6, ChronoUnit.MONTHS)
    }

    /**
     * 计算两个时间对象之间相差的半年数。
     * @param temporal1 起点
     * @param temporal2 终点
     * @return 半年数
     */
    public func between(temporal1: Temporal, temporal2: Temporal): Int64 {
        let pm1 = temporal1.getLong(ChronoField.PROLEPTIC_MONTH)
        let pm2 = temporal2.getLong(ChronoField.PROLEPTIC_MONTH)
        return (pm2 - pm1) / 6
    }
}
