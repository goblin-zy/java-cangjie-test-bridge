package threeten4cj.time

/**
 * 非法状态异常
 * 对应 java.lang.IllegalStateException
 */
public class IllegalStateException <: Exception {

    public init(message: String) {
        super(message)
    }

    public init(message: String, cause: Exception) {
        super(message, cause)
    }
}
