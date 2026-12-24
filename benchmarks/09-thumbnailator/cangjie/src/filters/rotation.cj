// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/filters/Rotation.java
//
// Upstream computes the new bounding box from rotated corner positions, then
// inverse-samples with bilinear interpolation (JDK). The port implements the
// same math. The upstream nested Rotator class is a top-level class here.

package thumbnail4cj.filters

import thumbnail4cj.image.*
import std.math.*

// Java Math.PI
const PI_CONST: Float64 = 3.141592653589793

/// upstream Rotation.Rotator: rotate clockwise by `angle` degrees.
public class Rotator <: ImageFilter {
    private let angle: Float64

    public init(angle: Float64) {
        this.angle = angle
    }

    // upstream calculatePosition
    private func calculatePosition(x: Float64, y: Float64): (Float64, Float64) {
        let rad = angle * PI_CONST / 180.0
        let nx = cos(rad) * x - sin(rad) * y
        let ny = sin(rad) * x + cos(rad) * y
        (nx, ny)
    }

    public func apply(img: Bitmap): Bitmap {
        let width = img.width
        let height = img.height

        let p0 = calculatePosition(0.0, 0.0)
        let p1 = calculatePosition(Float64(width), 0.0)
        let p2 = calculatePosition(0.0, Float64(height))
        let p3 = calculatePosition(Float64(width), Float64(height))

        let minX = minF(minF(p0[0], p1[0]), minF(p2[0], p3[0]))
        let maxX = maxF(maxF(p0[0], p1[0]), maxF(p2[0], p3[0]))
        let minY = minF(minF(p0[1], p1[1]), minF(p2[1], p3[1]))
        let maxY = maxF(maxF(p0[1], p1[1]), maxF(p2[1], p3[1]))

        // Java Math.round(double) = floor(x + 0.5)
        let newWidth = Int64((maxX - minX) + 0.5)
        let newHeight = Int64((maxY - minY) + 0.5)

        let outW = if (newWidth > 0) { newWidth } else { 1 }
        let outH = if (newHeight > 0) { newHeight } else { 1 }
        let out = Bitmap(outW, outH)

        // Inverse mapping with bilinear sampling: for each dest center point,
        // rotate by -angle around dest center, translate back into source coords.
        let rad = angle * PI_CONST / 180.0
        let cosA = cos(rad)
        let sinA = sin(rad)
        let srcCx = Float64(width) / 2.0
        let srcCy = Float64(height) / 2.0
        let dstCx = Float64(outW) / 2.0
        let dstCy = Float64(outH) / 2.0

        var dy = 0
        while (dy < outH) {
            var dx = 0
            while (dx < outW) {
                let rx = Float64(dx) + 0.5 - dstCx
                let ry = Float64(dy) + 0.5 - dstCy
                // rotate by -angle (inverse of clockwise rotation)
                let ux = cosA * rx + sinA * ry
                let uy = -sinA * rx + cosA * ry
                let sx = ux + srcCx - 0.5
                let sy = uy + srcCy - 0.5
                out.setPixel(dx, dy, sampleClampedBilinear(img, sx, sy))
                dx += 1
            }
            dy += 1
        }
        out
    }
}

// bilinear sampling at arbitrary coordinates; outside pixels are transparent,
// matching upstream drawImage onto a fresh (transparent) canvas.
func sampleClampedBilinear(src: Bitmap, sx: Float64, sy: Float64): UInt32 {
    let srcW = src.width
    let srcH = src.height
    if (sx < -1.0 || sy < -1.0 || sx > Float64(srcW) || sy > Float64(srcH)) {
        return 0x00000000
    }
    var x = sx
    var y = sy
    if (x < 0.0) { x = 0.0 }
    if (y < 0.0) { y = 0.0 }
    let maxX = Float64(srcW - 1)
    let maxY = Float64(srcH - 1)
    if (x > maxX) { x = maxX }
    if (y > maxY) { y = maxY }

    let x0 = Int64(x)
    let y0 = Int64(y)
    let x1 = if (x0 + 1 < srcW) { x0 + 1 } else { x0 }
    let y1 = if (y0 + 1 < srcH) { y0 + 1 } else { y0 }
    let fx = x - Float64(x0)
    let fy = y - Float64(y0)

    let c00 = src.getPixel(x0, y0)
    let c10 = src.getPixel(x1, y0)
    let c01 = src.getPixel(x0, y1)
    let c11 = src.getPixel(x1, y1)

    func lerp(c00v: UInt8, c10v: UInt8, c01v: UInt8, c11v: UInt8, fxv: Float64, fyv: Float64): Int64 {
        let top = Float64(c00v) * (1.0 - fxv) + Float64(c10v) * fxv
        let bottom = Float64(c01v) * (1.0 - fxv) + Float64(c11v) * fxv
        let v = top * (1.0 - fyv) + bottom * fyv
        Int64(v + 0.5)
    }

    let a = lerp(unpackA(c00), unpackA(c10), unpackA(c01), unpackA(c11), fx, fy)
    let r = lerp(unpackR(c00), unpackR(c10), unpackR(c01), unpackR(c11), fx, fy)
    let g = lerp(unpackG(c00), unpackG(c10), unpackG(c01), unpackG(c11), fx, fy)
    let b = lerp(unpackB(c00), unpackB(c10), unpackB(c01), unpackB(c11), fx, fy)

    func clamp(v: Int64): UInt8 {
        if (v < 0) { 0 } else if (v > 255) { 255 } else { UInt8(v) }
    }
    packArgb(clamp(a), clamp(r), clamp(g), clamp(b))
}

func minF(a: Float64, b: Float64): Float64 {
    if (a < b) { a } else { b }
}

func maxF(a: Float64, b: Float64): Float64 {
    if (a > b) { a } else { b }
}
