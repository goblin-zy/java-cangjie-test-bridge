// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/AbsoluteSize.java
// 逐行直译，保持上游校验语义与异常文案。

package thumbnail4cj.geometry

/// 表示封闭对象应使用的绝对尺寸。
public class AbsoluteSize <: Size {
    private let size: Dimension

    /// 上游：AbsoluteSize(Dimension size)，null 检查由仓颉非空类型天然承担。
    public init(size: Dimension) {
        // 上游复制语义：new Dimension(size)
        this.size = Dimension(size.width, size.height)
    }

    /// 上游：AbsoluteSize(int width, int height)
    public init(width: Int64, height: Int64) {
        if (width <= 0 || height <= 0) {
            throw IllegalArgumentException("Width and height must be greater than 0.")
        }
        this.size = Dimension(width, height)
    }

    public func calculate(width: Int64, height: Int64): Dimension {
        if (width <= 0 || height <= 0) {
            throw IllegalArgumentException("Width and height must be greater than 0.")
        }
        // 上游：return new Dimension(size)（副本）
        Dimension(size.width, size.height)
    }

    public func toString(): String {
        "AbsoluteSize [width=${size.width}, height=${size.height}]"
    }
}
