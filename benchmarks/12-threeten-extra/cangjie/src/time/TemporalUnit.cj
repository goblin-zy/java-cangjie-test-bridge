package threeten4cj.time

/**
 * 日期时间单位接口。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalUnit}，表示日期时间计量的单位
 * （例如"天""小时"）。单位定义了其时长、是否基于日期/时间，并负责按单位向时间对象
 * 加减数量、计算两个时间对象之间的单位数量。
 */
public interface TemporalUnit {

    /**
     * 返回单位的名称。
     * @return 单位名称
     */
    func name(): String

    /**
     * 返回本单位的估计时长。
     * @return 单位时长（[TimeDuration]）
     */
    func getDuration(): TimeDuration

    /**
     * 判断本单位时长是否为估计值（即并非固定的精确纳秒数，如"年""月"）。
     * @return 时长为估计值返回 true
     */
    func isDurationEstimated(): Bool

    /**
     * 判断本单位是否基于日期。
     * @return 基于日期返回 true
     */
    func isDateBased(): Bool

    /**
     * 判断本单位是否基于时间。
     * @return 基于时间返回 true
     */
    func isTimeBased(): Bool

    /**
     * 判断指定时间对象是否支持本单位。
     * @param temporal 要检查的时间对象
     * @return 支持返回 true，否则返回 false
     */
    func isSupportedBy(temporal: Temporal): Bool

    /**
     * 按本单位向指定时间对象加上一定数量，返回新对象。
     * @param temporal 待相加的时间对象
     * @param amount 要加的单位数量
     * @return 相加后的新时间对象
     * @throws DateTimeException 当单位不支持或无法相加时
     */
    func addTo(temporal: Temporal, amount: Int64): Temporal

    /**
     * 计算两个时间对象之间按本单位表示的数量。
     * @param temporal1 起始时间对象
     * @param temporal2 结束时间对象
     * @return 从起始到结束的单位数量
     * @throws DateTimeException 当无法按本单位计算时
     */
    func between(temporal1: Temporal, temporal2: Temporal): Int64
}
