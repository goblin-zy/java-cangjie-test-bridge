package threeten4cj.time

/**
 * 日期时间操作异常基类
 * 对应 java.time.DateTimeException
 *
 * 所有日期时间相关的异常都继承自此异常。
 */
open public class DateTimeException <: Exception {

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
