package threeten4cj.time

/**
 * 日期时间调整策略接口。
 *
 * 对应 Java 的 {@code java.time.temporal.TemporalAdjuster}，封装对时间对象的调整逻辑
 * （例如"调整到当月最后一天"）。实现类与具体日期时间类型解耦，可复用于不同的 [Temporal]。
 */
public interface TemporalAdjuster {

    /**
     * 将调整逻辑应用到指定时间对象，返回调整后的新对象。
     * @param temporal 待调整的时间对象
     * @return 调整后的新时间对象
     * @throws DateTimeException 当无法调整时
     */
    func adjustInto(temporal: Temporal): Temporal
}
