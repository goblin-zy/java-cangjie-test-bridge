package threeten4cj.time

/**
 * 日期时间的格式化与解析器，按模式（pattern）在时间对象与字符串之间转换。
 *
 * 对应 Java 的 {@code java.time.format.DateTimeFormatter}。格式化支持常见模式字母
 * （年、月、日、时、分、秒、小数秒、上下午、纪元、星期、偏移、时区等）以及单引号
 * 包裹的字面量；模式中出现不支持的字母会在创建时抛出 {@code IllegalArgumentException}。
 * 解析目前仅支持 ISO 本地日期、本地时间、本地日期时间三类模式，且严格校验分隔符与
 * 尾部字符。类为不可变类型，模式在创建后固定。
 */
public class DateTimeFormatter {

    // 格式模式
    var pattern: String

    init(pattern: String) {
        validatePattern(pattern)
        this.pattern = pattern
    }

    /**
     * 按模式创建格式化器。
     * @param pattern 模式字符串
     * @return 对应的格式化器
     * @throws IllegalArgumentException 当模式含未知字母或引号不配对时
     */
    public static func ofPattern(pattern: String): DateTimeFormatter {
        return DateTimeFormatter(pattern)
    }

    /** ISO 本地日期，如 {@code 2026-09-27}。 */
    public static let ISO_LOCAL_DATE: DateTimeFormatter = DateTimeFormatter("yyyy-MM-dd")
    /** ISO 本地时间，如 {@code 10:15:30}（秒与小数为零时省略）。 */
    public static let ISO_LOCAL_TIME: DateTimeFormatter = DateTimeFormatter("HH:mm:ss")
    /** ISO 本地日期时间，如 {@code 2026-09-27T10:15:30}。 */
    public static let ISO_LOCAL_DATE_TIME: DateTimeFormatter = DateTimeFormatter("yyyy-MM-dd'T'HH:mm:ss")
    /** ISO 时刻，如 {@code 2026-09-27T10:15:30Z}。 */
    public static let ISO_INSTANT: DateTimeFormatter = DateTimeFormatter("yyyy-MM-dd'T'HH:mm:ss'Z'")
    /** ISO 偏移日期时间。 */
    public static let ISO_OFFSET_DATE_TIME: DateTimeFormatter = DateTimeFormatter("yyyy-MM-dd'T'HH:mm:ssXXX")
    /** ISO 带时区日期时间。 */
    public static let ISO_ZONED_DATE_TIME: DateTimeFormatter = DateTimeFormatter("yyyy-MM-dd'T'HH:mm:ssXXX'['VV']'")
    /** 基础 ISO 日期（无分隔符），如 {@code 20260927}。 */
    public static let BASIC_ISO_DATE: DateTimeFormatter = DateTimeFormatter("yyyyMMdd")

    //-------------------------------------------------------------------------
    // 模式校验

    /**
     * 判断字节是否为 ASCII 字母。
     */
    static func isAsciiLetter(ch: UInt8): Bool {
        return (ch >= 65 && ch <= 90) || (ch >= 97 && ch <= 122)
    }

    /**
     * 判断模式字母是否受支持。
     * 支持：G 纪元、y 年、M 月、d 日、H 24 小时制、h 12 小时制、m 分、s 秒、
     * S 小数秒、a 上下午、E 星期、X/x 偏移、Z 偏移、V 时区。
     */
    static func isSupportedPattern(ch: UInt8): Bool {
        return ch == 71 || ch == 121 || ch == 77 || ch == 100 || ch == 72 || ch == 104 ||
            ch == 109 || ch == 115 || ch == 83 || ch == 97 || ch == 69 || ch == 88 ||
            ch == 120 || ch == 90 || ch == 86
    }

    /**
     * 校验模式：引号外出现未知字母即抛异常，并检查单引号是否配对。
     */
    static func validatePattern(pattern: String): Unit {
        var inQuote = false
        var i: Int64 = 0
        while (i < pattern.size) {
            let ch = pattern[i]
            if (ch == 39) {
                // 引号内两个连续单引号表示一个单引号字面量
                if (inQuote && i + 1 < pattern.size && pattern[i + 1] == 39) {
                    i = i + 2
                    continue
                }
                inQuote = !inQuote
                i = i + 1
                continue
            }
            if (!inQuote && isAsciiLetter(ch) && !isSupportedPattern(ch)) {
                throw IllegalArgumentException("Unknown pattern letter: " + pattern[i..(i + 1)])
            }
            i = i + 1
        }
        if (inQuote) {
            throw IllegalArgumentException("Pattern ends with an unmatched quote")
        }
    }

    //-------------------------------------------------------------------------
    // 格式化

    /**
     * 将时间对象格式化为字符串。
     * @param temporal 待格式化的时间对象
     * @return 格式化文本
     * @throws DateTimeException 当对象缺少模式所需字段时
     */
    public func format(temporal: TemporalAccessor): String {
        // Instant 不支持日历字段，统一按 UTC 转换后渲染
        var target: TemporalAccessor = temporal
        match (temporal as Instant) {
            case Some(inst) =>
                target = ZonedDateTime.ofInstant(inst, ZoneId.of("Z"))
            case None => ()
        }
        if (this.pattern == "HH:mm:ss") {
            return this.formatIsoLocalTime(target)
        }
        var result = ""
        var i: Int64 = 0
        while (i < this.pattern.size) {
            let ch = this.pattern[i]
            if (ch == 39) {
                // 单引号字面量
                if (i + 1 < this.pattern.size && this.pattern[i + 1] == 39) {
                    result = result + "'"
                    i = i + 2
                    continue
                }
                i = i + 1
                var lit = ""
                while (i < this.pattern.size && this.pattern[i] != 39) {
                    lit = lit + this.pattern[i..(i + 1)]
                    i = i + 1
                }
                if (i >= this.pattern.size) {
                    throw IllegalArgumentException("Pattern has an unmatched quote")
                }
                i = i + 1
                result = result + lit
                continue
            }
            if (isAsciiLetter(ch)) {
                var count: Int64 = 0
                var j = i
                while (j < this.pattern.size && this.pattern[j] == ch) {
                    count = count + 1
                    j = j + 1
                }
                result = result + this.formatField(target, ch, count)
                i = j
                continue
            }
            result = result + this.pattern[i..(i + 1)]
            i = i + 1
        }
        return result
    }

    /**
     * 渲染单个模式字段。
     * @param temporal 时间对象
     * @param ch 模式字母
     * @param count 字母连续出现次数（宽度）
     * @return 字段文本
     */
    func formatField(temporal: TemporalAccessor, ch: UInt8, count: Int64): String {
        if (ch == 121) {
            return this.formatYear(temporal, count)
        }
        if (ch == 77) {
            return padNumber(temporal.getLong(ChronoField.MONTH_OF_YEAR), count)
        }
        if (ch == 100) {
            return padNumber(temporal.getLong(ChronoField.DAY_OF_MONTH), count)
        }
        if (ch == 72) {
            return padNumber(temporal.getLong(ChronoField.HOUR_OF_DAY), count)
        }
        if (ch == 104) {
            var h = temporal.getLong(ChronoField.HOUR_OF_AMPM)
            if (h == 0) { h = 12 }
            return padNumber(h, count)
        }
        if (ch == 109) {
            return padNumber(temporal.getLong(ChronoField.MINUTE_OF_HOUR), count)
        }
        if (ch == 115) {
            return padNumber(temporal.getLong(ChronoField.SECOND_OF_MINUTE), count)
        }
        if (ch == 83) {
            return this.formatFraction(temporal.getLong(ChronoField.NANO_OF_SECOND), count)
        }
        if (ch == 97) {
            let h = temporal.getLong(ChronoField.HOUR_OF_DAY)
            return if (h < 12) { "AM" } else { "PM" }
        }
        if (ch == 71) {
            let era = temporal.getLong(ChronoField.ERA)
            return if (era == 1) { "AD" } else { "BC" }
        }
        if (ch == 69) {
            let dow = temporal.getLong(ChronoField.DAY_OF_WEEK)
            return padNumber(dow, if (count < 3) { count } else { 1 })
        }
        if (ch == 88 || ch == 120 || ch == 90) {
            return this.formatOffset(temporal, ch, count)
        }
        if (ch == 86) {
            return this.formatZoneId(temporal, count)
        }
        throw IllegalArgumentException("Unknown pattern letter: " + ch.toString())
    }

    /**
     * 渲染年份：两位取年后两位，一位不补零，其余按宽度补零，负年前置减号。
     */
    func formatYear(temporal: TemporalAccessor, count: Int64): String {
        let year = temporal.getLong(ChronoField.YEAR)
        if (count == 2) {
            let yy = year % 100
            let abs = if (yy < 0) { -yy } else { yy }
            return padNumber(abs, 2)
        }
        if (count == 1) {
            return year.toString()
        }
        var neg = ""
        var y = year
        if (y < 0) {
            neg = "-"
            y = -y
        }
        var s = y.toString()
        while (Int64(s.size) < count) {
            s = "0" + s
        }
        return neg + s
    }

    /**
     * 渲染小数秒，按 count（1-9）输出相应位数。
     */
    func formatFraction(nano: Int64, count: Int64): String {
        if (count < 1 || count > 9) {
            throw IllegalArgumentException("Fraction pattern count must be between 1 and 9")
        }
        var div: Int64 = 1
        var k: Int64 = 0
        while (k < 9 - count) {
            div = div * 10
            k = k + 1
        }
        return padNumber(nano / div, count)
    }

    /**
     * 读取对象的总偏移秒数；无偏移字段时尝试从带时区日期时间获取，否则视为零。
     */
    func totalOffsetSeconds(temporal: TemporalAccessor): Int32 {
        if (temporal.isSupported(ChronoField.OFFSET_SECONDS)) {
            return Int32(temporal.getLong(ChronoField.OFFSET_SECONDS))
        }
        match (temporal as ZonedDateTime) {
            case Some(z) => return z.getOffset().getTotalSeconds()
            case None => ()
        }
        return 0
    }

    /**
     * 渲染偏移：X 零偏移为 Z，x/Z 零偏移为数值形式，其余按宽度输出。
     */
    func formatOffset(temporal: TemporalAccessor, ch: UInt8, count: Int64): String {
        let total = this.totalOffsetSeconds(temporal)
        if (total == 0 && ch == 88) {
            return "Z"
        }
        let neg = total < 0
        let abs = if (neg) { -total } else { total }
        let sign = if (neg) { "-" } else { "+" }
        let hh = abs / 3600
        let mm = (abs % 3600) / 60
        let ss = abs % 60
        if (ch == 90) {
            return sign + padNumber(Int64(hh), 2) + padNumber(Int64(mm), 2)
        }
        let c = if (count <= 0) { 3 } else { count }
        if (c == 1) {
            if (mm == 0 && ss == 0) {
                return sign + padNumber(Int64(hh), 2)
            }
            return sign + padNumber(Int64(hh), 2) + ":" + padNumber(Int64(mm), 2)
        }
        if (c == 2) {
            return sign + padNumber(Int64(hh), 2) + padNumber(Int64(mm), 2)
        }
        if (c == 3) {
            return sign + padNumber(Int64(hh), 2) + ":" + padNumber(Int64(mm), 2)
        }
        if (c == 4) {
            return sign + padNumber(Int64(hh), 2) + padNumber(Int64(mm), 2) + padNumber(Int64(ss), 2)
        }
        return sign + padNumber(Int64(hh), 2) + ":" + padNumber(Int64(mm), 2) + ":" +
            padNumber(Int64(ss), 2)
    }

    /**
     * 渲染时区标识（VV）：优先取带时区日期时间的时区，否则用偏移标识。
     */
    func formatZoneId(temporal: TemporalAccessor, count: Int64): String {
        if (count != 2) {
            throw IllegalArgumentException("Pattern letter V must be used with count 2")
        }
        match (temporal as ZonedDateTime) {
            case Some(z) => return z.getZone().getId()
            case None => ()
        }
        if (temporal.isSupported(ChronoField.OFFSET_SECONDS)) {
            return ZoneOffset.ofTotalSeconds(Int32(temporal.getLong(ChronoField.OFFSET_SECONDS))).getId()
        }
        throw DateTimeException("Unable to extract a time-zone identifier")
    }

    /**
     * 按 ISO 本地时间格式化：秒与纳秒均为零时省略秒；小数部分去掉末尾零。
     */
    func formatIsoLocalTime(temporal: TemporalAccessor): String {
        let hour = temporal.get(ChronoField.HOUR_OF_DAY)
        let minute = temporal.get(ChronoField.MINUTE_OF_HOUR)
        let second = temporal.get(ChronoField.SECOND_OF_MINUTE)
        let nano = temporal.get(ChronoField.NANO_OF_SECOND)
        var result = ""
        if (hour < 10) { result = result + "0" }
        result = result + hour.toString() + ":"
        if (minute < 10) { result = result + "0" }
        result = result + minute.toString()
        if (second > 0 || nano > 0) {
            result = result + ":"
            if (second < 10) { result = result + "0" }
            result = result + second.toString()
            if (nano > 0) {
                var ns = nano
                var digits: Int32 = 9
                while (ns % 10 == 0) {
                    ns = ns / 10
                    digits = digits - 1
                }
                result = result + "."
                let nsStr = ns.toString()
                var leading = digits - Int32(nsStr.size)
                while (leading > 0) {
                    result = result + "0"
                    leading = leading - 1
                }
                result = result + nsStr
            }
        }
        return result
    }

    //-------------------------------------------------------------------------
    // 解析

    /**
     * 将字符串解析为时间对象。
     * @param text 待解析文本
     * @return 解析得到的时间对象
     * @throws DateTimeParseException 当模式不支持或文本不合法时
     */
    public func parse(text: String): TemporalAccessor {
        if (this.pattern == "yyyy-MM-dd") {
            return this.parseLocalDate(text)
        }
        if (this.pattern == "HH:mm:ss") {
            return this.parseLocalTime(text)
        }
        if (this.pattern == "yyyy-MM-dd'T'HH:mm:ss") {
            return this.parseLocalDateTime(text)
        }
        throw DateTimeParseException("Cannot parse text with pattern: " + this.pattern, text, 0)
    }

    /**
     * 解析 {@code yyyy-MM-dd} 日期，严格校验长度与分隔符。
     */
    func parseLocalDate(text: String): LocalDate {
        if (text.size != 10) {
            throw DateTimeParseException("Text must contain 10 characters", text, 0)
        }
        if (text[4] != 45 || text[7] != 45) {
            throw DateTimeParseException("Invalid date separator, expected '-'", text, 4)
        }
        let year = this.parseInt(text, 0, 4)
        let month = this.parseInt(text, 5, 7)
        let day = this.parseInt(text, 8, 10)
        return LocalDate.of(year, month, day)
    }

    /**
     * 解析 {@code HH:mm:ss} 时间，严格校验分隔符，可含小数点后纳秒，拒绝尾部字符。
     */
    func parseLocalTime(text: String): LocalTime {
        if (text.size < 8) {
            throw DateTimeParseException("Text too short", text, 0)
        }
        if (text[2] != 58 || text[5] != 58) {
            throw DateTimeParseException("Invalid time separator, expected ':'", text, 2)
        }
        let hour = this.parseInt(text, 0, 2)
        let minute = this.parseInt(text, 3, 5)
        let second = this.parseInt(text, 6, 8)
        var nano: Int32 = 0
        if (text.size > 8) {
            if (text[8] != 46) {
                throw DateTimeParseException("Expected decimal point after second", text, 8)
            }
            let fracLen = text.size - 9
            if (fracLen < 1) {
                throw DateTimeParseException("Missing fraction digits", text, 9)
            }
            if (fracLen > 9) {
                throw DateTimeParseException("Too many fraction digits", text, 9)
            }
            var i: Int64 = 9
            while (i < text.size) {
                let ch = text[i]
                if (ch < 48 || ch > 57) {
                    throw DateTimeParseException("Invalid fraction digit", text, Int32(i))
                }
                i = i + 1
            }
            nano = this.parseNano(text, 9)
        }
        return LocalTime.of(hour, minute, second, nano)
    }

    /**
     * 解析 ISO 本地日期时间，以 T 分隔日期与时间，两部分均严格校验。
     */
    func parseLocalDateTime(text: String): LocalDateTime {
        let tIndex = this.indexOf(text, 84)
        if (tIndex < 0) {
            throw DateTimeParseException("Cannot parse text, missing 'T'", text, 0)
        }
        let datePart = text[0..tIndex]
        let timePart = text[(tIndex + 1)..text.size]
        let date = this.parseLocalDate(datePart)
        let time = this.parseLocalTime(timePart)
        return LocalDateTime.of(date, time)
    }

    /**
     * 从字符串指定区间解析整数，区间内必须全部为数字。
     */
    func parseInt(text: String, start: Int64, end: Int64): Int32 {
        var result: Int32 = 0
        var i = start
        while (i < end) {
            let ch = text[i]
            if (ch < 48 || ch > 57) {
                throw DateTimeParseException("Cannot parse number", text, Int32(i))
            }
            result = result * 10 + (Int32(ch) - 48)
            i = i + 1
        }
        return result
    }

    /**
     * 解析小数点后的纳秒：读取有效数字位，再后补零到 9 位。
     */
    func parseNano(text: String, start: Int64): Int32 {
        var result: Int32 = 0
        var i = start
        var digits = 0
        while (i < text.size && digits < 9) {
            let ch = text[i]
            if (ch < 48 || ch > 57) {
                break
            }
            result = result * 10 + (Int32(ch) - 48)
            i = i + 1
            digits = digits + 1
        }
        while (digits < 9) {
            result = result * 10
            digits = digits + 1
        }
        return result
    }

    /**
     * 返回目标 ASCII 字符在字符串中首次出现的下标，未找到返回 -1。
     */
    func indexOf(text: String, target: Byte): Int64 {
        var i: Int64 = 0
        while (i < text.size) {
            if (text[i] == target) {
                return i
            }
            i = i + 1
        }
        return -1
    }

    /**
     * 将非负整数按宽度补零（已超过宽度时不截断）。
     */
    static func padNumber(v: Int64, count: Int64): String {
        let s = v.toString()
        if (count <= 1) {
            return s
        }
        var neg = ""
        var digits = s
        if (s.startsWith("-")) {
            neg = "-"
            digits = s[1..s.size]
        }
        var result = digits
        while (Int64(result.size) < count) {
            result = "0" + result
        }
        return neg + result
    }
}
