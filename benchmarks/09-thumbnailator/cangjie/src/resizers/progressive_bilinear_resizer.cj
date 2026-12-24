// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/ProgressiveBilinearResizer.java
//
// The progressive 2x recursion skeleton is ported line-by-line (including the
// two upstream FIXME truncation semantics and Math.max(1, ...) guards).
// Each intermediate drawImage step is performed by the hand-written bilinear
// kernel operating on the top-left region of the temporary image, matching
// upstream's g.drawImage(temp, 0,0,cw,ch, 0,0,cw*2,ch*2, null) semantics.

package thumbnail4cj.resizers

import thumbnail4cj.image.*

public class ProgressiveBilinearResizer <: AbstractResizer {
    private let bilinearResizer: BilinearResizer

    public init() {
        super(Rendering.Bilinear)
        this.bilinearResizer = BilinearResizer()
    }

    protected override func resizeChecked(srcImage: Bitmap, destImage: Bitmap): Unit {
        var currentWidth = srcImage.width
        var currentHeight = srcImage.height

        let targetWidth = destImage.width
        let targetHeight = destImage.height

        // Upstream: only progress when BOTH dimensions are >= 2x target.
        if ((targetWidth * 2 >= currentWidth) && (targetHeight * 2 >= currentHeight)) {
            bilinearResizer.resize(srcImage, destImage)
            return
        }

        // Upstream: from target size, double each dimension until reaching original.
        var startWidth = targetWidth
        var startHeight = targetHeight
        while (startWidth < currentWidth && startHeight < currentHeight) {
            startWidth *= 2
            startHeight *= 2
        }

        // FIXME upstream: should have been rounded rather than truncated (kept).
        currentWidth = startWidth / 2
        currentHeight = startHeight / 2

        // Upstream special case: max(1, ...) when target dimension is 1.
        let firstW = maxInt64(1, currentWidth)
        let firstH = maxInt64(1, currentHeight)

        // First resize step: src -> temp(firstW x firstH), bilinear over full source.
        var temp = Bitmap(firstW, firstH)
        resizeRegionBilinearParallel(srcImage, temp, firstW, firstH, srcImage.width, srcImage.height, workers())

        // In-place progressive halving; each step reads only the top-left
        // (currentWidth*2 x currentHeight*2) region of temp, matching upstream.
        var cw = firstW
        var ch = firstH
        while ((cw >= targetWidth * 2) && (ch >= targetHeight * 2)) {
            // FIXME upstream: should be rounding rather than truncating (kept).
            cw /= 2
            ch /= 2

            if (cw < targetWidth) {
                cw = targetWidth
            }
            if (ch < targetHeight) {
                ch = targetHeight
            }

            // Draw from temp region (0,0)-(cw*2,ch*2) into a new cw x ch image.
            let next = Bitmap(cw, ch)
            resizeRegionBilinearBufferedRegion(temp, next, cw, ch, cw * 2, ch * 2)
            temp = next
        }

        // Final: temp -> dest (dimensions already == target or one bilinear step away).
        if (temp.width == destImage.width && temp.height == destImage.height) {
            copyPixels(temp, destImage)
        } else {
            // Upstream draws temp onto dest at target size; when loop exits with
            // cw < target*2 but != target (possible when target is 1), bilinear once more.
            resizeRegionBilinearBufferedRegion(temp, destImage, destImage.width, destImage.height, temp.width, temp.height)
        }
    }

    /// Full-source bilinear into dst (dw x dh).
    private func drawRegionBilinear(src: Bitmap, dst: Bitmap, dw: Int64, dh: Int64): Unit {
        var y = 0
        while (y < dh) {
            var x = 0
            while (x < dw) {
                dst.setPixel(x, y, sampleBilinear(src, dw, dh, x, y))
                x += 1
            }
            y += 1
        }
    }

    /// Bilinear from src's top-left (srcW x srcH region) into dst (dw x dh),
    /// equivalent of g.drawImage(src, 0,0,dw,dh, 0,0,srcW,srcH, null).
    private func drawRegionBilinearClipped(src: Bitmap, dst: Bitmap, dw: Int64, dh: Int64, srcW: Int64, srcH: Int64): Unit {
        var y = 0
        while (y < dh) {
            var x = 0
            while (x < dw) {
                // map dst center into the *region* coordinate space
                var sx = (Float64(x) + 0.5) * Float64(srcW) / Float64(dw) - 0.5
                var sy = (Float64(y) + 0.5) * Float64(srcH) / Float64(dh) - 0.5
                if (sx < 0.0) { sx = 0.0 }
                if (sy < 0.0) { sy = 0.0 }
                let maxX = Float64(srcW - 1)
                let maxY = Float64(srcH - 1)
                if (sx > maxX) { sx = maxX }
                if (sy > maxY) { sy = maxY }

                let x0 = Int64(sx)
                let y0 = Int64(sy)
                let x1 = if (x0 + 1 < src.width && x0 + 1 < srcW) { x0 + 1 } else { x0 }
                let y1 = if (y0 + 1 < src.height && y0 + 1 < srcH) { y0 + 1 } else { y0 }
                let fx = sx - Float64(x0)
                let fy = sy - Float64(y0)

                let c00 = src.getPixel(x0, y0)
                let c10 = src.getPixel(x1, y0)
                let c01 = src.getPixel(x0, y1)
                let c11 = src.getPixel(x1, y1)

                let a = lerpChannel(unpackA(c00), unpackA(c10), unpackA(c01), unpackA(c11), fx, fy)
                let r = lerpChannel(unpackR(c00), unpackR(c10), unpackR(c01), unpackR(c11), fx, fy)
                let g = lerpChannel(unpackG(c00), unpackG(c10), unpackG(c01), unpackG(c11), fx, fy)
                let b = lerpChannel(unpackB(c00), unpackB(c10), unpackB(c01), unpackB(c11), fx, fy)
                dst.setPixel(x, y, packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b)))
                x += 1
            }
            y += 1
        }
    }

    private func copyPixels(src: Bitmap, dst: Bitmap): Unit {
        var y = 0
        while (y < dst.height) {
            var x = 0
            while (x < dst.width) {
                dst.setPixel(x, y, src.getPixel(x, y))
                x += 1
            }
            y += 1
        }
    }

    private func maxInt64(a: Int64, b: Int64): Int64 {
        if (a > b) { a } else { b }
    }
}
