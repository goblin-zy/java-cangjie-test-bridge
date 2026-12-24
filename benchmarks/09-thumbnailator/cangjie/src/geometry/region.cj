// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/Region.java + Coordinate.java
// Region：封闭对象内的矩形区域；Coordinate：区域左上角（上游用 Point，此处直用 Point）。

package thumbnail4cj.geometry

/// 封闭对象内部的矩形区域（上游 Region：x/y/width/height，均非负）。
public class Region {
    public let x: Int64
    public let y: Int64
    public let width: Int64
    public let height: Int64

    public init(x: Int64, y: Int64, width: Int64, height: Int64) {
        // 上游构造器校验：位置坐标与尺寸均须 >= 0
        if (x < 0 || y < 0) {
            throw IllegalArgumentException("Region position must be non-negative.")
        }
        if (width <= 0 || height <= 0) {
            throw IllegalArgumentException("Width and height must be greater than 0.")
        }
        this.x = x
        this.y = y
        this.width = width
        this.height = height
    }

    /// 上游：按所给 Position 与封闭尺寸计算 Region。
    /// （上游Region.position(...) 静态工厂，签名含 insets。）
    public static func position(
        pos: Position,
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Region {
        let p = pos.calculate(
            enclosingWidth, enclosingHeight, width, height,
            insetLeft, insetRight, insetTop, insetBottom
        )
        Region(p.x, p.y, width, height)
    }

    /// 上游 Region.getCoordinate()：区域左上角。
    public func coordinate(): Point {
        Point(x, y)
    }

    public func toString(): String {
        "Region [x=${x}, y=${y}, width=${width}, height=${height}]"
    }
}
