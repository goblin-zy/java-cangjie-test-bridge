package threeten4cj.time

/**
 * 日期时间解析异常
 * 对应 java.time.format.DateTimeParseException
 *
 * 当日期时间字符串解析失败时抛出，包含解析位置信息。
 */
public class DateTimeParseException <: DateTimeException {

    var parsedString: String = ""
    var errorIndex: Int32 = 0

    /**
     * 构造函数
     * @param message 异常消息
     * @param parsedString 被解析的字符串
     * @param errorIndex 解析错误的位置索引
     */
    public init(message: String, parsedString: String, errorIndex: Int32) {
        super(message)
        this.parsedString = parsedString
        this.errorIndex = errorIndex
    }

    /**
     * 构造函数
     * @param message 异常消息
     * @param parsedString 被解析的字符串
     * @param errorIndex 解析错误的位置索引
     * @param cause 原始异常
     */
    public init(message: String, parsedString: String, errorIndex: Int32, cause: Exception) {
        super(message, cause)
        this.parsedString = parsedString
        this.errorIndex = errorIndex
    }

    /**
     * 获取被解析的字符串
     */
    public func getParsedString(): String {
        return this.parsedString
    }

    /**
     * 获取解析错误的位置索引
     */
    public func getErrorIndex(): Int32 {
        return this.errorIndex
    }
}
