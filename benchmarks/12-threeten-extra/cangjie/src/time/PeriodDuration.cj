package threeten4cj.time

/**
 * 由基于日期的 [Period] 与基于时间的 [TimeDuration] 组合而成的时间量。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.PeriodDuration}。本类为不可变值类型，
 * 实现 [TemporalAmount]：年、月、日部分由 [Period] 表达，秒、纳秒部分由 [TimeDuration] 表达，
 * 两部分各自独立运算。提供算术、比较、归一化、解析以及在时间对象上整体加减等操作。
 */
public class PeriodDuration <: ToString & TemporalAmount {

    // 基于日期的部分
    var period: Period
    // 基于时间的部分
    var duration: TimeDuration

    /**
     * 零组合时间量（日期部分与时长部分均为零）。
     */
    public static let ZERO: PeriodDuration = PeriodDuration(Period.ZERO, TimeDuration.ZERO)

    init(period: Period, duration: TimeDuration) {
        this.period = period
        this.duration = duration
    }

    /**
     * 按日期量与时长创建。
     * @param period 日期量
     * @param duration 时长
     * @return 对应的组合时间量
     */
    public static func of(period: Period, duration: TimeDuration): PeriodDuration {
        return PeriodDuration(period, duration)
    }

    /**
     * 仅由日期量创建（时长为零）。
     * @param period 日期量
     * @return 对应的组合时间量
     */
    public static func of(period: Period): PeriodDuration {
        return PeriodDuration(period, TimeDuration.ZERO)
    }

    /**
     * 仅由时长创建（日期量为零）。
     * @param duration 时长
     * @return 对应的组合时间量
     */
    public static func of(duration: TimeDuration): PeriodDuration {
        return PeriodDuration(Period.ZERO, duration)
    }

    /**
     * 返回日期量部分。
     * @return 日期量
     */
    public func getPeriod(): Period {
        return this.period
    }

    /**
     * 返回时长部分。
     * @return 时长
     */
    public func getDuration(): TimeDuration {
        return this.duration
    }

    /**
     * 判断两部分是否均为零。
     * @return 为零返回 true
     */
    public func isZero(): Bool {
        return this.period.isZero() && this.duration.isZero()
    }

    /**
     * 判断任一部分是否为负。
     * @return 为负返回 true
     */
    public func isNegative(): Bool {
        return this.period.isNegative() || this.duration.isNegative()
    }

    /**
     * 更换日期量部分，返回新对象。
     * @param period 新日期量
     * @return 调整后的组合时间量
     */
    public func withPeriod(period: Period): PeriodDuration {
        return PeriodDuration(period, this.duration)
    }

    /**
     * 更换时长部分，返回新对象。
     * @param duration 新时长
     * @return 调整后的组合时间量
     */
    public func withDuration(duration: TimeDuration): PeriodDuration {
        return PeriodDuration(this.period, duration)
    }

    /**
     * 返回与另一组合时间量相加后的结果（两部分分别相加）。
     * @param other 要加的组合时间量
     * @return 相加后的组合时间量
     */
    public func plus(other: PeriodDuration): PeriodDuration {
        return PeriodDuration(this.period.plus(other.period), this.duration.plus(other.duration))
    }

    /**
     * 返回日期量加上指定值后的结果。
     * @param periodToAdd 要加的日期量
     * @return 调整后的组合时间量
     */
    public func plusPeriod(periodToAdd: Period): PeriodDuration {
        return PeriodDuration(this.period.plus(periodToAdd), this.duration)
    }

    /**
     * 返回时长加上指定值后的结果。
     * @param durationToAdd 要加的时长
     * @return 调整后的组合时间量
     */
    public func plusDuration(durationToAdd: TimeDuration): PeriodDuration {
        return PeriodDuration(this.period, this.duration.plus(durationToAdd))
    }

    /**
     * 返回与另一组合时间量相减后的结果（两部分分别相减）。
     * @param other 要减的组合时间量
     * @return 相减后的组合时间量
     */
    public func minus(other: PeriodDuration): PeriodDuration {
        return PeriodDuration(this.period.minus(other.period), this.duration.minus(other.duration))
    }

    /**
     * 返回日期量减去指定值后的结果。
     * @param periodToSubtract 要减的日期量
     * @return 调整后的组合时间量
     */
    public func minusPeriod(periodToSubtract: Period): PeriodDuration {
        return PeriodDuration(this.period.minus(periodToSubtract), this.duration)
    }

    /**
     * 返回时长减去指定值后的结果。
     * @param durationToSubtract 要减的时长
     * @return 调整后的组合时间量
     */
    public func minusDuration(durationToSubtract: TimeDuration): PeriodDuration {
        return PeriodDuration(this.period, this.duration.minus(durationToSubtract))
    }

    /**
     * 返回两部分分别乘以标量后的结果。
     * @param scalar 乘数，可为负
     * @return 缩放后的组合时间量
     */
    public func multipliedBy(scalar: Int32): PeriodDuration {
        return PeriodDuration(this.period.multipliedBy(scalar), this.duration.multipliedBy(Int64(scalar)))
    }

    /**
     * 返回两部分分别取反后的结果。
     * @return 取反后的组合时间量
     */
    public func negated(): PeriodDuration {
        return PeriodDuration(this.period.negated(), this.duration.negated())
    }

    /**
     * 返回日期量按年、月归一化后的结果。
     * @return 归一化后的组合时间量
     */
    public func normalized(): PeriodDuration {
        return PeriodDuration(this.period.normalized(), this.duration)
    }

    /**
     * 返回定义本时间量的单位（年、月、日、秒、纳秒）。
     * @return 单位列表
     */
    public func getUnits(): Array<TemporalUnit> {
        return [ChronoUnit.YEARS, ChronoUnit.MONTHS, ChronoUnit.DAYS, ChronoUnit.SECONDS, ChronoUnit.NANOS]
    }

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 单位
     * @return 数值
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func get(unit: TemporalUnit): Int64 {
        let name = unit.name()
        if (name == ChronoUnit.YEARS.name()) { return Int64(this.period.getYears()) }
        if (name == ChronoUnit.MONTHS.name()) { return Int64(this.period.getMonths()) }
        if (name == ChronoUnit.DAYS.name()) { return Int64(this.period.getDays()) }
        if (name == ChronoUnit.SECONDS.name()) { return this.duration.getSeconds() }
        if (name == ChronoUnit.NANOS.name()) { return Int64(this.duration.getNano()) }
        throw UnsupportedTemporalTypeException("Unsupported unit: " + name)
    }

    /**
     * 将本时间量加到时间对象上（先加日期量、再加时长）。
     * @param temporal 待相加的时间对象
     * @return 相加后的时间对象
     */
    public func addTo(temporal: Temporal): Temporal {
        var result = this.period.addTo(temporal)
        result = this.duration.addTo(result)
        return result
    }

    /**
     * 从时间对象中减去本时间量（先减日期量、再减时长）。
     * @param temporal 待相减的时间对象
     * @return 相减后的时间对象
     */
    public func subtractFrom(temporal: Temporal): Temporal {
        var result = this.period.subtractFrom(temporal)
        result = this.duration.subtractFrom(result)
        return result
    }

    /**
     * 判断两个组合时间量是否相等（各部分数值均相同）。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: PeriodDuration): Bool {
        return this.period.getYears() == other.period.getYears() &&
               this.period.getMonths() == other.period.getMonths() &&
               this.period.getDays() == other.period.getDays() &&
               this.duration.getSeconds() == other.duration.getSeconds() &&
               this.duration.getNano() == other.duration.getNano()
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return Int64(this.period.getYears()) * 1000000 + Int64(this.period.getMonths()) * 10000 + Int64(this.period.getDays()) * 100 + this.duration.getSeconds()
    }

    /**
     * 计算两个时间对象之间的组合时间量：日期部分按历元日、时间部分按天内纳秒分别计算。
     * @param start 起始时间
     * @param end 结束时间
     * @return 对应的组合时间量
     */
    public static func between(start: Temporal, end: Temporal): PeriodDuration {
        var period = Period.ZERO
        if (start.isSupported(ChronoField.EPOCH_DAY) && end.isSupported(ChronoField.EPOCH_DAY)) {
            period = Period.between(LocalDate.ofEpochDay(start.getLong(ChronoField.EPOCH_DAY)),
                LocalDate.ofEpochDay(end.getLong(ChronoField.EPOCH_DAY)))
        }
        var startNano: Int64 = 0
        var endNano: Int64 = 0
        if (start.isSupported(ChronoField.NANO_OF_DAY)) {
            startNano = start.getLong(ChronoField.NANO_OF_DAY)
        }
        if (end.isSupported(ChronoField.NANO_OF_DAY)) {
            endNano = end.getLong(ChronoField.NANO_OF_DAY)
        }
        return PeriodDuration.of(period, TimeDuration.ofNanos(endNano - startNano))
    }

    /**
     * 从其他时间量转换为组合时间量。
     * @param amount 待转换的时间量
     * @return 对应的组合时间量
     * @throws DateTimeException 当无法从该时间量构造时
     */
    public static func from(amount: TemporalAmount): PeriodDuration {
        let pd = amount as PeriodDuration
        match (pd) {
            case Some(x) => return x
            case None => ()
        }
        let p = amount as Period
        match (p) {
            case Some(x) => return PeriodDuration.of(x)
            case None => ()
        }
        let d = amount as TimeDuration
        match (d) {
            case Some(x) => return PeriodDuration.of(x)
            case None => ()
        }
        throw DateTimeException("Unable to obtain PeriodDuration from TemporalAmount")
    }

    /**
     * 将 ISO-8601 文本解析为组合时间量，按 {@code T} 拆分日期量与时长部分。
     * @param text 待解析文本
     * @return 对应的组合时间量
     */
    public static func parse(text: String): PeriodDuration {
        var upper = PeriodDuration.upperAscii(text)
        var negPrefix = ""
        if (upper.startsWith("+")) {
            upper = upper[1..upper.size]
        } else if (upper.startsWith("-")) {
            upper = upper[1..upper.size]
            negPrefix = "-"
        }
        // 纯时长，直接用原始文本委托，保留原始符号
        if (upper.startsWith("PT")) {
            return PeriodDuration.of(TimeDuration.parse(text))
        }
        let tIdx = upper.indexOf("T")
        match (tIdx) {
            case None =>
                return PeriodDuration.of(Period.parse(text))
            case Some(ti) =>
                let p = Period.parse(negPrefix + upper[0..ti])
                let d = TimeDuration.parse(negPrefix + "P" + upper[ti..upper.size])
                return PeriodDuration.of(p, d)
        }
    }

    /**
     * 将文本中的 ASCII 小写字母转换为大写，其余字符保持不变。
     * @param text 输入文本
     * @return 大写化后的文本
     */
    static func upperAscii(text: String): String {
        // 注意：不能用 `for (r in text) { r.toAsciiUpperCase().toString() }`——
        // 迭代元素是 UInt8，其 toString() 得到的是十进制码点（"PT1H" 会变成 "80844972"），
        // 导致后续 startsWith("PT")/indexOf("T") 永不成立。
        // 这里直接在字节数组上做 ASCII 大写化，非 ASCII 字节原样保留。
        let bytes = text.toArray()
        var i = 0
        while (i < bytes.size) {
            let b = bytes[i]
            if (b >= 97 && b <= 122) {
                bytes[i] = b - 32
            }
            i = i + 1
        }
        return String.fromUtf8(bytes)
    }

    /**
     * 将时长中满 24 小时的部分折算为日期量中的天数。
     * @return 归一化后的组合时间量
     */
    public func normalizedStandardDays(): PeriodDuration {
        let totalSecs = Int64(this.period.getDays()) * 86400 + this.duration.getSeconds()
        let splitDays = totalSecs / 86400
        let splitSecs = totalSecs % 86400
        let newPeriod = Period.of(this.period.getYears(), this.period.getMonths(), Int32(splitDays))
        let newDuration = TimeDuration.ofSeconds(splitSecs, Int64(this.duration.getNano()))
        return PeriodDuration.of(newPeriod, newDuration)
    }

    /**
     * 将日期量中的总月数折算为年与剩余月。
     * @return 归一化后的组合时间量
     */
    public func normalizedYears(): PeriodDuration {
        return PeriodDuration.of(this.period.normalized(), this.duration)
    }

    /**
     * 将时长部分截断到指定单位。
     * @param unit 截断单位
     * @return 截断后的组合时间量
     */
    public func truncatedTo(unit: TemporalUnit): PeriodDuration {
        return PeriodDuration.of(this.period, this.duration.truncatedTo(unit))
    }

    /**
     * 返回 ISO-8601 文本，日期量与时长部分合并表示。
     * @return 组合时间量文本
     */
    public func toString(): String {
        if (this.isZero()) {
            return "PT0S"
        }
        var result = this.period.toString()
        if (this.duration.isZero()) {
            return result
        }
        if (this.period.isZero()) {
            return this.duration.toString()
        }
        return result + this.duration.toString()[1..this.duration.toString().size]
    }
}
