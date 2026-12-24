package threeten4cj.time

/**
 * 将非负整数格式化为指定位宽，前置补 0。
 * @param v 非负整数
 * @param width 目标位宽
 * @return 补 0 后的文本
 */
func pad0(v: Int64, width: Int64): String {
    var s = v.toString()
    while (s.size < width) {
        s = "0" + s
    }
    return s
}

/**
 * 秒内纳秒的 ISO 小数部分，按值精确到 3、6 或 9 位（与上游 ISO 时间串一致）；
 * 纳秒为 0 时返回空串。
 *
 * 注意：ISO 时间串**不裁剪尾零**——例如纳秒 500 应输出 `.000000500`（9 位），
 * 纳秒 500000000 应输出 `.500`（3 位）。需要裁剪尾零的是 `TimeDuration.toString()`，
 * 请使用 [fracDotTrim]。
 * @param nanos 秒内纳秒（0-999999999）
 * @return 以小数点开头的小数部分，或空串
 */
func fracDot(nanos: Int32): String {
    if (nanos == 0) {
        return ""
    }
    if (nanos % 1000000 == 0) {
        return "." + pad0(Int64(nanos / 1000000), 3)
    }
    if (nanos % 1000 == 0) {
        return "." + pad0(Int64(nanos / 1000), 6)
    }
    return "." + pad0(Int64(nanos), 9)
}

/**
 * 秒内纳秒的小数部分，先按 3/6/9 位补齐、再**裁剪末尾的 0**；
 * 与 Java `Duration.toString()` 的语义一致（如 `.5`、`.25`、`.123456789`）。
 * 纳秒为 0 时返回空串。
 * @param nanos 秒内纳秒（0-999999999）
 * @return 以小数点开头的小数部分，或空串
 */
func fracDotTrim(nanos: Int32): String {
    let s = fracDot(nanos)
    if (s.size == 0) {
        return s
    }
    var end = s.size
    while (end > 1 && s[end - 1] == 48) {
        end = end - 1
    }
    return s[0..end]
}
