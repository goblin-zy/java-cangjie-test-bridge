package threeten4cj.time

/**
 * 日期时间查询策略接口。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalQuery}，用于从时间对象中提取非字段型信息
 * （例如精度、时区、年表等）。查询逻辑与具体日期时间类型解耦。
 */
public interface TemporalQuery {

    /**
     * 对指定时间对象执行查询。
     * @param temporal 待查询的时间对象
     * @return 查询结果，无结果时返回 None
     */
    func queryFrom(temporal: TemporalAccessor): Option<Any>
}
