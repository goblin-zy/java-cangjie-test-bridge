package threeten4cj.time

/**
 * 日期时间量接口，表示相对于时间轴的数量。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalAmount}，是一段时间值（如 TimeDuration、Period
 * 及本库的 Days、Months 等）的统一抽象，可整体加到时间对象上或从中减去。
 */
public interface TemporalAmount {

    /**
     * 返回定义本时间量所使用的单位列表。
     * @return 单位列表，实现应保证非空
     */
    func getUnits(): Array<TemporalUnit>

    /**
     * 返回本时间量在指定单位上的数值。
     * @param unit 要读取的单位
     * @return 该单位对应的数值
     * @throws DateTimeException 当指定单位不受支持时
     */
    func get(unit: TemporalUnit): Int64

    /**
     * 将本时间量加到指定时间对象上，返回新对象。
     * @param temporal 待相加的时间对象
     * @return 相加后的新时间对象
     * @throws DateTimeException 当无法相加时
     */
    func addTo(temporal: Temporal): Temporal

    /**
     * 从指定时间对象中减去本时间量，返回新对象。
     * @param temporal 待相减的时间对象
     * @return 相减后的新时间对象
     * @throws DateTimeException 当无法相减时
     */
    func subtractFrom(temporal: Temporal): Temporal
}
