package threeten4cj.time

/**
 * UTC 时间尺度规则，负责 [Instant]、[UtcInstant]、[TaiInstant] 三者之间的换算，
 * 并维护闰秒信息。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.scale.UtcRules}。
 * 具体闰秒表由子类提供；默认通过 [system] 取得内置历史闰秒的系统实现。
 */
public open class UtcRules <: ToString {

    // ISO 历元（1970-01-01）对应的修正儒略日
    static let OFFSET_MJD_EPOCH: Int64 = 40587
    // TAI 历元（1958-01-01）对应的修正儒略日
    static let OFFSET_MJD_TAI: Int64 = 36204
    // 每天秒数
    static let SECS_PER_DAY: Int64 = 86400
    // 每秒纳秒数
    static let NANOS_PER_SECOND: Int64 = 1000000000

    /**
     * 返回系统默认 UTC 规则（内置历史闰秒表）。
     * @return 规则
     */
    public static func system(): UtcRules {
        return SystemUtcRules.INSTANCE
    }

    /**
     * 在系统规则中登记一个新的闰秒（正闰秒或负闰秒）。
     * @param mjDay 闰秒所在日的修正儒略日
     * @param leapAdjustment 闰秒调整（1 或 -1）
     */
    public static func registerLeapSecond(mjDay: Int64, leapAdjustment: Int32): Unit {
        SystemUtcRules.INSTANCE.register(mjDay, leapAdjustment)
    }

    public init() {}

    /**
     * 返回规则名称，由子类实现。
     * @return 名称
     * @throws UnsupportedTemporalTypeException 默认抛出
     */
    open public func getName(): String {
        throw UnsupportedTemporalTypeException("Subclass must implement getName")
    }

    /**
     * 返回指定日的闰秒调整，默认无闰秒（0）。
     * @param _mjDay 修正儒略日
     * @return 闰秒调整
     */
    open public func getLeapSecondAdjustment(_mjDay: Int64): Int32 {
        let _ = _mjDay
        return 0
    }

    /**
     * 返回指定日 TAI 相对 UTC 的偏移秒数，默认 10。
     * @param _mjDay 修正儒略日
     * @return 偏移秒数
     */
    open public func getTaiOffset(_mjDay: Int64): Int32 {
        let _ = _mjDay
        return 10
    }

    /**
     * 返回全部闰秒日期，默认空。
     * @return 修正儒略日数组
     */
    open public func getLeapSecondDates(): Array<Int64> {
        return []
    }

    /**
     * 校验修正儒略日与日内纳秒是否有效，闰秒当天上限相应增减。
     * @param mjDay 修正儒略日
     * @param nanoOfDay 日内纳秒
     * @throws DateTimeException 当日内纳秒越界时
     */
    public func validateModifiedJulianDay(mjDay: Int64, nanoOfDay: Int64): Unit {
        let leapSecs = Int64(this.getLeapSecondAdjustment(mjDay))
        let maxNanos = (SECS_PER_DAY + leapSecs) * NANOS_PER_SECOND
        if (nanoOfDay < 0 || nanoOfDay >= maxNanos) {
            throw DateTimeException("Nanosecond-of-day must be between 0 and " + maxNanos.toString() + " on date " + mjDay.toString())
        }
    }

    /**
     * 将 [UtcInstant] 转换为 [TaiInstant]，计入当日 TAI 偏移。
     * @param utcInstant UTC 时刻
     * @return TAI 时刻
     */
    public func convertToTai(utcInstant: UtcInstant): TaiInstant {
        let mjd = utcInstant.getModifiedJulianDay()
        let nod = utcInstant.getNanoOfDay()
        let taiUtcDaySeconds = (mjd - OFFSET_MJD_TAI) * SECS_PER_DAY
        let taiSecs = taiUtcDaySeconds + nod / NANOS_PER_SECOND + Int64(this.getTaiOffset(mjd))
        let nos = Int32(nod % NANOS_PER_SECOND)
        return TaiInstant.ofTaiSeconds(taiSecs, Int64(nos))
    }

    /**
     * 将 [TaiInstant] 转换为 [UtcInstant]，由子类实现。
     * @param _taiInstant TAI 时刻
     * @return UTC 时刻
     * @throws UnsupportedTemporalTypeException 默认抛出
     */
    open public func convertToUtc(_taiInstant: TaiInstant): UtcInstant {
        let _ = _taiInstant
        throw UnsupportedTemporalTypeException("Subclass must implement convertToUtc")
    }

    /**
     * 将 [UtcInstant] 转换为 UTC 时间线上的 [Instant]，闰秒最后 1000 秒段做压缩映射。
     * @param utcInstant UTC 时刻
     * @return UTC 时刻
     */
    public func convertToInstant(utcInstant: UtcInstant): Instant {
        let mjd = utcInstant.getModifiedJulianDay()
        let utcNanos = utcInstant.getNanoOfDay()
        let epochDay = mjd - OFFSET_MJD_EPOCH
        let epochSec = epochDay * SECS_PER_DAY
        let leapAdj = Int64(this.getLeapSecondAdjustment(mjd))
        // 闰秒处理段起点（一天最后 1000 秒，随闰秒调整）
        let startSlsNanos = (SECS_PER_DAY + leapAdj - 1000) * NANOS_PER_SECOND
        var slsNanos = utcNanos
        if (leapAdj != 0 && utcNanos >= startSlsNanos) {
            // 将闰秒段线性压缩回普通秒段
            slsNanos = utcNanos - leapAdj * (utcNanos - startSlsNanos) / 1000
        }
        return Instant.ofEpochSecond(epochSec + slsNanos / NANOS_PER_SECOND, slsNanos % NANOS_PER_SECOND)
    }

    /**
     * 将 [Instant] 转换为 [UtcInstant]，闰秒段做展开映射。
     * @param instant UTC 时刻
     * @return UTC 时刻
     */
    public func convertToUtc(instant: Instant): UtcInstant {
        let epochDay = floorDiv(instant.getEpochSecond(), SECS_PER_DAY)
        let mjd = epochDay + OFFSET_MJD_EPOCH
        let slsNanos = floorMod(instant.getEpochSecond(), SECS_PER_DAY) * NANOS_PER_SECOND + Int64(instant.getNano())
        let leapAdj = Int64(this.getLeapSecondAdjustment(mjd))
        let startSlsNanos = (SECS_PER_DAY + leapAdj - 1000) * NANOS_PER_SECOND
        var utcNanos = slsNanos
        if (leapAdj != 0 && slsNanos >= startSlsNanos) {
            // 将普通秒段线性展开为含闰秒的秒段
            utcNanos = startSlsNanos + ((slsNanos - startSlsNanos) * 1000) / (1000 - leapAdj)
        }
        return UtcInstant.ofModifiedJulianDay(mjd, utcNanos)
    }

    /**
     * 将 [TaiInstant] 转换为 [Instant]（经 UTC 表示中转）。
     * @param taiInstant TAI 时刻
     * @return UTC 时刻
     */
    public func convertToInstant(taiInstant: TaiInstant): Instant {
        return this.convertToInstant(this.convertToUtc(taiInstant))
    }

    /**
     * 将 [Instant] 转换为 [TaiInstant]（经 UTC 表示中转）。
     * @param instant UTC 时刻
     * @return TAI 时刻
     */
    public func convertToTai(instant: Instant): TaiInstant {
        return this.convertToTai(this.convertToUtc(instant))
    }

    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "UtcRules[" + this.getName() + "]"
    }
}

/**
 * 系统默认 UTC 规则，内置截至实现时的历史闰秒表。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.scale.SystemUtcRules}。单例实现。
 */
public class SystemUtcRules <: UtcRules {

    /** 单例。 */
    public static let INSTANCE: SystemUtcRules = SystemUtcRules()

    // 闰秒日期（修正儒略日）、累计 TAI 偏移、对应 TAI 整秒
    var dates: Array<Int64>
    var offsets: Array<Int32>
    var taiSeconds: Array<Int64>

    init() {
        super()
        this.dates = [41317, 41498, 41682, 42047, 42412, 42777, 43143, 43508, 43873,
            44238, 44785, 45150, 45515, 46246, 47160, 47891, 48256, 48803, 49168,
            49533, 50082, 50629, 51178, 53735, 54831, 56108, 57203, 57753]
        this.offsets = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
            25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37]
        this.taiSeconds = [441849610, 457488011, 473385612, 504921613, 536457614,
            567993615, 599616016, 631152017, 662688018, 694224019, 741484820,
            773020821, 804556822, 867715223, 946684824, 1009843225, 1041379226,
            1088640027, 1120176028, 1151712029, 1199145630, 1246406431, 1293840032,
            1514764833, 1609459234, 1719792035, 1814400036, 1861920037]
    }

    /**
     * 在有序 64 位数组上二分查找，未命中返回插入点编码的负值。
     * @param arr 有序数组
     * @param key 查找键
     * @return 命中返回下标，未命中返回 -(插入点)-1
     */
    func binarySearch(arr: Array<Int64>, key: Int64): Int64 {
        var low: Int64 = 0
        var high: Int64 = arr.size - 1
        while (low <= high) {
            let mid = (low + high) / 2
            let cmp = arr[mid]
            if (cmp < key) {
                low = mid + 1
            } else if (cmp > key) {
                high = mid - 1
            } else {
                return mid
            }
        }
        return -(low) - 1
    }

    /**
     * 计算某日在给定累计偏移下对应的 TAI 整秒。
     * @param mjDay 修正儒略日
     * @param offset 累计 TAI 偏移
     * @return TAI 整秒
     */
    func tai(mjDay: Int64, offset: Int32): Int64 {
        return (mjDay + 1 - 36204) * 86400 + Int64(offset)
    }

    /**
     * 返回追加一个 64 位元素后的新数组。
     * @param arr 原数组
     * @param v 新元素
     * @return 新数组
     */
    func append64(arr: Array<Int64>, v: Int64): Array<Int64> {
        let n = arr.size
        var r = Array<Int64>(n + 1, { _ => 0 })
        var i: Int64 = 0
        while (i < n) {
            r[i] = arr[i]
            i = i + 1
        }
        r[n] = v
        return r
    }

    /**
     * 返回追加一个 32 位元素后的新数组。
     * @param arr 原数组
     * @param v 新元素
     * @return 新数组
     */
    func append32(arr: Array<Int32>, v: Int32): Array<Int32> {
        let n = arr.size
        var r = Array<Int32>(n + 1, { _ => 0 })
        var i: Int64 = 0
        while (i < n) {
            r[i] = arr[i]
            i = i + 1
        }
        r[n] = v
        return r
    }

    /**
     * 登记新闰秒，仅允许追加到最后一个已配置闰秒之后。
     * @param mjDay 修正儒略日
     * @param leapAdjustment 调整（1 或 -1）
     * @throws IllegalArgumentException 当调整值非法、重复或日期不在末尾之后时
     */
    public func register(mjDay: Int64, leapAdjustment: Int32): Unit {
        if (leapAdjustment != -1 && leapAdjustment != 1) {
            throw IllegalArgumentException("Leap adjustment must be -1 or 1")
        }
        let pos = this.binarySearch(this.dates, mjDay)
        let currentAdj: Int32 = if (pos > 0) {
            this.offsets[pos] - this.offsets[pos - 1]
        } else {
            0
        }
        if (currentAdj == leapAdjustment) {
            return
        }
        if (mjDay <= this.dates[this.dates.size - 1]) {
            throw IllegalArgumentException("Date must be after the last configured leap second date")
        }
        let newOffset = this.offsets[this.offsets.size - 1] + leapAdjustment
        this.dates = this.append64(this.dates, mjDay)
        this.offsets = this.append32(this.offsets, newOffset)
        this.taiSeconds = this.append64(this.taiSeconds, this.tai(mjDay, newOffset))
    }

    /**
     * 返回规则名称 "System"。
     * @return 名称
     */
    public override func getName(): String {
        return "System"
    }

    /**
     * 返回指定日的闰秒调整（相邻累计偏移之差）。
     * @param mjDay 修正儒略日
     * @return 闰秒调整
     */
    public override func getLeapSecondAdjustment(mjDay: Int64): Int32 {
        let pos = this.binarySearch(this.dates, mjDay)
        return if (pos > 0) {
            this.offsets[pos] - this.offsets[pos - 1]
        } else {
            0
        }
    }

    /**
     * 返回指定日 TAI 相对 UTC 的累计偏移。
     * @param mjDay 修正儒略日
     * @return 偏移秒数
     */
    public override func getTaiOffset(mjDay: Int64): Int32 {
        let pos0 = this.binarySearch(this.dates, mjDay)
        let pos: Int64 = if (pos0 < 0) {
            -pos0 - 1
        } else {
            pos0
        }
        return if (pos > 0) {
            this.offsets[pos - 1]
        } else {
            10
        }
    }

    /**
     * 返回全部闰秒日期。
     * @return 修正儒略日数组
     */
    public override func getLeapSecondDates(): Array<Int64> {
        // 返回内部数组的副本，避免外部修改破坏闰秒表
        return Array<Int64>(this.dates.size, { i => this.dates[i] })
    }

    /**
     * 返回最近一个已配置闰秒日期。
     * @return 修正儒略日
     */
    public func getNewestDate(): Int64 {
        return this.dates[this.dates.size - 1]
    }

    /**
     * 将 [TaiInstant] 转换为 [UtcInstant]，定位闰秒区间并处理闰秒当天的额外一秒。
     * @param taiInstant TAI 时刻
     * @return UTC 时刻
     */
    public override func convertToUtc(taiInstant: TaiInstant): UtcInstant {
        let pos0 = this.binarySearch(this.taiSeconds, taiInstant.getTaiSeconds())
        var pos: Int64 = if (pos0 >= 0) {
            pos0
        } else {
            -pos0 - 2
        }
        let taiOffset: Int32 = if (pos >= 0) {
            this.offsets[pos]
        } else {
            10
        }
        let adjustedTaiSecs = taiInstant.getTaiSeconds() - Int64(taiOffset)
        var mjd = floorDiv(adjustedTaiSecs, 86400) + 36204
        var nod = floorMod(adjustedTaiSecs, 86400) * 1000000000 + Int64(taiInstant.getNano())
        let mjdNextRegionStart: Int64 = if (pos + 1 < this.dates.size) {
            this.dates[pos + 1] + 1
        } else {
            Int64.Max
        }
        // 落在下一闰秒区间起点时，回退一天并将该秒表示为当天闰秒
        if (mjd == mjdNextRegionStart) {
            mjd = mjd - 1
            nod = 86400 * 1000000000 + (nod / 1000000000) * 1000000000 + nod % 1000000000
        }
        return UtcInstant.ofModifiedJulianDay(mjd, nod)
    }
}
