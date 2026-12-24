// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/RelativeSize.java
// 逐行直译，保持上游校验语义与舍入行为（Math.round）。

package thumbnail4cj.geometry
import std.math.*

/// 相对封闭对象计算尺寸。
public class RelativeSize <: Size {
    private let scalingFactor: Float64

    /// 上游：scalingFactor 必须在 [0.0, 1.0] 闭区间。
    public init(scalingFactor: Float64) {
        if (scalingFactor < 0.0 || scalingFactor > 1.0) {
            throw IllegalArgumentException(
                "The scaling factor must be between 0.0d and 1.0d, inclusive."
            )
        }
        this.scalingFactor = scalingFactor
    }

    public func calculate(width: Int64, height: Int64): Dimension {
        if (width <= 0 || height <= 0) {
            throw IllegalArgumentException(
                "Width and height must be greater than 0."
            )
        }
        // 上游：(int)Math.round(width * scalingFactor)
        // Java Math.round(double) = floor(x + 0.5)（半值向上取整）
        let newWidth = Int64(floor(Float64(width) * scalingFactor + 0.5))
        let newHeight = Int64(floor(Float64(height) * scalingFactor + 0.5))
        Dimension(newWidth, newHeight)
    }

    public func toString(): String {
        "RelativeSize [scalingFactor=${scalingFactor}]"
    }
}
