package threeten4cj.time

/**
 * 时间对象在时间轴上的读写访问接口。
 *
 * 对应 Java 的 {@code java.time.temporal.Temporal}，在 [TemporalAccessor] 只读访问的基础上，
 * 增加了按 [TemporalAdjuster] 或 [TemporalField] 调整、按 [TemporalAmount] 或 [TemporalUnit]
 * 加减，以及计算到另一时间点之间时间量的能力。
 *
 * 实现类应为不可变的值类型，所有调整与加减操作均返回新的对象，不修改当前实例。
 */
public interface Temporal <: TemporalAccessor {

    /**
     * 判断是否支持指定的时间单位。
     * @param unit 要检查的单位
     * @return 支持该单位返回 true，否则返回 false
     */
    func isSupportedUnit(unit: TemporalUnit): Bool

    /**
     * 使用指定的调整器调整本对象，返回调整后的新对象。
     * @param adjuster 调整策略
     * @return 调整后的新时间对象
     * @throws DateTimeException 当无法进行调整时
     */
    func `with`(adjuster: TemporalAdjuster): Temporal

    /**
     * 将指定字段设置为新值，返回调整后的新对象。
     * @param field 要设置的字段
     * @param newValue 字段的新值
     * @return 设置字段后的新时间对象
     * @throws DateTimeException 当字段不支持或新值超出合法范围时
     */
    func withField(field: TemporalField, newValue: Int64): Temporal

    /**
     * 返回加上指定时间量后的新对象。
     * @param amount 要加的时间量
     * @return 相加后的新时间对象
     * @throws DateTimeException 当无法相加时
     */
    func plus(amount: TemporalAmount): Temporal

    /**
     * 返回按指定单位加上一定数量后的新对象。
     * @param amountToAdd 要加的数量，可为负数
     * @param unit 表示数量的单位
     * @return 相加后的新时间对象
     * @throws DateTimeException 当单位不支持或无法相加时
     */
    func plusUnit(amountToAdd: Int64, unit: TemporalUnit): Temporal

    /**
     * 返回减去指定时间量后的新对象。
     * @param amount 要减的时间量
     * @return 相减后的新时间对象
     * @throws DateTimeException 当无法相减时
     */
    func minus(amount: TemporalAmount): Temporal

    /**
     * 返回按指定单位减去一定数量后的新对象。
     * @param amountToSubtract 要减的数量，可为负数
     * @param unit 表示数量的单位
     * @return 相减后的新时间对象
     * @throws DateTimeException 当单位不支持或无法相减时
     */
    func minusUnit(amountToSubtract: Int64, unit: TemporalUnit): Temporal

    /**
     * 计算从本对象到指定结束对象之间按指定单位表示的时间量。
     *
     * 计算等价于 {@code endExclusive - this}，结果为整数个单位且向零取整；
     * 若结束对象早于本对象，结果为负。
     * @param endExclusive 结束时间（不含）
     * @param unit 计量结果的单位
     * @return 本对象与结束对象之间的单位数量
     * @throws DateTimeException 当无法按该单位计算时
     */
    func until(endExclusive: Temporal, unit: TemporalUnit): Int64
}
