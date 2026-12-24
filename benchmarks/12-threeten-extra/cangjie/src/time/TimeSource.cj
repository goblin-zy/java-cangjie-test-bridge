package threeten4cj.time

/**
 * 时间源接口，提供当前时刻的获取能力。
 *
 * 通过抽象时间源，依赖"当前时间"的代码可以注入固定或可控的时间源（如 [MutableClock]），
 * 从而便于测试；生产环境可使用 [SystemTimeSource]。
 */
public interface TimeSource {
    /**
     * 返回时间源提供的当前时刻。
     * @return 当前时刻
     */
    func instant(): Instant

    /**
     * 返回时间源提供的当前 UTC 时刻。
     * @return 当前 UTC 时刻
     */
    func utcInstant(): UtcInstant {
        return UtcInstant.of(this.instant())
    }

    /**
     * 返回时间源提供的当前 TAI 时刻。
     * @return 当前 TAI 时刻
     */
    func taiInstant(): TaiInstant {
        return TaiInstant.of(this.instant())
    }
}

/**
 * 基于系统时钟的时间源实现，返回真实的当前时刻。
 */
public class SystemTimeSource <: TimeSource {
    /**
     * 返回系统时钟的当前时刻。
     * @return 当前时刻
     */
    public func instant(): Instant {
        return Instant.now()
    }
}
