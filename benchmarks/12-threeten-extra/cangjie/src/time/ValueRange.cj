package threeten4cj.time

/**
 * 时间字段取值范围
 * 对应 java.time.temporal.ValueRange
 *
 * 表示时间字段的最小和最大取值范围，支持可变范围（如2月的天数）。
 */
public class ValueRange <: ToString {

    var minSmallest: Int64 = 0
    var minLargest: Int64 = 0
    var maxSmallest: Int64 = 0
    var maxLargest: Int64 = 0

    /**
     * 创建固定范围
     */
    public static func of(min: Int64, max: Int64): ValueRange {
        return ValueRange(min, min, max, max)
    }

    /**
     * 创建可变范围（最小值固定，最大值可变）
     */
    public static func of(min: Int64, maxSmallest: Int64, maxLargest: Int64): ValueRange {
        return ValueRange(min, min, maxSmallest, maxLargest)
    }

    /**
     * 创建完全可变范围
     */
    public static func of(minSmallest: Int64, minLargest: Int64, maxSmallest: Int64, maxLargest: Int64): ValueRange {
        return ValueRange(minSmallest, minLargest, maxSmallest, maxLargest)
    }

    init(minSmallest: Int64, minLargest: Int64, maxSmallest: Int64, maxLargest: Int64) {
        if (minSmallest > minLargest) {
            throw IllegalArgumentException("Minimum value must be less than or equal to largest minimum")
        }
        if (maxSmallest > maxLargest) {
            throw IllegalArgumentException("Smallest maximum value must be less than or equal to largest maximum")
        }
        if (minLargest > maxSmallest) {
            throw IllegalArgumentException("Largest minimum value must be less than or equal to smallest maximum")
        }
        this.minSmallest = minSmallest
        this.minLargest = minLargest
        this.maxSmallest = maxSmallest
        this.maxLargest = maxLargest
    }

    /**
     * 获取最小值
     */
    public func getMinimum(): Int64 {
        return this.minSmallest
    }

    /**
     * 获取最大的最小值
     */
    public func getLargestMinimum(): Int64 {
        return this.minLargest
    }

    /**
     * 获取最小的最大值
     */
    public func getSmallestMaximum(): Int64 {
        return this.maxSmallest
    }

    /**
     * 获取最大值
     */
    public func getMaximum(): Int64 {
        return this.maxLargest
    }

    /**
     * 检查范围是否固定（最小值和最大值都不变）
     */
    public func isFixed(): Bool {
        return this.minSmallest == this.minLargest && this.maxSmallest == this.maxLargest
    }

    /**
     * 检查值是否在 int 范围内
     */
    public func isIntValue(): Bool {
        return this.minSmallest >= -2147483648 && this.maxLargest <= 2147483647
    }

    /**
     * 检查值是否在有效范围内
     * @param value 要检查的值
     * @return 如果有效返回 true
     */
    public func isValidValue(value: Int64): Bool {
        return value >= this.minSmallest && value <= this.maxLargest
    }

    /**
     * 检查值是否在有效范围内（int 值）
     */
    public func isValidIntValue(value: Int64): Bool {
        return this.isIntValue() && this.isValidValue(value)
    }

    /**
     * 验证值是否有效，无效则抛出异常
     * @param value 要验证的值
     * @param field 时间字段（用于异常消息）
     * @return 验证后的值
     */
    public func checkValidValue(value: Int64, field: TemporalField): Int64 {
        if (!this.isValidValue(value)) {
            throw DateTimeException("Invalid value for " + field.name() + " (valid values " + this.toString() + "): " + value.toString())
        }
        return value
    }

    /**
     * 验证 int 值是否有效
     */
    public func checkValidIntValue(value: Int64, field: TemporalField): Int32 {
        if (!this.isValidIntValue(value)) {
            throw DateTimeException("Invalid int value for " + field.name() + " (valid values " + this.toString() + "): " + value.toString())
        }
        return Int32(value)
    }

    /**
     * 转换为字符串
     */
    public func toString(): String {
        var result = this.minSmallest.toString()
        if (this.minSmallest != this.minLargest) {
            result = result + "/" + this.minLargest.toString()
        }
        result = result + " - " + this.maxSmallest.toString()
        if (this.maxSmallest != this.maxLargest) {
            result = result + "/" + this.maxLargest.toString()
        }
        return result
    }
}
