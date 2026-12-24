package threeten4cj.time

/**
 * 各历法日期的抽象基类，统一实现日期在 [Temporal] 框架中的通用行为。
 *
 * 对应 Java {@code java.time.chrono.ChronoLocalDate} 的角色。本类为 open 类，具体历法
 * （ISO、儒略、科普特、埃塞俄比亚等）通过重写年、月、日、闰年、历元日等基本量获得完整的
 * 字段读写、算术运算、until 计算、对齐周等派生能力。子类应同时提供各自的 [Chronology]。
 */
open public class AbstractDate <: ToString & Temporal {

    /**
     * 返回该日期所属的历法体系，默认为 ISO。
     * @return 历法
     */
    open public func getChronology(): Chronology {
        return IsoChronology.INSTANCE
    }

    /**
     * 返回该日期所处的纪元，默认为公元（CE）。
     * @return 纪元
     */
    open public func getEra(): Era {
        return IsoEra.CE
    }

    /**
     * 返回推定年份（proleptic year）。
     * @return 年份
     */
    open public func getProlepticYear(): Int32 {
        return 0
    }

    /**
     * 返回月份。
     * @return 月份
     */
    open public func getMonth(): Int32 {
        return 1
    }

    /**
     * 返回月内日期。
     * @return 日
     */
    open public func getDayOfMonth(): Int32 {
        return 1
    }

    /**
     * 返回年内日期。
     * @return 年内第几天
     */
    open public func getDayOfYear(): Int32 {
        return 0
    }

    /**
     * 返回当前月份的天数。
     * @return 天数
     */
    open public func lengthOfMonth(): Int32 {
        return 30
    }

    /**
     * 返回当前年份的天数。
     * @return 天数
     */
    open public func lengthOfYear(): Int32 {
        return 365
    }

    /**
     * 判断当前年份是否为闰年。
     * @return 闰年返回 true
     */
    open public func isLeapYear(): Bool {
        return false
    }

    /**
     * 返回该日期对应的历元日（以 1970-01-01 为 0）。
     * @return 历元日
     */
    open public func toEpochDay(): Int64 {
        return 0
    }

    /**
     * 返回一年包含的月数，默认 12；某些历法为 13 或 14。
     * @return 月数
     */
    open public func lengthOfYearInMonths(): Int32 {
        return 12
    }

    /**
     * 按年、月、日解析为本历法日期；若日超出该月有效范围，则回退到该月最后一个有效日
     * （previous-valid 策略）。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 解析得到的日期
     */
    open public func resolvePrevious(year: Int32, month: Int32, day: Int32): AbstractDate {
        return dateFromTemporal(this.getChronology().date(year, month, day))
    }

    /**
     * 将通用 [Temporal] 安全转换为 [AbstractDate]。
     * @param t 时间对象
     * @return 抽象日期
     * @throws DateTimeException 当对象不是 AbstractDate 时
     */
    public func dateFromTemporal(t: Temporal): AbstractDate {
        let ad = t as AbstractDate
        match (ad) {
            case Some(x) =>
                return x
            case None =>
                throw DateTimeException("Could not resolve chronology date")
        }
    }

    /**
     * 按历元日解析为本历法日期。
     * @param ed 历元日
     * @return 日期
     */
    public func resolveEpochDay(ed: Int64): AbstractDate {
        return dateFromTemporal(this.getChronology().dateEpochDay(ed))
    }

    // ---------------- 基础派生值 ----------------
    /**
     * 返回一周的天数，默认 7。
     * @return 天数
     */
    open public func lengthOfWeek(): Int32 {
        return 7
    }

    /**
     * 返回推定月份（从推定纪年起点连续计数的月序）。
     * @return 推定月份
     */
    open public func getProlepticMonth(): Int64 {
        return Int64(this.getProlepticYear()) * Int64(this.lengthOfYearInMonths()) + Int64(this.getMonth() - 1)
    }

    /**
     * 返回纪元内年份（公元前取正）。
     * @return 年纪元年份
     */
    public func getYearOfEra(): Int32 {
        let y = this.getProlepticYear()
        return if (y >= 1) { y } else { 1 - y }
    }

    /**
     * 返回星期的数值（周一为 1、周日为 7），由历元日按 ISO 规则推算。
     * @return 星期数值
     */
    open public func getDayOfWeekValue(): Int32 {
        return Int32(floorMod(this.toEpochDay() + 3, 7)) + 1
    }

    /**
     * 返回星期。
     * @return 星期
     */
    public func getDayOfWeek(): DayOfWeek {
        return DayOfWeek.of(this.getDayOfWeekValue())
    }

    /**
     * 返回对齐周内的星期序号（1 到 lengthOfWeek）。
     *
     * 以 [lengthOfWeek] 为一周、从月初重新计数，因此非 7 天周的历法（如混乱教 5 天周）
     * 也能得到正确结果。
     * @return 序号
     */
    open public func getAlignedDayOfWeekInMonth(): Int32 {
        return (this.getDayOfMonth() - 1) % this.lengthOfWeek() + 1
    }

    /**
     * 返回年内对齐周中的星期序号（1 到 lengthOfWeek）。
     * @return 序号
     */
    open public func getAlignedDayOfWeekInYear(): Int32 {
        return (this.getDayOfYear() - 1) % this.lengthOfWeek() + 1
    }

    /**
     * 返回月内对齐周序号（以每 lengthOfWeek 天为一周、月初重新计数）。
     * @return 周序号
     */
    open public func getAlignedWeekOfMonth(): Int32 {
        return (this.getDayOfMonth() - 1) / this.lengthOfWeek() + 1
    }

    /**
     * 返回年内对齐周序号。
     * @return 周序号
     */
    open public func getAlignedWeekOfYear(): Int32 {
        return (this.getDayOfYear() - 1) / this.lengthOfWeek() + 1
    }

    /**
     * 返回纪元字段的数值（公元为 1、公元前为 0）。
     * @return 纪元值
     */
    public func eraValueAsLong(): Int64 {
        return if (this.getProlepticYear() >= 1) { 1 } else { 0 }
    }

    // ---------------- TemporalAccessor ----------------
    /**
     * 判断是否支持指定字段（支持标签 15-27 的日期类字段）。
     * @param field 字段
     * @return 支持返回 true
     */
    public func isSupported(field: TemporalField): Bool {
        let cf = field as ChronoField
        match (cf) {
            case Some(f) =>
                let t = f.getTag()
                return t >= 15 && t <= 27
            case None =>
                return false
        }
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 范围
     */
    open public func range(field: TemporalField): ValueRange {
        let cf = field as ChronoField
        match (cf) {
            case Some(f) =>
                let n = f.name()
                if (n == ChronoField.DAY_OF_MONTH.name()) {
                    return ValueRange.of(1, Int64(this.lengthOfMonth()))
                }
                if (n == ChronoField.DAY_OF_YEAR.name()) {
                    return ValueRange.of(1, Int64(this.lengthOfYear()))
                }
                return f.range()
            case None =>
                return field.range()
        }
    }

    /**
     * 返回指定字段的整数值。
     * @param field 字段
     * @return 字段值
     */
    public func get(field: TemporalField): Int32 {
        return Int32(this.getLong(field))
    }

    /**
     * 返回指定字段的 64 位整数值；非标准 [ChronoField] 时委托字段自身读取。
     * @param field 字段
     * @return 字段值
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func getLong(field: TemporalField): Int64 {
        let cf = field as ChronoField
        match (cf) {
            case Some(f) =>
                match (f.getTag()) {
                    case 15 => return Int64(this.getDayOfWeekValue())
                    case 16 => return Int64(this.getAlignedDayOfWeekInMonth())
                    case 17 => return Int64(this.getAlignedDayOfWeekInYear())
                    case 18 => return Int64(this.getDayOfMonth())
                    case 19 => return Int64(this.getDayOfYear())
                    case 20 => return this.toEpochDay()
                    case 21 => return Int64(this.getAlignedWeekOfMonth())
                    case 22 => return Int64(this.getAlignedWeekOfYear())
                    case 23 => return Int64(this.getMonth())
                    case 24 => return this.getProlepticMonth()
                    case 25 => return Int64(this.getYearOfEra())
                    case 26 => return Int64(this.getProlepticYear())
                    case 27 => return this.eraValueAsLong()
                    case _ => throw UnsupportedTemporalTypeException("Unsupported field: " + f.name())
                }
            case None =>
                return field.getFrom(this)
        }
    }

    /**
     * 按指定查询对象查询。
     * @param query 查询对象
     * @return 查询结果
     */
    public func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }

    // ---------------- Temporal ----------------
    /**
     * 判断是否支持指定单位（支持标签 7-14 的日期类单位）。
     * @param unit 单位
     * @return 支持返回 true
     */
    public func isSupportedUnit(unit: TemporalUnit): Bool {
        let cu = unit as ChronoUnit
        match (cu) {
            case Some(u) =>
                let t = u.getTag()
                return t >= 7 && t <= 14
            case None =>
                return false
        }
    }

    /**
     * 使用调整器返回调整后的日期。
     * @param adjuster 调整器
     * @return 调整后的时间对象
     */
    public func `with`(adjuster: TemporalAdjuster): Temporal {
        return adjuster.adjustInto(this)
    }

    /**
     * 设置指定字段的值；非标准 [ChronoField] 时委托字段自身调整。
     * @param field 字段
     * @param newValue 新值
     * @return 调整后的时间对象
     * @throws UnsupportedTemporalTypeException 当字段不受支持时
     */
    public func withField(field: TemporalField, newValue: Int64): Temporal {
        let cf = field as ChronoField
        match (cf) {
            case Some(f) =>
                this.range(f).checkValidValue(newValue, f)
                match (f.getTag()) {
                    case 15 => return this.plusDays(newValue - Int64(this.getDayOfWeekValue()))
                    case 16 => return this.plusDays(newValue - Int64(this.getAlignedDayOfWeekInMonth()))
                    case 17 => return this.plusDays(newValue - Int64(this.getAlignedDayOfWeekInYear()))
                    case 18 => return this.resolvePrevious(this.getProlepticYear(), this.getMonth(), Int32(newValue))
                    case 19 => return this.withDayOfYear(Int32(newValue))
                    case 20 => return this.resolveEpochDay(newValue)
                    case 21 => return this.plusDays((newValue - Int64(this.getAlignedWeekOfMonth())) * 7)
                    case 22 => return this.plusDays((newValue - Int64(this.getAlignedWeekOfYear())) * 7)
                    case 23 => return this.resolvePrevious(this.getProlepticYear(), Int32(newValue), this.getDayOfMonth())
                    case 24 => return this.plusMonths(newValue - this.getProlepticMonth())
                    case 25 =>
                        let y = this.getProlepticYear()
                        let ny: Int32 = if (y >= 1) { Int32(newValue) } else { 1 - Int32(newValue) }
                        return this.resolvePrevious(ny, this.getMonth(), this.getDayOfMonth())
                    case 26 => return this.resolvePrevious(Int32(newValue), this.getMonth(), this.getDayOfMonth())
                    case 27 =>
                        let cur = this.eraValueAsLong()
                        if (newValue == cur) {
                            return this
                        }
                        return this.resolvePrevious(1 - this.getProlepticYear(), this.getMonth(), this.getDayOfMonth())
                    case _ => throw UnsupportedTemporalTypeException("Unsupported field: " + f.name())
                }
            case None =>
                return field.adjustInto(this, newValue)
        }
    }

    /**
     * 在保持年月大致不变的情况下设置年内日期。
     * @param doy 年内第几天
     * @return 调整后的日期
     */
    public func withDayOfYear(doy: Int32): AbstractDate {
        return this.resolveEpochDay(this.toEpochDay() + Int64(doy - this.getDayOfYear()))
    }

    /**
     * 加上指定时间量。
     * @param amount 时间量
     * @return 调整后的时间对象
     */
    public func plus(amount: TemporalAmount): Temporal {
        return amount.addTo(this)
    }

    /**
     * 加上指定单位的数量；非标准 [ChronoUnit] 时委托单位自身相加。
     * @param amountToAdd 数量
     * @param unit 单位
     * @return 调整后的时间对象
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func plusUnit(amountToAdd: Int64, unit: TemporalUnit): Temporal {
        let cu = unit as ChronoUnit
        match (cu) {
            case Some(u) =>
                match (u.getTag()) {
                    case 7 => return this.plusDays(amountToAdd)
                    case 8 => return this.plusWeeks(amountToAdd)
                    case 9 => return this.plusMonths(amountToAdd)
                    case 10 => return this.plusYears(amountToAdd)
                    case 11 => return this.plusYears(amountToAdd * 10)
                    case 12 => return this.plusYears(amountToAdd * 100)
                    case 13 => return this.plusYears(amountToAdd * 1000)
                    case 14 => return this.withField(ChronoField.ERA, this.eraValueAsLong() + amountToAdd)
                    case _ => throw UnsupportedTemporalTypeException("Unsupported unit: " + u.name())
                }
            case None =>
                return unit.addTo(this, amountToAdd)
        }
    }

    /**
     * 减去指定时间量。
     * @param amount 时间量
     * @return 调整后的时间对象
     */
    public func minus(amount: TemporalAmount): Temporal {
        return amount.subtractFrom(this)
    }

    /**
     * 减去指定单位的数量。
     * @param amountToSubtract 数量
     * @param unit 单位
     * @return 调整后的时间对象
     */
    public func minusUnit(amountToSubtract: Int64, unit: TemporalUnit): Temporal {
        return this.plusUnit(-amountToSubtract, unit)
    }

    /**
     * 加上指定天数。
     * @param days 天数，可为负
     * @return 调整后的日期
     */
    public func plusDays(days: Int64): AbstractDate {
        if (days == 0) {
            return this
        }
        return this.resolveEpochDay(this.toEpochDay() + days)
    }

    /**
     * 加上指定周数。
     * @param weeks 周数，可为负
     * @return 调整后的日期
     */
    public func plusWeeks(weeks: Int64): AbstractDate {
        return this.plusDays(weeks * 7)
    }

    /**
     * 加上指定月数，日按 previous-valid 策略处理。
     * @param months 月数，可为负
     * @return 调整后的日期
     */
    open public func plusMonths(months: Int64): AbstractDate {
        if (months == 0) {
            return this
        }
        let em = this.getProlepticMonth() + months
        let monthsInYear = Int64(this.lengthOfYearInMonths())
        let ny = Int32(floorDiv(em, monthsInYear))
        let nm = Int32(floorMod(em, monthsInYear)) + 1
        return this.resolvePrevious(ny, nm, this.getDayOfMonth())
    }

    /**
     * 加上指定年数。
     * @param years 年数，可为负
     * @return 调整后的日期
     */
    public func plusYears(years: Int64): AbstractDate {
        if (years == 0) {
            return this
        }
        return this.resolvePrevious(this.getProlepticYear() + Int32(years), this.getMonth(), this.getDayOfMonth())
    }

    /**
     * 减去指定天数。
     * @param days 天数
     * @return 调整后的日期
     */
    public func minusDays(days: Int64): AbstractDate {
        return this.plusDays(-days)
    }

    /**
     * 减去指定周数。
     * @param weeks 周数
     * @return 调整后的日期
     */
    public func minusWeeks(weeks: Int64): AbstractDate {
        return this.plusWeeks(-weeks)
    }

    /**
     * 减去指定月数。
     * @param months 月数
     * @return 调整后的日期
     */
    public func minusMonths(months: Int64): AbstractDate {
        return this.plusMonths(-months)
    }

    /**
     * 减去指定年数。
     * @param years 年数
     * @return 调整后的日期
     */
    public func minusYears(years: Int64): AbstractDate {
        return this.plusYears(-years)
    }

    // ---------------- until ----------------
    /**
     * 按指定单位计算本日期到另一日期之间的数量；非标准 [ChronoUnit] 时委托单位计算。
     * @param endExclusive 终点日期
     * @param unit 单位
     * @return 相差数量
     * @throws DateTimeException 当终点不是日期时
     * @throws UnsupportedTemporalTypeException 当单位不受支持时
     */
    public func until(endExclusive: Temporal, unit: TemporalUnit): Int64 {
        let endOpt = endExclusive as AbstractDate
        let end = match (endOpt) {
            case Some(x) => x
            case None => throw DateTimeException("Unable to calculate until a non-date")
        }
        let cu = unit as ChronoUnit
        match (cu) {
            case Some(u) =>
                match (u.getTag()) {
                    case 7 => return end.toEpochDay() - this.toEpochDay()
                    case 8 => return this.weeksBetween(end)
                    case 9 => return this.monthsUntil(end)
                    case 10 => return this.yearsUntil(end)
                    case 11 => return this.yearsUntil(end) / 10
                    case 12 => return this.yearsUntil(end) / 100
                    case 13 => return this.yearsUntil(end) / 1000
                    case 14 => return end.eraValueAsLong() - this.eraValueAsLong()
                    case _ => throw UnsupportedTemporalTypeException("Unsupported unit: " + u.name())
                }
            case None =>
                return unit.between(this, end)
        }
    }

    /**
     * 计算到另一日期相差的整周数，默认按 7 天周（历元日差除以 7）。
     * @param end 终点
     * @return 整周数
     */
    open public func weeksBetween(end: AbstractDate): Int64 {
        return (end.toEpochDay() - this.toEpochDay()) / 7
    }

    /**
     * 计算到另一日期相差的整月数（日分量以 256 为基参与比较，避免日影响月数）。
     * @param end 终点
     * @return 整月数
     */
    public func monthsUntil(end: AbstractDate): Int64 {
        let p1 = this.getProlepticMonth() * 256 + Int64(this.getDayOfMonth())
        let p2 = end.getProlepticMonth() * 256 + Int64(end.getDayOfMonth())
        return (p2 - p1) / 256
    }

    /**
     * 计算到另一日期相差的整年数，并根据终点是否越过对应周年进行修正。
     * @param end 终点
     * @return 整年数
     */
    public func yearsUntil(end: AbstractDate): Int64 {
        var years = Int64(end.getProlepticYear() - this.getProlepticYear())
        if (years > 0) {
            if (end.toEpochDay() < this.plusYears(years).toEpochDay()) {
                years = years - 1
            }
        } else if (years < 0) {
            if (end.toEpochDay() > this.plusYears(years).toEpochDay()) {
                years = years + 1
            }
        }
        return years
    }

    // ---------------- atTime ----------------
    /**
     * 将本日期（按历元日换算为 ISO 日期）与时间组合为 [LocalDateTime]。
     * @param time 时间
     * @return 日期时间
     */
    public func atTime(time: LocalTime): LocalDateTime {
        let iso = LocalDate.ofEpochDay(this.toEpochDay())
        return LocalDateTime.of(iso, time)
    }

    // ---------------- equals / hashCode ----------------
    /**
     * 判断两个日期是否相等（历法、年、月、日均相同）。
     * @param rhs 比较对象
     * @return 相等返回 true
     */
    public operator func ==(rhs: Any): Bool {
        let o = rhs as AbstractDate
        match (o) {
            case Some(x) =>
                return this.getChronology().getId() == x.getChronology().getId() &&
                    this.getProlepticYear() == x.getProlepticYear() &&
                    this.getMonth() == x.getMonth() &&
                    this.getDayOfMonth() == x.getDayOfMonth()
            case None =>
                return false
        }
    }

    /**
     * 返回哈希值。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        var h: Int64 = 0
        let id = this.getChronology().getId()
        for (c in id) {
            h = 31 * h + Int64(c)
        }
        h = h * 32 + Int64(this.getProlepticYear())
        h = h * 16 + Int64(this.getMonth())
        h = h * 32 + Int64(this.getDayOfMonth())
        return h
    }

    /**
     * 返回文本表示，形如 "ISO CE 2026-09-27"。
     * @return 文本
     */
    open public func toString(): String {
        let m = this.getMonth()
        let d = this.getDayOfMonth()
        return this.getChronology().getId() + " " + this.getEra().name() + " " +
            this.getYearOfEra().toString() +
            (if (m < 10) { "-0" } else { "-" }) + m.toString() +
            (if (d < 10) { "-0" } else { "-" }) + d.toString()
    }
}

/**
 * 历法体系接口，定义历法的标识与日期创建、闰年判断、纪元换算等能力。
 *
 * 对应 Java {@code java.time.chrono.Chronology}。
 */
public interface Chronology {
    /**
     * 返回历法标识。
     * @return 标识
     */
    func getId(): String
    /**
     * 返回日历类型。
     * @return 类型
     */
    func getCalendarType(): String
    /**
     * 按年、月、日创建日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    func date(year: Int32, month: Int32, day: Int32): Temporal
    /**
     * 按历元日创建日期。
     * @param epochDay 历元日
     * @return 日期
     */
    func dateEpochDay(epochDay: Int64): Temporal
    /**
     * 判断指定推定年份是否为闰年。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    func isLeapYear(prolepticYear: Int64): Bool

    /**
     * 返回当前日期。
     * @return 日期
     */
    func dateNow(): Temporal {
        return this.dateEpochDay(LocalDate.now().toEpochDay())
    }

    /**
     * 以指定时区的当前日期创建。
     * @param zone 时区
     * @return 日期
     */
    func dateNow(zone: ZoneId): Temporal {
        return this.dateEpochDay(LocalDate.now(zone).toEpochDay())
    }

    /**
     * 从任意时间对象按历元日创建日期。
     * @param temporal 时间对象
     * @return 日期
     */
    func date(temporal: TemporalAccessor): Temporal {
        return this.dateEpochDay(temporal.getLong(ChronoField.EPOCH_DAY))
    }

    /**
     * 按纪元、纪元内年份、月、日创建日期。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @param month 月
     * @param dayOfMonth 日
     * @return 日期
     */
    func date(era: Era, yearOfEra: Int32, month: Int32, dayOfMonth: Int32): Temporal {
        return this.date(this.prolepticYear(era, yearOfEra), month, dayOfMonth)
    }

    /**
     * 按纪元、纪元内年份与年内第几天创建日期。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @param dayOfYear 年内第几天
     * @return 日期
     */
    func dateYearDay(era: Era, yearOfEra: Int32, dayOfYear: Int32): Temporal {
        return this.dateYearDay(this.prolepticYear(era, yearOfEra), dayOfYear)
    }

    /**
     * 按推定年份与年内第几天创建日期。
     * @param prolepticYear 推定年份
     * @param dayOfYear 年内第几天
     * @return 日期
     */
    func dateYearDay(prolepticYear: Int32, dayOfYear: Int32): Temporal {
        let jan1 = this.date(prolepticYear, 1, 1)
        let yearLen: Int32 = match (jan1 as AbstractDate) {
            case Some(d) => d.lengthOfYear()
            case None =>
                match (jan1 as LocalDate) {
                    case Some(ld) => ld.lengthOfYear()
                    case None => throw DateTimeException("Invalid date obtained for year")
                }
        }
        if (dayOfYear < 1 || dayOfYear > yearLen) {
            throw DateTimeException("Invalid value for DayOfYear (valid values 1 - " + yearLen.toString() + "): " + dayOfYear.toString())
        }
        return jan1.plusUnit(Int64(dayOfYear - 1), ChronoUnit.DAYS)
    }

    func localDateTime(temporal: TemporalAccessor): LocalDateTime {
        return this.localDateTime(this.date(temporal), LocalTime.from(temporal))
    }

    /**
     * 将本历法日期与时间组合为 [LocalDateTime]。
     * @param date 日期
     * @param time 时间
     * @return 日期时间
     * @throws DateTimeException 当日期不是 AbstractDate 时
     */
    func localDateTime(date: Temporal, time: LocalTime): LocalDateTime {
        match (date as AbstractDate) {
            case Some(d) => return d.atTime(time)
            case None => ()
        }
        throw DateTimeException("Date must be an AbstractDate")
    }

    /**
     * 从带时区的时间访问对象构造带时区的日期时间。
     * @param temporal 时间访问对象
     * @return 带时区的日期时间
     */
    func zonedDateTime(temporal: TemporalAccessor): ZonedDateTime {
        return ZonedDateTime.from(temporal)
    }

    /**
     * 从时间访问对象取日期与时间，组合到指定时区。
     * @param temporal 时间访问对象
     * @param zone 时区
     * @return 带时区的日期时间
     */
    func zonedDateTime(temporal: TemporalAccessor, zone: ZoneId): ZonedDateTime {
        return this.zonedDateTime(this.date(temporal), LocalTime.from(temporal), zone)
    }

    /**
     * 将本历法日期、时间与时区组合为 [ZonedDateTime]。
     * @param date 日期
     * @param time 时间
     * @param zone 时区
     * @return 带时区的日期时间
     */
    func zonedDateTime(date: Temporal, time: LocalTime, zone: ZoneId): ZonedDateTime {
        let ldt = this.localDateTime(date, time)
        return ZonedDateTime.of(ldt, zone)
    }

    /**
     * 返回指定字段的取值范围。
     * @param field 字段
     * @return 范围
     */
    func range(field: TemporalField): ValueRange {
        return field.range()
    }

    /**
     * 按纪元值返回纪元对象。
     * @param eraValue 纪元值
     * @return 纪元
     */
    func eraOf(eraValue: Int32): Era
    /**
     * 返回该历法的全部纪元。
     * @return 纪元数组
     */
    func eras(): Array<Era>
    /**
     * 将纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     */
    func prolepticYear(era: Era, yearOfEra: Int32): Int32
}

/**
 * 纪元接口，表示历法中的年代划分（如公元前/公元）。
 *
 * 对应 Java {@code java.time.chrono.Era}。
 */
public interface Era {
    /**
     * 返回纪元数值。
     * @return 数值
     */
    func getValue(): Int32
    /**
     * 返回纪元名称。
     * @return 名称
     */
    func name(): String
}

/**
 * ISO-8601 历法体系，即公历。
 *
 * 对应 Java {@code java.time.chrono.IsoChronology}。单例实现。
 */
public class IsoChronology <: ToString & Chronology {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.getId()
    }
    /** 单例。 */
    public static let INSTANCE: IsoChronology = IsoChronology()

    init() {
    }

    /**
     * 返回历法标识 "ISO"。
     * @return 标识
     */
    public func getId(): String {
        return "ISO"
    }

    /**
     * 返回日历类型 "iso8601"。
     * @return 类型
     */
    public func getCalendarType(): String {
        return "iso8601"
    }

    /**
     * 按年、月、日创建 ISO 日期。
     * @param year 年
     * @param month 月
     * @param day 日
     * @return 日期
     */
    public func date(year: Int32, month: Int32, day: Int32): Temporal {
        return LocalDate.of(year, month, day)
    }

    /**
     * 按历元日创建 ISO 日期。
     * @param epochDay 历元日
     * @return 日期
     */
    public func dateEpochDay(epochDay: Int64): Temporal {
        return LocalDate.ofEpochDay(epochDay)
    }

    /**
     * 判断指定年份是否为 ISO 闰年。
     * @param prolepticYear 推定年份
     * @return 闰年返回 true
     */
    public func isLeapYear(prolepticYear: Int64): Bool {
        return LocalDate.isLeapYear(Int32(prolepticYear))
    }

    /**
     * 按纪元值返回 ISO 纪元。
     * @param eraValue 纪元值
     * @return 纪元
     */
    public func eraOf(eraValue: Int32): Era {
        return IsoEra.of(eraValue)
    }

    /**
     * 返回 ISO 的两个纪元（公元前、公元）。
     * @return 纪元数组
     */
    public func eras(): Array<Era> {
        return [IsoEra.BCE, IsoEra.CE]
    }

    /**
     * 将 ISO 纪元与纪元内年份换算为推定年份。
     * @param era 纪元
     * @param yearOfEra 纪元内年份
     * @return 推定年份
     * @throws DateTimeException 当纪元不是 IsoEra 时
     */
    public func prolepticYear(era: Era, yearOfEra: Int32): Int32 {
        match (era as IsoEra) {
            case Some(x) => return if (x.getValue() == 1) { yearOfEra } else { 1 - yearOfEra }
            case None => ()
        }
        throw DateTimeException("Era must be IsoEra")
    }
}

/**
 * ISO 纪元：公元前（BCE，值 0）与公元（CE，值 1）。
 *
 * 对应 Java {@code java.time.chrono.IsoEra}。
 */
public class IsoEra <: ToString & Era {
    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return this.name()
    }
    /** 公元前（纪元值 0）。 */
    public static let BCE: IsoEra = IsoEra(0, "BCE")
    /** 公元（纪元值 1）。 */
    public static let CE: IsoEra = IsoEra(1, "CE")

    // 纪元值与名称
    var eraValue: Int32
    var eraName: String

    init(value: Int32, name: String) {
        this.eraValue = value
        this.eraName = name
    }

    /**
     * 返回纪元值。
     * @return 数值
     */
    public func getValue(): Int32 {
        return this.eraValue
    }

    /**
     * 返回纪元名称。
     * @return 名称
     */
    public func name(): String {
        return this.eraName
    }

    /**
     * 按纪元值返回对应常量。
     * @param value 纪元值
     * @return 纪元
     * @throws DateTimeException 当值不是 0 或 1 时
     */
    public static func of(value: Int32): IsoEra {
        if (value == 0) { return IsoEra.BCE }
        if (value == 1) { return IsoEra.CE }
        throw DateTimeException("Invalid era value: " + value.toString())
    }
}

/**
 * 向下取整的整数除法（除数为 4）；仓颉 / 对负数向零取整，这里修正为向负无穷取整。
 * @param a 被除数
 * @return 商
 */
func floorDiv4(a: Int64): Int64 {
    let q = a / 4
    let r = a % 4
    if (r < 0) {
        return q - 1
    }
    return q
}

/**
 * 向下取整的取模（除数为 4），结果范围 0..3。
 * @param a 被除数
 * @return 余数
 */
func floorMod4(a: Int64): Int64 {
    let r = a % 4
    if (r < 0) {
        return r + 4
    }
    return r
}

/**
 * 通用向下取整除法，要求除数 b 为正。
 * @param a 被除数
 * @param b 除数（须为正）
 * @return 商
 */
func floorDiv(a: Int64, b: Int64): Int64 {
    let q = a / b
    let r = a % b
    if (r < 0) {
        return q - 1
    }
    return q
}

/**
 * 通用向下取整取模，要求除数 b 为正，结果范围 0..b-1。
 * @param a 被除数
 * @param b 除数（须为正）
 * @return 余数
 */
func floorMod(a: Int64, b: Int64): Int64 {
    let r = a % b
    if (r < 0) {
        return r + b
    }
    return r
}
