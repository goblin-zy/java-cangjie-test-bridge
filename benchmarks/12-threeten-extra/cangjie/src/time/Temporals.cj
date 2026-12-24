package threeten4cj.time

import std.math.ceil



/**
 * 时间框架的通用工具类，提供工作日调整器、单位换算、时长与小数秒互转等静态方法。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.Temporals}。
 */
public class Temporals {

    /**
     * 返回将日期调整为下一个工作日的调整器（跳过周六、周日）。
     * @return 调整器
     */
    public static func nextWorkingDay(): TemporalAdjuster {
        return NextWorkingDayAdjuster()
    }

    /**
     * 返回将日期调整为上一个工作日的调整器。
     * @return 调整器
     */
    public static func previousWorkingDay(): TemporalAdjuster {
        return PreviousWorkingDayAdjuster()
    }

    /**
     * 返回将日期调整为下一个工作日、若当天已是工作日则保持不变的调整器。
     * @return 调整器
     */
    public static func nextOrSameWorkingDay(): TemporalAdjuster {
        return NextOrSameWorkingDayAdjuster()
    }

    /**
     * 返回将日期调整为上一个工作日、若当天已是工作日则保持不变的调整器。
     * @return 调整器
     */
    public static func previousOrSameWorkingDay(): TemporalAdjuster {
        return PreviousOrSameWorkingDayAdjuster()
    }

    /**
     * {@link #nextOrSameWorkingDay} 的别名。
     * @return 调整器
     */
    public static func nextWorkingDayOrSame(): TemporalAdjuster {
        return NextOrSameWorkingDayAdjuster()
    }

    /**
     * {@link #previousOrSameWorkingDay} 的别名。
     * @return 调整器
     */
    public static func previousWorkingDayOrSame(): TemporalAdjuster {
        return PreviousOrSameWorkingDayAdjuster()
    }

    /**
     * 在两个时间单位之间换算数量，返回 [换算后整数量, 余量]。
     *
     * 仅支持时长成整数倍关系的单位；同单位直接返回原数量。
     * @param amount 原始数量
     * @param fromUnit 原单位
     * @param toUnit 目标单位
     * @return 长度为 2 的数组：[整数量, 余量]
     * @throws DateTimeException 当单位不受支持或两者时长不成整数倍时
     */
    public static func convertAmount(amount: Int64, fromUnit: TemporalUnit, toUnit: TemporalUnit): Array<Int64> {
        if (fromUnit.name() == toUnit.name()) {
            return [amount, 0]
        }
        let fo = fromUnit as ChronoUnit
        let toOpt = toUnit as ChronoUnit
        let f = match (fo) {
            case Some(x) => x
            case None => throw DateTimeException("Unsupported unit: " + fromUnit.name())
        }
        let t2 = match (toOpt) {
            case Some(x) => x
            case None => throw DateTimeException("Unsupported unit: " + toUnit.name())
        }
        let fd = f.getDuration().toNanos()
        let td = t2.getDuration().toNanos()
        // 原单位更大：换算后数量放大
        if (fd >= td && fd % td == 0) {
            let mult = fd / td
            return [amount * mult, 0]
        }
        // 目标单位更大：换算后数量缩小，附带余量
        if (td > fd && td % fd == 0) {
            let mult = td / fd
            return [amount / mult, amount % mult]
        }
        throw DateTimeException("Amount could not be converted between units: " + f.name() + " and " + t2.name())
    }

    /**
     * 将时长转换为以秒为单位的浮点数。
     * @param duration 时长
     * @return 秒数（含小数）
     */
    public static func durationToDoubleSeconds(duration: TimeDuration): Float64 {
        return Float64(duration.getSeconds()) + Float64(duration.getNano()) / 1000000000.0
    }

    /**
     * 将以秒为单位的浮点数转换为时长（四舍五入到纳秒）。
     * @param seconds 秒数
     * @return 时长
     */
    public static func durationFromDoubleSeconds(seconds: Float64): TimeDuration {
        return Temporals.saturatedSeconds(seconds)
    }

    // 秒浮点转时长：纳秒向远离零方向取整，超出范围则钳到最大/最小，不抛异常
    static func saturatedSeconds(seconds: Float64): TimeDuration {
        let maxSecD = 9223372036854775807.999999999
        if (seconds >= maxSecD) {
            return TimeDuration.ofSeconds(9223372036854775807, 999999999)
        }
        if (seconds <= -9223372036854775808.0) {
            return TimeDuration.ofSeconds(-9223372036854775808, 0)
        }
        if (seconds > 9223372036854775807.0) {
            let frac = seconds - 9223372036854775807.0
            let nanoI = Temporals.roundAwayNano(frac * 1000000000.0)
            return TimeDuration.ofSeconds(9223372036854775807, nanoI)
        }
        let whole = Int64(seconds)
        let frac = seconds - Float64(whole)
        let nanoI = Temporals.roundAwayNano(frac * 1000000000.0)
        return TimeDuration.create(whole, nanoI)
    }

    // 纳秒浮点（|x| <= 1e9）向远离零方向取整
    static func roundAwayNano(x: Float64): Int64 {
        if (x >= 0.0) {
            let t = Int64(x)
            if (Float64(t) < x) { return t + 1 }
            return t
        } else {
            let t = Int64(x)
            if (Float64(t) > x) { return t - 1 }
            return t
        }
    }

    /**
     * 将时长乘以一个浮点数系数（四舍五入到纳秒）。
     * @param duration 时长
     * @param multiplicand 系数
     * @return 相乘后的时长
     */
    public static func multiply(duration: TimeDuration, multiplicand: Float64): TimeDuration {
        if (multiplicand == 0.0 || duration.isZero()) {
            return TimeDuration.ZERO
        }
        if (multiplicand == 1.0) {
            return duration
        }
        let secs = duration.getSeconds()
        let nano = Int64(duration.getNano())
        let totalSeconds = Float64(secs) * multiplicand + Float64(nano) * multiplicand / 1000000000.0
        return Temporals.saturatedSeconds(totalSeconds)
    }

    /**
     * 返回字段比较器。
     * @return 比较器
     */
    public static func fieldComparator(): FieldComparator {
        return FieldComparator.INSTANCE
    }

    /**
     * 返回单位比较器。
     * @return 比较器
     */
    public static func unitComparator(): UnitComparator {
        return UnitComparator.INSTANCE
    }

    /**
     * 依次尝试用多个格式化器解析文本，返回第一个能解析并满足查询的结果。
     * @param text 待解析文本
     * @param query 查询对象
     * @param formatters 候选格式化器
     * @return 解析结果
     * @throws DateTimeParseException 当没有格式化器或全部解析失败时
     */
    public static func parseFirstMatching(text: String, query: TemporalQuery,
        formatters: Array<DateTimeFormatter>): Any {
        if (formatters.size == 0) {
            throw DateTimeParseException("No formatters specified", text, 0)
        }
        var i: Int64 = 0
        while (i < formatters.size) {
            try {
                let parsed = formatters[i].parse(text)
                let r = parsed.query(query)
                match (r) {
                    case Some(v) => return v
                    case None => ()
                }
            } catch (e: Exception) {
            }
            i++
        }
        throw DateTimeParseException("Unable to parse text with any formatter", text, 0)
    }

    // 说明：仓颉无 BigDecimal，小数秒以 Float64 表示。
    /**
     * 将时长转换为以秒为单位的小数（秒与纳秒相加）。
     * @param duration 时长
     * @return 小数秒
     */
    public static func durationToBigDecimalSeconds(duration: TimeDuration): Float64 {
        return Float64(duration.getSeconds()) + Float64(duration.getNano()) / 1000000000.0
    }

    /**
     * 将小数秒转换为时长，超出范围时钳制到最小/最大时长。
     * @param seconds 小数秒
     * @return 时长
     */
    public static func durationFromBigDecimalSeconds(seconds: Float64): TimeDuration {
        let maxNanos = 9223372036854775000.0
        let neg = seconds < 0.0
        let absS = if (neg) { -seconds } else { seconds }
        let absNanos = ceil(absS * 1000000000.0)
        // 超出纳秒表示范围时钳制到 TimeDuration 的最小/最大值
        if (absNanos >= maxNanos) {
            if (neg) {
                return TimeDuration.ofSeconds(Int64.Min, 0)
            }
            return TimeDuration.ofSeconds(Int64.Max, 999999999)
        }
        let totalNanos: Int64 = if (neg) { -Int64(absNanos) } else { Int64(absNanos) }
        let sec = floorDiv(totalNanos, 1000000000)
        let nano = floorMod(totalNanos, 1000000000)
        return TimeDuration.ofSeconds(sec, nano)
    }
}

/**
 * 时间字段比较器，依次按基本单位时长、范围单位时长、名称比较。
 */
public class FieldComparator {
    /** 单例。 */
    public static let INSTANCE: FieldComparator = FieldComparator()

    init() {}

    /**
     * 比较两个字段。
     * @param f1 字段一
     * @param f2 字段二
     * @return 负数、0、正数分别表示前者小于、等于、大于后者
     */
    public func compare(f1: TemporalField, f2: TemporalField): Int64 {
        if (f1.name() == f2.name()) {
            return 0
        }
        let b1 = f1.getBaseUnit().getDuration()
        let b2 = f2.getBaseUnit().getDuration()
        let bc = b1.compareTo(b2)
        if (bc != 0) {
            return bc
        }
        let r1 = f1.getRangeUnit().getDuration()
        let r2 = f2.getRangeUnit().getDuration()
        let rc = r1.compareTo(r2)
        if (rc != 0) {
            return rc
        }
        let n1 = f1.name()
        let n2 = f2.name()
        if (n1 < n2) {
            return -1
        }
        if (n1 > n2) {
            return 1
        }
        return 0
    }
}

/**
 * 时间单位比较器，依次按时长、名称比较。
 */
public class UnitComparator {
    /** 单例。 */
    public static let INSTANCE: UnitComparator = UnitComparator()

    init() {}

    /**
     * 比较两个单位。
     * @param u1 单位一
     * @param u2 单位二
     * @return 负数、0、正数分别表示前者小于、等于、大于后者
     */
    public func compare(u1: TemporalUnit, u2: TemporalUnit): Int64 {
        if (u1.name() == u2.name()) {
            return 0
        }
        let d1 = u1.getDuration()
        let d2 = u2.getDuration()
        let dc = d1.compareTo(d2)
        if (dc != 0) {
            return dc
        }
        let n1 = u1.name()
        let n2 = u2.name()
        if (n1 < n2) {
            return -1
        }
        if (n1 > n2) {
            return 1
        }
        return 0
    }
}

/**
 * 下一个工作日调整器：周五加 3 天、周六加 2 天、其余加 1 天。
 */
public class NextWorkingDayAdjuster <: TemporalAdjuster {
    /**
     * 调整为下一个工作日。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        let dow = temporal.get(ChronoField.DAY_OF_WEEK)
        if (dow == 5) {
            return temporal.plusUnit(3, ChronoUnit.DAYS)
        } else if (dow == 6) {
            return temporal.plusUnit(2, ChronoUnit.DAYS)
        } else {
            return temporal.plusUnit(1, ChronoUnit.DAYS)
        }
    }
}

/**
 * 上一个工作日调整器：周一减 3 天、周日减 2 天、其余减 1 天。
 */
public class PreviousWorkingDayAdjuster <: TemporalAdjuster {
    /**
     * 调整为上一个工作日。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        let dow = temporal.get(ChronoField.DAY_OF_WEEK)
        if (dow == 1) {
            return temporal.minusUnit(3, ChronoUnit.DAYS)
        } else if (dow == 7) {
            return temporal.minusUnit(2, ChronoUnit.DAYS)
        } else {
            return temporal.minusUnit(1, ChronoUnit.DAYS)
        }
    }
}

/**
 * 下一个或当天工作日调整器：周六加 2 天、周日加 1 天、工作日保持不变。
 */
public class NextOrSameWorkingDayAdjuster <: TemporalAdjuster {
    /**
     * 调整为下一个工作日或保持当天。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        let dow = temporal.get(ChronoField.DAY_OF_WEEK)
        if (dow == 6) {
            return temporal.plusUnit(2, ChronoUnit.DAYS)
        } else if (dow == 7) {
            return temporal.plusUnit(1, ChronoUnit.DAYS)
        } else {
            return temporal
        }
    }
}

/**
 * 上一个或当天工作日调整器：周六减 1 天、周日减 2 天、工作日保持不变。
 */
public class PreviousOrSameWorkingDayAdjuster <: TemporalAdjuster {
    /**
     * 调整为上一个工作日或保持当天。
     * @param temporal 待调整对象
     * @return 调整后的时间对象
     */
    public func adjustInto(temporal: Temporal): Temporal {
        let dow = temporal.get(ChronoField.DAY_OF_WEEK)
        if (dow == 6) {
            return temporal.minusUnit(1, ChronoUnit.DAYS)
        } else if (dow == 7) {
            return temporal.minusUnit(2, ChronoUnit.DAYS)
        } else {
            return temporal
        }
    }
}
