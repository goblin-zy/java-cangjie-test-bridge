package threeten4cj.time

/**
 * 时间量的文本格式化工具，提供单词化、缩写与 ISO-8601 等表示。
 *
 * 本类为本库提供的静态工具类，统一处理 [Period]、[TimeDuration]、[PeriodDuration] 的人类可读
 * 文本（如 "2 years, 3 months"）与缩写文本，并支持按单位后缀（ns/us/ms/s/m/h）解析时长。
 */
public class AmountFormats {

    /**
     * 按数量返回单数或复数单位词。
     * @param quantity 数量
     * @param singular 单数形式
     * @param plural 复数形式
     * @return 单位词
     */
    public static func getPronoun(quantity: Int64, singular: String, plural: String): String {
        return if (quantity == 1) { singular } else { plural }
    }

    /**
     * 返回单词化表示，数量与单位词之间以空格分隔，如 "2 years"。
     * @param quantity 数量
     * @param singular 单数单位词
     * @param plural 复数单位词
     * @return 文本
     */
    public static func wordBased(quantity: Int64, singular: String, plural: String): String {
        return quantity.toString() + " " + AmountFormats.getPronoun(quantity, singular, plural)
    }

    /**
     * 返回时间量的单词化文本，自动识别 Period、TimeDuration、PeriodDuration。
     * @param amount 时间量
     * @return 单词化文本
     */
    public static func wordBased(amount: TemporalAmount): String {
        match (amount as PeriodDuration) {
            case Some(pd) => return AmountFormats.wordBasedPeriodDuration(pd)
            case None => ()
        }
        match (amount as Period) {
            case Some(p) => return AmountFormats.wordBasedPeriod(p)
            case None => ()
        }
        match (amount as TimeDuration) {
            case Some(d) => return AmountFormats.wordBasedDuration(d)
            case None => ()
        }
        throw IllegalArgumentException("Unsupported TemporalAmount")
    }

    /**
     * 返回缩写表示，数量与单位词之间无空格，如 "2yrs"。
     * @param quantity 数量
     * @param singular 单数缩写
     * @param plural 复数缩写
     * @return 文本
     */
    public static func abbreviated(quantity: Int64, singular: String, plural: String): String {
        return quantity.toString() + AmountFormats.getPronoun(quantity, singular, plural)
    }

    /**
     * 按非零分量序列生成英文单词化文本：多项以逗号分隔，倒数第二项与末项以 "and" 连接，全零时以末单位输出 "0"。
     * @param values 各分量数值
     * @param singulars 各单位单数形式
     * @param plurals 各单位复数形式
     * @return 单词化文本
     */
    static func wordFormat(values: Array<Int64>, singulars: Array<String>, plurals: Array<String>): String {
        var nonZero: Int64 = 0
        var k: Int64 = 0
        while (k < values.size) {
            if (values[k] != 0) { nonZero++ }
            k++
        }
        if (nonZero == 0) {
            let last = values.size - 1
            return "0 " + plurals[last]
        }
        var result = ""
        var seen: Int64 = 0
        var ci: Int64 = 0
        while (ci < values.size) {
            let v = values[ci]
            if (v != 0) {
                let av = if (v < 0) { -v } else { v }
                let unit = if (av == 1) { singulars[ci] } else { plurals[ci] }
                result = result + v.toString() + " " + unit
                if (seen < nonZero - 2) {
                    result = result + ", "
                } else if (seen == nonZero - 2) {
                    result = result + " and "
                }
                seen++
            }
            ci++
        }
        return result
    }

    /**
     * 将日期量按年、月、周、日输出为单词化文本，全为零时返回 "0 days"。
     * @param period 日期量
     * @return 文本
     */
    public static func wordBasedPeriod(period: Period): String {
        // 年与月符号相反时先归一化
        var p = period
        if ((period.getYears() < 0 && period.getMonths() > 0) ||
            (period.getYears() > 0 && period.getMonths() < 0)) {
            p = period.normalized()
        }
        // 天数恰为整周时归并为周，否则保留天
        var weeks: Int32 = 0
        var days: Int32 = 0
        if (p.getDays() % 7 == 0) {
            weeks = p.getDays() / 7
        } else {
            days = p.getDays()
        }
        let values: Array<Int64> = [Int64(p.getYears()), Int64(p.getMonths()), Int64(weeks), Int64(days)]
        let singulars: Array<String> = ["year", "month", "week", "day"]
        let plurals: Array<String> = ["years", "months", "weeks", "days"]
        return AmountFormats.wordFormat(values, singulars, plurals)
    }

    /**
     * 将时长按时、分、秒输出为单词化文本，全为零时返回 "zero seconds"。
     * @param duration 时长
     * @return 文本
     */
    public static func wordBasedDuration(duration: TimeDuration): String {
        let hours = duration.toHours()
        let minutes = duration.toMinutes() % 60
        let seconds = duration.getSeconds() % 60
        let millis = Int64(duration.getNano() / 1000000)
        let values: Array<Int64> = [hours, minutes, seconds, millis]
        let singulars: Array<String> = ["hour", "minute", "second", "millisecond"]
        let plurals: Array<String> = ["hours", "minutes", "seconds", "milliseconds"]
        return AmountFormats.wordFormat(values, singulars, plurals)
    }

    /**
     * 将组合时间量的日期量与时长两部分输出为单词化文本，以逗号连接。
     * @param periodDuration 组合时间量
     * @return 文本
     */
    public static func wordBasedPeriodDuration(periodDuration: PeriodDuration): String {
        let period = periodDuration.getPeriod()
        let duration = periodDuration.getDuration()
        var p = period
        if ((period.getYears() < 0 && period.getMonths() >= 0) ||
            (period.getYears() >= 0 && period.getMonths() < 0)) {
            p = period.normalized()
        }
        var weeks: Int64 = 0
        var days: Int64 = 0
        if (p.getDays() % 7 == 0) {
            weeks = Int64(p.getDays() / 7)
        } else {
            days = Int64(p.getDays())
        }
        let totalHours = duration.toHours()
        days += totalHours / 24
        let hours = totalHours % 24
        let mins = duration.toMinutes() % 60
        let secs = duration.getSeconds() % 60
        let millis = Int64(duration.getNano() / 1000000)
        let values: Array<Int64> = [
            Int64(p.getYears()), Int64(p.getMonths()), weeks, days,
            hours, mins, secs, millis]
        let singulars: Array<String> = [
            "year", "month", "week", "day",
            "hour", "minute", "second", "millisecond"]
        let plurals: Array<String> = [
            "years", "months", "weeks", "days",
            "hours", "minutes", "seconds", "milliseconds"]
        return AmountFormats.wordFormat(values, singulars, plurals)
    }

    /**
     * 返回日期量与时长合并后的 ISO-8601 文本。
     * @param period 日期量
     * @param duration 时长
     * @return ISO-8601 文本
     */
    public static func iso8601(period: Period, duration: TimeDuration): String {
        if (period.isZero()) {
            return duration.toString()
        }
        if (duration.isZero()) {
            return period.toString()
        }
        let ds = duration.toString()
        return period.toString() + ds[1..ds.size]
    }

    /**
     * 判断字节是否为 ASCII 数字。
     * @param c 字节
     * @return 是数字返回 true
     */
    static func isDigitRune(c: UInt8): Bool {
        return c >= 48u8 && c <= 57u8
    }

    /**
     * 返回 ASCII 数字字节对应的数值。
     * @param c 字节
     * @return 数值
     */
    static func digitValue(c: UInt8): Int64 {
        return Int64(c) - 48
    }

    /**
     * 解析带单位后缀的时长文本，可含多段，支持小数。
     *
     * 支持的单位后缀：ns（纳秒）、us/µs/μs（微秒）、ms（毫秒）、s（秒）、m（分）、h（时），
     * 如 "1h30m"、"2.5s"；纯 "0" 返回零时长。
     * @param text 待解析文本
     * @return 对应的时长
     * @throws DateTimeParseException 当缺少整数、小数部分为空或单位非法时
     */
    public static func parseUnitBasedDuration(text: String): TimeDuration {
        var s = text
        var sign: Int64 = 1
        if (s.startsWith("-")) {
            sign = -1
            s = s[1..s.size]
        } else if (s.startsWith("+")) {
            s = s[1..s.size]
        }
        if (s == "0") {
            return TimeDuration.ZERO
        }
        if (s.size == 0) {
            throw DateTimeParseException("Not a numeric value", text, 0)
        }

        var totalNanos: Int64 = 0
        var pos: Int64 = 0
        let n = s.size
        // 逐段解析：整数 [.小数] 单位
        while (pos < n) {
            var intVal: Int64 = 0
            let intStart = pos
            while (pos < n && isDigitRune(s[pos])) {
                intVal = intVal * 10 + digitValue(s[pos])
                pos = pos + 1
            }
            if (pos == intStart) {
                throw DateTimeParseException("Missing leading integer", text, Int32(pos))
            }
            var fracVal: Int64 = 0
            var fracScale: Int64 = 1
            // 解析小数点后的部分（最多保留纳秒精度 9 位）
            if (pos < n && s[pos] == 46u8) {
                pos = pos + 1
                let fracStart = pos
                while (pos < n && isDigitRune(s[pos])) {
                    if (fracScale < 1000000000) {
                        fracVal = fracVal * 10 + digitValue(s[pos])
                        fracScale = fracScale * 10
                    }
                    pos = pos + 1
                }
                if (pos == fracStart) {
                    throw DateTimeParseException("Missing numeric fraction after '.'", text, Int32(pos))
                }
            }
            let rest = s[pos..n]
            // 识别单位后缀并确定每单位对应的纳秒数与后缀长度
            var unitNanos: Int64 = 0
            var unitLen: Int64 = 0
            if (rest.startsWith("µs") || rest.startsWith("μs") || rest.startsWith("us")) {
                unitNanos = 1000
                unitLen = 2
            } else if (rest.startsWith("ns")) {
                unitNanos = 1
                unitLen = 2
            } else if (rest.startsWith("ms")) {
                unitNanos = 1000000
                unitLen = 2
            } else if (rest.startsWith("s")) {
                unitNanos = 1000000000
                unitLen = 1
            } else if (rest.startsWith("m")) {
                unitNanos = 60000000000
                unitLen = 1
            } else if (rest.startsWith("h")) {
                unitNanos = 3600000000000
                unitLen = 1
            } else {
                throw DateTimeParseException("Invalid duration unit", text, Int32(pos))
            }
            totalNanos = totalNanos + intVal * unitNanos + fracVal * unitNanos / fracScale
            pos = pos + unitLen
        }
        return TimeDuration.ofNanos(totalNanos * sign)
    }
}
