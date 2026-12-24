package threeten4cj.time

/**
 * 对日期时间对象的只读访问接口。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalAccessor}，是所有日期时间类型的最小只读抽象，
 * 提供字段是否支持、字段取值、字段合法范围以及按 [TemporalQuery] 查询的能力。
 * 可读写的日期时间类型在此基础上实现 [Temporal]。
 */
public interface TemporalAccessor {

    /**
     * 判断是否支持指定的字段。
     * @param field 要检查的字段
     * @return 支持该字段返回 true，否则返回 false
     */
    func isSupported(field: TemporalField): Bool

    /**
     * 以 Int32 获取指定字段的值。
     * @param field 要读取的字段
     * @return 字段的值
     * @throws DateTimeException 当字段不支持时
     * @throws ArithmeticException 当字段值超出 Int32 范围时
     */
    func get(field: TemporalField): Int32

    /**
     * 以 Int64 获取指定字段的值。
     * @param field 要读取的字段
     * @return 字段的值
     * @throws DateTimeException 当字段不支持时
     */
    func getLong(field: TemporalField): Int64

    /**
     * 获取指定字段的合法取值范围。
     * @param field 要查询范围的字段
     * @return 字段的合法取值范围
     * @throws DateTimeException 当字段不支持或其范围无法确定时
     */
    func range(field: TemporalField): ValueRange

    /**
     * 使用指定查询从本对象中提取结果。
     *
     * 默认实现直接调用查询的 [TemporalQuery.queryFrom] 方法。
     * @param query 要执行的查询
     * @return 查询结果，无结果时返回 None
     */
    func query(query: TemporalQuery): Option<Any> {
        return query.queryFrom(this)
    }
}
