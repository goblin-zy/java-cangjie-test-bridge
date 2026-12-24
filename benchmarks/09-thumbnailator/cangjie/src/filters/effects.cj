// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/filters/
//   Transparency.java, Colorize.java, SwapDimensions.java, Canvas.java
//
// Notes:
// - Transparency.apply draws src with AlphaComposite(alpha) -> per-pixel
//   alpha *= factor, colors unchanged.
// - Colorize.apply draws src then fills the tint color with SRC_OVER over the
//   WHOLE image -> per-pixel source-over blend with (tintRGB, tintAlpha).
// - Canvas.apply: larger canvas, optional fill, position placement, optional
//   crop; crop=false enlarges canvas if the image exceeds given bounds.
// - Caption (text) is intentionally NOT ported: upstream draws text via
//   JDK Graphics2D+Fonts; Cangjie std has no font rasterizer. See roadmap:
//   caption over a caller-supplied pre-rendered text bitmap is the planned
//   substitute API.

package thumbnail4cj.filters

import thumbnail4cj.image.*
import thumbnail4cj.geometry.*
import thumbnail4cj.image.{packArgb, unpackA, unpackR, unpackG, unpackB}

/// 上游 Transparency：整体不透明度（每像素 alpha *= factor）。
public class Transparency <: ImageFilter {
    private let factor: Float64

    /// factor ∈ [0.0, 1.0]：0 完全透明，1 不变。
    public init(factor: Float64) {
        if (factor < 0.0 || factor > 1.0) {
            throw IllegalArgumentException(
                "The alpha must be between 0.0 and 1.0, inclusive."
            )
        }
        this.factor = factor
    }

    public func apply(img: Bitmap): Bitmap {
        let out = Bitmap(img.width, img.height)
        var y = 0
        while (y < img.height) {
            var x = 0
            while (x < img.width) {
                let c = img.getPixel(x, y)
                let a = Int64((Float64(unpackA(c)) * factor) + 0.5)
                out.setPixel(x, y, packArgb(clampByte(a), unpackR(c), unpackG(c), unpackB(c)))
                x += 1
            }
            y += 1
        }
        out
    }
}

/// 上游 Colorize：以指定颜色（RGB + alpha 不透明度）给图像加色调。
/// 语义 = 先画原图，再以 SRC_OVER 整幅填充 tint 色。
public class Colorize <: ImageFilter {
    private let r: UInt8
    private let g: UInt8
    private let b: UInt8
    private let tintAlpha: Float64

    /// color 各通道 + tint 不透明度 ∈ [0.0, 1.0]。
    public init(cr: UInt8, cg: UInt8, cb: UInt8, tintAlpha: Float64) {
        if (tintAlpha < 0.0 || tintAlpha > 1.0) {
            throw IllegalArgumentException(
                "The alpha must be between 0.0 and 1.0, inclusive."
            )
        }
        this.r = cr
        this.g = cg
        this.b = cb
        this.tintAlpha = tintAlpha
    }

    public func apply(img: Bitmap): Bitmap {
        let out = Bitmap(img.width, img.height)
        // tint alpha 与 tint 色的 alpha 通道相乘（上游 c 若带 alpha 则叠加）
        var y = 0
        while (y < img.height) {
            var x = 0
            while (x < img.width) {
                let d = img.getPixel(x, y)
                let da = Float64(unpackA(d)) / 255.0
                let keep = da * (1.0 - tintAlpha)
                let add = tintAlpha

                // 合成 alpha：da*(1-add) + add
                let aMix = da * (1.0 - add) + add
                let aIv = Int64(aMix * 255.0 + 0.5)

                out.setPixel(x, y, packArgb(
                    clampByte(aIv),
                    mixOver(unpackR(d), r, keep, add),
                    mixOver(unpackG(d), g, keep, add),
                    mixOver(unpackB(d), b, keep, add)
                ))
                x += 1
            }
            y += 1
        }
        out
    }
}

/// 上游 SwapDimensions：宽高互换（转置）。
public class SwapDimensions <: ImageFilter {
    public init() {}

    public static func getInstance(): SwapDimensions {
        SwapDimensions()
    }

    public func apply(img: Bitmap): Bitmap {
        let out = Bitmap(img.height, img.width)
        var y = 0
        while (y < img.height) {
            var x = 0
            while (x < img.width) {
                out.setPixel(y, x, img.getPixel(x, y))
                x += 1
            }
            y += 1
        }
        out
    }
}

/// 上游 Canvas：把图像放到 width x height 画布上，按 Position 摆放，
/// 空白处填 fillColor（None 且源无 alpha 时填黑）；crop=false 时画布可扩大。
public class CanvasFilter <: ImageFilter {
    private let width: Int64
    private let height: Int64
    private let position: Position
    private let crop: Bool
    private let fillColor: ?(UInt8, UInt8, UInt8, UInt8) // ARGB; None = 不填充

    public init(width: Int64, height: Int64, position: Position) {
        this.width = width
        this.height = height
        this.position = position
        this.crop = true
        this.fillColor = None
    }

    public init(width: Int64, height: Int64, position: Position, crop: Bool,
                fillColor: ?(UInt8, UInt8, UInt8, UInt8)) {
        this.width = width
        this.height = height
        this.position = position
        this.crop = crop
        this.fillColor = fillColor
    }

    public func apply(img: Bitmap): Bitmap {
        var widthToUse = width
        var heightToUse = height

        // 上游：crop=false 且图像超出画布时扩大画布
        if (!crop && img.width > widthToUse) {
            widthToUse = img.width
        }
        if (!crop && img.height > heightToUse) {
            heightToUse = img.height
        }

        let p = position.calculate(widthToUse, heightToUse, img.width, img.height, 0, 0, 0, 0)

        let out = Bitmap(widthToUse, heightToUse)

        // 填充：fillColor 指定则填色；None 且源全不透明则填黑（上游语义）
        match (fillColor) {
            case Some((fa, fr, fg, fb)) =>
                let fill = packArgb(fa, fr, fg, fb)
                var y = 0
                while (y < heightToUse) {
                    var x = 0
                    while (x < widthToUse) {
                        out.setPixel(x, y, fill)
                        x += 1
                    }
                    y += 1
                }
            case None =>
                fillIfNoAlpha(out, img.hasAlpha())
        }

        // blit 源图到 (p.x, p.y)（带边界裁剪；SRC_OVER 语义保留源 alpha）
        var y = 0
        while (y < img.height) {
            let ty = p.y + y
            if (ty < 0 || ty >= heightToUse) { y += 1; continue }
            var x = 0
            while (x < img.width) {
                let tx = p.x + x
                if (tx < 0 || tx >= widthToUse) { x += 1; continue }
                out.setPixel(tx, ty, img.getPixel(x, y))
                x += 1
            }
            y += 1
        }
        out
    }
}

// SRC_OVER per-channel mix with premultiplied keep/add weights.
func mixOver(dstC: UInt8, srcC: UInt8, keep: Float64, add: Float64): UInt8 {
    let v = Float64(dstC) * keep + Float64(srcC) * add
    let iv = Int64(v + 0.5)
    if (iv < 0) { return 0 } else if (iv > 255) { return 255 } else { return UInt8(iv) }
}

// Canvas helper: fill black when no fill color and source has no alpha channel.
func fillIfNoAlpha(canvas: Bitmap, hasAlpha: Bool): Unit {
    if (hasAlpha) { return }
    var y = 0
    while (y < canvas.height) {
        var x = 0
        while (x < canvas.width) {
            canvas.setPixel(x, y, packArgb(255, 0, 0, 0))
            x += 1
        }
        y += 1
    }
}

func clampByte(v: Int64): UInt8 {
    if (v < 0) { 0 } else if (v > 255) { 255 } else { UInt8(v) }
}
