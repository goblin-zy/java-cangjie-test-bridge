// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/Size.java
// (interface Size { Dimension calculate(int width, int height); })
//
// Java 的 java.awt.Dimension 以本仓颉记录类型替代（仅 width/height 语义）。

package thumbnail4cj.geometry

public struct Dimension {
    public var width: Int64
    public var height: Int64
    public init(width: Int64, height: Int64) {
        this.width = width
        this.height = height
    }
}

/// 上游 Size 接口：计算封闭对象内部对象的大小。
public interface Size {
    func calculate(width: Int64, height: Int64): Dimension
}
