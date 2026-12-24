package threeten4cj.time

import std.convert.*

/**
 * 安全读取正则捕获组文本：通过闭包取值，该组未参与匹配（可选组缺失）时返回空串而非抛出异常。
 * @param getter 读取捕获组文本的闭包
 * @return 组文本，未匹配时为空串
 */
func safeGroup(getter: () -> String): String {
    try {
        return getter()
    } catch (e: Exception) {
        return ""
    }
}

/**
 * 将数字字符串解析为 32 位整数，供各时间量类的 parse 方法复用。
 * @param s 数字字符串
 * @return 解析得到的整数
 */
func parseAmtInt(s: String): Int32 {
    let v = Int64.parse(s)
    if (v < -2147483648 || v > 2147483647) {
        throw DateTimeParseException("Amount value out of 32-bit range", s, 0)
    }
    return Int32(v)
}

/**
 * 根据 ISO-8601 文本开头捕获到的符号组返回正负号。
 * @param signGroup 符号组，"-" 表示负，其余（含空串）表示正
 * @return -1 或 1
 */
func negSign(signGroup: String): Int32 {
    return if (signGroup == "-") { -1 } else { 1 }
}
