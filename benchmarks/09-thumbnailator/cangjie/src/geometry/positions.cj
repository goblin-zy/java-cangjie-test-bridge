// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/geometry/Positions.java
// 上游 9 个方位枚举 → 仓颉独立 class（嵌套类不受支持，各类型为包内顶层）。

package thumbnail4cj.geometry

/// 上游 TOP_LEFT
public class TopLeft <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(insetLeft, insetTop)
    }
}

/// 上游 TOP_CENTER
public class TopCenter <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point((enclosingWidth / 2) - (width / 2), insetTop)
    }
}

/// 上游 TOP_RIGHT
public class TopRight <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(enclosingWidth - width - insetRight, insetTop)
    }
}

/// 上游 CENTER_LEFT
public class CenterLeft <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(insetLeft, (enclosingHeight / 2) - (height / 2))
    }
}

/// 上游 CENTER
public class Center <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point((enclosingWidth / 2) - (width / 2), (enclosingHeight / 2) - (height / 2))
    }
}

/// 上游 CENTER_RIGHT
public class CenterRight <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(enclosingWidth - width - insetRight, (enclosingHeight / 2) - (height / 2))
    }
}

/// 上游 BOTTOM_LEFT
public class BottomLeft <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(insetLeft, enclosingHeight - height - insetBottom)
    }
}

/// 上游 BOTTOM_CENTER
public class BottomCenter <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point((enclosingWidth / 2) - (width / 2), enclosingHeight - height - insetBottom)
    }
}

/// 上游 BOTTOM_RIGHT
public class BottomRight <: Position {
    public func calculate(
        enclosingWidth: Int64, enclosingHeight: Int64,
        width: Int64, height: Int64,
        insetLeft: Int64, insetRight: Int64,
        insetTop: Int64, insetBottom: Int64
    ): Point {
        Point(enclosingWidth - width - insetRight, enclosingHeight - height - insetBottom)
    }
}
