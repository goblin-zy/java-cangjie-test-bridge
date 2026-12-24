package threeten4cj.time

/**
 * 不支持的时间类型异常
 * 对应 java.time.temporal.UnsupportedTemporalTypeException
 *
 * 当 TemporalAccessor 不支持指定的 TemporalField 或 TemporalUnit 时抛出。
 */
public class UnsupportedTemporalTypeException <: DateTimeException {

    /**
     * 构造函数
     * @param message 异常消息
     */
    public init(message: String) {
        super(message)
    }

    /**
     * 构造函数
     * @param message 异常消息
     * @param cause 原始异常
     */
    public init(message: String, cause: Exception) {
        super(message, cause)
    }
}
