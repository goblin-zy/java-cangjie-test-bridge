// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/filters/Watermark.java
// + Canvas.java (部分：加边画布，demo 与 asBitmap 用途常用)
//
// Upstream draws watermark with AlphaComposite.SRC_OVER at given opacity.
// The port implements source-over alpha blending per pixel with the same math:
// out = wm * (wmA * opacity) + dst * (1 - wmA * opacity), premultiplied over 8-bit.

package thumbnail4cj.filters

import thumbnail4cj.image.*
import thumbnail4cj.geometry.*
import thumbnail4cj.image.{packArgb, unpackA, unpackR, unpackG, unpackB}

/// 上游 Watermark：按 Position 把水印图叠加到图上，opacity ∈ [0.0, 1.0]。
public class Watermark <: ImageFilter {
    private let position: Position
    private let watermarkImg: Bitmap
    private let opacity: Float64
    private let insets: Int64

    public init(position: Position, watermarkImg: Bitmap, opacity: Float64) {
        this.position = position
        this.watermarkImg = watermarkImg
        this.opacity = opacity
        this.insets = 0
    }

    /// 上游带 insets 的构造。
    public init(position: Position, watermarkImg: Bitmap, opacity: Float64, insets: Int64) {
        this.position = position
        this.watermarkImg = watermarkImg
        this.opacity = opacity
        this.insets = insets
    }

    public func apply(img: Bitmap): Bitmap {
        let width = img.width
        let height = img.height

        let out = Bitmap(width, height)

        let wmW = watermarkImg.width
        let wmH = watermarkImg.height

        let p = position.calculate(width, height, wmW, wmH, insets, insets, insets, insets)

        // copy base image
        var y = 0
        while (y < height) {
            var x = 0
            while (x < width) {
                out.setPixel(x, y, img.getPixel(x, y))
                x += 1
            }
            y += 1
        }

        // source-over composite watermark at (p.x, p.y), clipped to bounds
        let effA = opacity // applied against watermark alpha
        var wy = 0
        while (wy < wmH) {
            let ty = p.y + wy
            if (ty < 0 || ty >= height) { wy += 1; continue }
            var wx = 0
            while (wx < wmW) {
                let tx = p.x + wx
                if (tx < 0 || tx >= width) { wx += 1; continue }

                let dstC = out.getPixel(tx, ty)
                let wmC = watermarkImg.getPixel(wx, wy)

                // wmA_eff = wm_alpha/255 * opacity
                let wa = Float64(unpackA(wmC)) / 255.0 * effA
                if (wa <= 0.0) { wx += 1; continue }
                let keep = 1.0 - wa

                func mix(d: UInt8, w: UInt8): UInt8 {
                    let v = Float64(d) * keep + Float64(w) * wa
                    let iv = Int64(v + 0.5)
                    if (iv < 0) { return 0 } else if (iv > 255) { return 255 } else { return UInt8(iv) }
                }

                // resulting alpha: max-type SRC_OVER: da*(1-wa) + wa*255
                let aMix = Float64(unpackA(dstC)) * keep + 255.0 * wa
                let aIv = Int64(aMix + 0.5)
                let aOut: UInt8 = if (aIv < 0) { 0 } else if (aIv > 255) { 255 } else { UInt8(aIv) }

                out.setPixel(tx, ty, packArgb(
                    aOut,
                    mix(unpackR(dstC), unpackR(wmC)),
                    mix(unpackG(dstC), unpackG(wmC)),
                    mix(unpackB(dstC), unpackB(wmC))
                ))
                wx += 1
            }
            wy += 1
        }
        out
    }
}
