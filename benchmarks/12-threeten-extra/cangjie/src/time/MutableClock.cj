package threeten4cj.time

/**
 * 可手动调整的时钟，常用于测试中控制"当前时间"。
 *
 * 对应 Java ThreeTen-Extra 的 {@code org.threeten.extra.MutableClock}。与本库多数不可变
 * 类型不同，本类是**可变**的：内部保存当前时刻 [Instant] 与时区 [ZoneId]，可通过设置时刻、
 * 时区或加上时间量来推进/回拨时间。
 *
 * 通过 [withZone] 得到的不同时区视图与本时钟**共享同一时刻**：对任一视图的更新都会反映到
 * 其他视图。
 */

/**
 * 共享的可变时刻持有对象。
 *
 * 两个 [MutableClock] 引用同一个 holder 时即共享更新；时钟的相等判定也基于 holder 的同一性。
 */
class InstantHolder {
    // 当前时刻
    var value: Instant
    // 身份标识，用于区分不同 holder 实例（引用同一性）
    let identity: Int64
    // 身份计数
    static var nextIdentity: Int64 = 1

    init(value: Instant) {
        this.value = value
        this.identity = InstantHolder.nextIdentity
        InstantHolder.nextIdentity = InstantHolder.nextIdentity + 1
    }

    func get(): Instant {
        return this.value
    }

    func set(value: Instant): Unit {
        this.value = value
    }
}

public class MutableClock <: ToString {

    // 共享的当前时刻持有对象
    let instantHolder: InstantHolder
    // 当前时区
    var currentZone: ZoneId

    init(holder: InstantHolder, zone: ZoneId) {
        this.instantHolder = holder
        this.currentZone = zone
    }

    /**
     * 按时刻与时区创建。
     * @param instant 初始时刻
     * @param zone 时区
     * @return 可变时钟
     */
    public static func of(instant: Instant, zone: ZoneId): MutableClock {
        return MutableClock(InstantHolder(instant), zone)
    }

    /**
     * 创建以当前时刻、UTC 时区初始化的时钟。
     * @return 可变时钟
     */
    public static func systemUTC(): MutableClock {
        return MutableClock(InstantHolder(Instant.now()), ZoneId.of("UTC"))
    }

    /**
     * 创建以当前时刻、系统默认时区初始化的时钟。
     * @return 可变时钟
     */
    public static func systemDefaultZone(): MutableClock {
        return MutableClock(InstantHolder(Instant.now()), ZoneId.systemDefault())
    }

    /**
     * 创建从历元起点（1970-01-01T00:00:00Z）、UTC 时区初始化的时钟。
     * @return 可变时钟
     */
    public static func epochUTC(): MutableClock {
        return MutableClock.of(Instant.ofEpochSecond(0), ZoneId.of("UTC"))
    }

    /**
     * 返回时区。
     * @return 时区
     */
    public func getZone(): ZoneId {
        return this.currentZone
    }

    /**
     * 返回当前时刻。
     * @return 时刻
     */
    public func instant(): Instant {
        return this.instantHolder.get()
    }

    /**
     * 返回当前时刻的历元毫秒。
     * @return 毫秒
     */
    public func millis(): Int64 {
        return this.instantHolder.get().toEpochMilli()
    }

    /**
     * 返回使用指定时区、与本时钟共享时刻更新的视图。
     * @param zone 新时区
     * @return 共享更新的时钟视图；时区相同时返回本对象
     */
    public func withZone(zone: ZoneId): MutableClock {
        if (zone.getId() == this.currentZone.getId()) {
            return this
        }
        return MutableClock(this.instantHolder, zone)
    }

    /**
     * 设置当前时刻。
     * @param instant 新时刻
     */
    public func setInstant(instant: Instant): Unit {
        this.instantHolder.set(instant)
    }

    /**
     * 设置时区。
     * @param zone 新时区
     */
    public func setZone(zone: ZoneId): Unit {
        this.currentZone = zone
    }

    /**
     * 将当前时刻加上指定时长。
     * @param duration 时长
     */
    public func addDuration(duration: TimeDuration): Unit {
        let updated = this.instantHolder.get().plusSeconds(duration.getSeconds()).plusNanos(Int64(duration.getNano()))
        this.instantHolder.set(updated)
    }

    /**
     * 将当前时刻加上指定秒数。
     * @param seconds 秒数，可为负
     */
    public func plusSeconds(seconds: Int64): Unit {
        this.instantHolder.set(this.instantHolder.get().plusSeconds(seconds))
    }

    /**
     * 将当前时刻加上指定毫秒数。
     * @param millis 毫秒数，可为负
     */
    public func plusMillis(millis: Int64): Unit {
        this.instantHolder.set(this.instantHolder.get().plusMillis(millis))
    }

    /**
     * 将当前时刻加上指定纳秒数。
     * @param nanos 纳秒数，可为负
     */
    public func plusNanos(nanos: Int64): Unit {
        this.instantHolder.set(this.instantHolder.get().plusNanos(nanos))
    }

    /**
     * 将当前时刻加上指定时间量。
     * @param amountToAdd 时间量
     * @throws DateTimeException 当相加结果不是 Instant 时
     */
    public func add(amountToAdd: TemporalAmount): Unit {
        let r = amountToAdd.addTo(this.instantHolder.get())
        match (r as Instant) {
            case Some(i) => this.instantHolder.set(i)
            case None => throw DateTimeException("Amount did not return an Instant")
        }
    }

    /**
     * 将当前时刻加上指定单位的数量。
     * @param amountToAdd 数量
     * @param unit 单位
     * @throws DateTimeException 当相加结果不是 Instant 时
     */
    public func add(amountToAdd: Int64, unit: TemporalUnit): Unit {
        let r = unit.addTo(this.instantHolder.get(), amountToAdd)
        match (r as Instant) {
            case Some(i) => this.instantHolder.set(i)
            case None => throw DateTimeException("Unit did not return an Instant")
        }
    }

    /**
     * 使用调整器设置当前时刻。
     * @param adjuster 调整器
     * @throws DateTimeException 当调整结果不是 Instant 时
     */
    public func set(adjuster: TemporalAdjuster): Unit {
        let r = adjuster.adjustInto(this.instantHolder.get())
        match (r as Instant) {
            case Some(i) => this.instantHolder.set(i)
            case None => throw DateTimeException("Adjuster did not return an Instant")
        }
    }

    /**
     * 设置指定字段的值。
     * @param field 字段
     * @param newValue 新值
     * @throws DateTimeException 当调整结果不是 Instant 时
     */
    public func set(field: TemporalField, newValue: Int64): Unit {
        let r = field.adjustInto(this.instantHolder.get(), newValue)
        match (r as Instant) {
            case Some(i) => this.instantHolder.set(i)
            case None => throw DateTimeException("Field did not return an Instant")
        }
    }

    /**
     * 判断两个时钟是否相等：仅当二者共享同一时刻持有对象且时区相同时才相等。
     * @param other 比较对象
     * @return 相等返回 true
     */
    public func equals(other: MutableClock): Bool {
        return this.instantHolder.identity == other.instantHolder.identity && this.currentZone.getId() == other.currentZone.getId()
    }

    /**
     * 返回哈希值，对本实例恒定。
     * @return 哈希值
     */
    public func hashCode(): Int64 {
        return this.instantHolder.identity ^ this.currentZone.hashCode()
    }

    /**
     * 返回文本表示。
     * @return 文本
     */
    public func toString(): String {
        return "MutableClock[" + this.instant().toString() + "," + this.currentZone.getId() + "]"
    }
}
