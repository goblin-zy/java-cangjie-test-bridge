package threeten4cj.time

/**
 * 日期时间字段接口。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalField}，表示日期时间中的一个字段
 * （例如"年""月中的第几天"）。字段定义了其合法范围、基础单位与范围单位，
 * 并负责从时间对象取值、向时间对象设置值。
 */
public interface TemporalField {

    /**
     * 返回字段的名称。
     * @return 字段名称
     */
    func name(): String

    /**
     * 返回字段在完整时间范围内的合法取值范围。
     * @return 字段的取值范围
     */
    func range(): ValueRange

    /**
     * 判断指定时间对象是否支持本字段。
     * @param temporal 要检查的时间对象
     * @return 支持返回 true，否则返回 false
     */
    func isSupportedBy(temporal: TemporalAccessor): Bool

    /**
     * 从指定时间对象中读取本字段的值。
     * @param temporal 要读取的时间对象
     * @return 字段的值
     * @throws DateTimeException 当字段不支持或无法读取时
     */
    func getFrom(temporal: TemporalAccessor): Int64

    /**
     * 返回字段的基础单位，即字段计数所采用的单位。
     * @return 基础单位
     */
    func getBaseUnit(): TemporalUnit

    /**
     * 返回字段的范围单位，即字段取值在其中循环的单位。
     * @return 范围单位
     */
    func getRangeUnit(): TemporalUnit

    /**
     * 将指定时间对象的本字段设置为新值，返回新对象。
     * @param temporal 待调整的时间对象
     * @param newValue 字段的新值
     * @return 设置字段后的新时间对象
     * @throws DateTimeException 当字段不支持或新值非法时
     */
    func adjustInto(temporal: Temporal, newValue: Int64): Temporal
}
