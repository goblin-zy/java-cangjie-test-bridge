// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/Position.java
// 上游 Position 接口 + java.awt.Point（以本仓颉记录类型替代）。

package thumbnail4cj.geometry

public struct Point {
    public var x: Int64
    public var y: Int64
    public init(x: Int64, y: Int64) {
        this.x = x
        this.y = y
    }
}

/// 计算封闭对象内部对象的摆放位置。
public interface Position {
    func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point
}
