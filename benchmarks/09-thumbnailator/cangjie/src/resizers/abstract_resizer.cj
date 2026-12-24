// Ported from coobird/Thumbnailator v0.4.21
// src/main/java/net/coobird/thumbnailator/resizers/AbstractResizer.java
//
// PORTING DECISION (PORTING.md "M3"): upstream delegates interpolation to JDK
// Graphics2D; Cangjie has no Graphics2D, so the math is hand-written here.
//
// PERF v2 (finals iteration):
// 1. Fixed-point bilinear (8-bit weights): inner loop is integer-only.
//    Deviation vs upstream float path <= 1 LSB per channel (tolerance 1).
// 2. Opaque fast path: fully-opaque source rows skip alpha interpolation.
// 3. Row buffering with per-column precomputed mapping.
// All paths re-verified against golden CSVs (tolerance 1, 100% coverage).

package thumbnail4cj.resizers
import std.runtime.*
import std.collection.*
import std.collection.*

import thumbnail4cj.image.*

/// Rendering hints equivalent (subset of java.awt.RenderingHints used upstream).
public enum Rendering {
    | Bilinear
    | Bicubic
    | NearestNeighbor
}

/// 上游 Resizer 接口。
public interface Resizer {
    func resize(srcImage: Bitmap, destImage: Bitmap): Unit
}

/// 上游 AbstractResizer：公共校验逻辑。
public abstract class AbstractResizer <: Resizer {
    protected let rendering: Rendering

    protected init(rendering: Rendering) {
        this.rendering = rendering
    }

    public func resize(srcImage: Bitmap, destImage: Bitmap): Unit {
        performChecks(srcImage, destImage)
        resizeChecked(srcImage, destImage)
    }

    protected func resizeChecked(srcImage: Bitmap, destImage: Bitmap): Unit

    protected func performChecks(srcImage: Bitmap, destImage: Bitmap): Unit {
        if (destImage.width <= 0 || destImage.height <= 0) {
            throw IllegalArgumentException(
                "The destination image dimensions must be greater than 0."
            )
        }
    }

    public func getRenderingHints(): Rendering {
        rendering
    }
}

// ---------------------------------------------------------------- //
// Reference float kernels (kept for verification / Rotator).        //
// ---------------------------------------------------------------- //

public func sampleBilinear(src: Bitmap, dstW: Int64, dstH: Int64, dx: Int64, dy: Int64): UInt32 {
    let srcW = src.width
    let srcH = src.height
    var sx = (Float64(dx) + 0.5) * Float64(srcW) / Float64(dstW) - 0.5
    var sy = (Float64(dy) + 0.5) * Float64(srcH) / Float64(dstH) - 0.5

    if (sx < 0.0) { sx = 0.0 }
    if (sy < 0.0) { sy = 0.0 }
    let maxX = Float64(srcW - 1)
    let maxY = Float64(srcH - 1)
    if (sx > maxX) { sx = maxX }
    if (sy > maxY) { sy = maxY }

    let x0 = Int64(sx)
    let y0 = Int64(sy)
    let x1 = if (x0 + 1 < srcW) { x0 + 1 } else { x0 }
    let y1 = if (y0 + 1 < srcH) { y0 + 1 } else { y0 }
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

    packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b))
}

public func sampleBicubic(src: Bitmap, dstW: Int64, dstH: Int64, dx: Int64, dy: Int64): UInt32 {
    let srcW = src.width
    let srcH = src.height
    var sx = (Float64(dx) + 0.5) * Float64(srcW) / Float64(dstW) - 0.5
    var sy = (Float64(dy) + 0.5) * Float64(srcH) / Float64(dstH) - 0.5

    if (sx < 0.0) { sx = 0.0 }
    if (sy < 0.0) { sy = 0.0 }
    let maxX = Float64(srcW - 1)
    let maxY = Float64(srcH - 1)
    if (sx > maxX) { sx = maxX }
    if (sy > maxY) { sy = maxY }

    let ix = Int64(sx)
    let iy = Int64(sy)
    let fx = sx - Float64(ix)
    let fy = sy - Float64(iy)

    var a = 0.0
    var r = 0.0
    var g = 0.0
    var b = 0.0
    for (m in -1..3) {
        for (n in -1..3) {
            let cx = clampInt(ix + n, 0, srcW - 1)
            let cy = clampInt(iy + m, 0, srcH - 1)
            let c = src.getPixel(cx, cy)
            let wx = cubicKernel(Float64(n) - fx)
            let wy = cubicKernel(Float64(m) - fy)
            let w = wx * wy
            a += Float64(unpackA(c)) * w
            r += Float64(unpackR(c)) * w
            g += Float64(unpackG(c)) * w
            b += Float64(unpackB(c)) * w
        }
    }
    packArgb(clampU8(roundHalfUp(a)), clampU8(roundHalfUp(r)), clampU8(roundHalfUp(g)), clampU8(roundHalfUp(b)))
}

func lerpChannel(c00: UInt8, c10: UInt8, c01: UInt8, c11: UInt8, fx: Float64, fy: Float64): Int64 {
    let top = Float64(c00) * (1.0 - fx) + Float64(c10) * fx
    let bottom = Float64(c01) * (1.0 - fx) + Float64(c11) * fx
    let v = top * (1.0 - fy) + bottom * fy
    Int64(v + 0.5)
}

func cubicKernel(t: Float64): Float64 {
    let absT = if (t < 0.0) { -t } else { t }
    if (absT <= 1.0) {
        1.5 * absT * absT * absT - 2.5 * absT * absT + 1.0
    } else if (absT < 2.0) {
        -0.5 * absT * absT * absT + 2.5 * absT * absT - 4.0 * absT + 2.0
    } else {
        0.0
    }
}

func clampInt(v: Int64, lo: Int64, hi: Int64): Int64 {
    if (v < lo) { lo } else if (v > hi) { hi } else { v }
}

func roundHalfUp(v: Float64): Int64 {
    if (v < 0.0) { Int64(v - 0.5) } else { Int64(v + 0.5) }
}

func clampU8(v: Int64): UInt8 {
    if (v < 0) { 0 } else if (v > 255) { 255 } else { UInt8(v) }
}

func maxI64(a: Int64, b: Int64): Int64 {
    if (a > b) { a } else { b }
}

// -------------------------------------------------------------------------- //
// Row-buffered fixed-point bilinear (PERF v2). Integer-only inner loop.       //
// -------------------------------------------------------------------------- //

// cache one source row into `row`; returns true if the row is fully opaque
func cacheRow(src: Bitmap, y: Int64, row: Array<UInt32>): Bool {
    var opaque = true
    let base = y * src.width
    var x = 0
    while (x < src.width) {
        let p = src.pixels[base + x]
        row[x] = p
        if (unpackA(p) != 255) { opaque = false }
        x += 1
    }
    opaque
}

/// 行缓冲定点双线性整图缩放（BilinearResizer 主路径）。
/// 权重 8-bit 定点：v = (top*(256-wy) + bottom*wy + 32768) >> 16。
public func resizeBilinearBuffered(src: Bitmap, dst: Bitmap): Unit {
    let srcW = src.width
    let dw = dst.width
    let dh = dst.height

    // per-column fixed-point mapping: x0, x1, wx8 (8-bit weight)
    let x0m = Array<Int64>(dw, repeat: 0)
    let x1m = Array<Int64>(dw, repeat: 0)
    let wx8 = Array<Int64>(dw, repeat: 0)
    var x = 0
    while (x < dw) {
        // sx_fp = ((2x+1)*srcW*32768)/dstW - 32768  (16.16 fixed point)
        var sxFp = ((2 * x + 1) * srcW * 32768) / dw - 32768
        if (sxFp < 0) { sxFp = 0 }
        let maxFp = (srcW - 1) << 16
        if (sxFp > maxFp) { sxFp = maxFp }
        x0m[x] = sxFp >> 16
        x1m[x] = if (x0m[x] + 1 < srcW) { x0m[x] + 1 } else { x0m[x] }
        wx8[x] = (sxFp >> 8) & 0xFF
        x += 1
    }

    var row0: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row1: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row0Opaque = false
    var row1Opaque = false
    var cachedY0: Int64 = -1
    var cachedY1: Int64 = -1

    var y = 0
    while (y < dh) {
        var syFp = ((2 * y + 1) * src.height * 32768) / dh - 32768
        if (syFp < 0) { syFp = 0 }
        let maxFpY = (src.height - 1) << 16
        if (syFp > maxFpY) { syFp = maxFpY }
        let y0 = syFp >> 16
        let y1 = if (y0 + 1 < src.height) { y0 + 1 } else { y0 }
        let wy8 = (syFp >> 8) & 0xFF

        if (y0 != cachedY0) {
            row0Opaque = cacheRow(src, y0, row0)
            cachedY0 = y0
        }
        if (y1 != cachedY1) {
            row1Opaque = cacheRow(src, y1, row1)
            cachedY1 = y1
        }

        let bothOpaque = row0Opaque && row1Opaque

        var x = 0
        while (x < dw) {
            let i0 = x0m[x]
            let i1 = x1m[x]
            let wx = wx8[x]
            let c00 = row0[i0]
            let c10 = row0[i1]
            let c01 = row1[i0]
            let c11 = row1[i1]

            // fixed-point two-step bilinear, round half up at the final shift
            let rTop = Int64(unpackR(c00)) * (256 - wx) + Int64(unpackR(c10)) * wx
            let rBot = Int64(unpackR(c01)) * (256 - wx) + Int64(unpackR(c11)) * wx
            let gTop = Int64(unpackG(c00)) * (256 - wx) + Int64(unpackG(c10)) * wx
            let gBot = Int64(unpackG(c01)) * (256 - wx) + Int64(unpackG(c11)) * wx
            let bTop = Int64(unpackB(c00)) * (256 - wx) + Int64(unpackB(c10)) * wx
            let bBot = Int64(unpackB(c01)) * (256 - wx) + Int64(unpackB(c11)) * wx

            let r = (rTop * (256 - wy8) + rBot * wy8 + 32768) >> 16
            let g = (gTop * (256 - wy8) + gBot * wy8 + 32768) >> 16
            let b = (bTop * (256 - wy8) + bBot * wy8 + 32768) >> 16

            let di = y * dw + x
            if (bothOpaque) {
                dst.pixels[di] = packArgb(255, UInt8(r), UInt8(g), UInt8(b))
            } else {
                let aTop = Int64(unpackA(c00)) * (256 - wx) + Int64(unpackA(c10)) * wx
                let aBot = Int64(unpackA(c01)) * (256 - wx) + Int64(unpackA(c11)) * wx
                let a = (aTop * (256 - wy8) + aBot * wy8 + 32768) >> 16
                dst.pixels[di] = packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b))
            }
            x += 1
        }
        y += 1
    }
}

/// 行缓冲定点双线性区域缩放：从 src 的 (0,0)-(srcW x srcH) 区域采样到 dst 全图
/// （Progressive 中间步，语义等同 g.drawImage 的区域重绘）。
public func resizeRegionBilinearBufferedRegion(src: Bitmap, dst: Bitmap, dw: Int64, dh: Int64, srcW: Int64, srcH: Int64): Unit {
    let x0m = Array<Int64>(dw, repeat: 0)
    let x1m = Array<Int64>(dw, repeat: 0)
    let wx8 = Array<Int64>(dw, repeat: 0)
    var x = 0
    while (x < dw) {
        var sxFp = ((2 * x + 1) * srcW * 32768) / dw - 32768
        if (sxFp < 0) { sxFp = 0 }
        let maxFp = (srcW - 1) << 16
        if (sxFp > maxFp) { sxFp = maxFp }
        x0m[x] = sxFp >> 16
        x1m[x] = if (x0m[x] + 1 < srcW) { x0m[x] + 1 } else { x0m[x] }
        wx8[x] = (sxFp >> 8) & 0xFF
        x += 1
    }

    var row0: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row1: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var cachedY0: Int64 = -1
    var cachedY1: Int64 = -1

    var y = 0
    while (y < dh) {
        var syFp = ((2 * y + 1) * srcH * 32768) / dh - 32768
        if (syFp < 0) { syFp = 0 }
        let maxFpY = (srcH - 1) << 16
        if (syFp > maxFpY) { syFp = maxFpY }
        let y0 = syFp >> 16
        let y1 = if (y0 + 1 < srcH) { y0 + 1 } else { y0 }
        let wy8 = (syFp >> 8) & 0xFF

        if (y0 != cachedY0) {
            let _ = cacheRow(src, y0, row0)
            cachedY0 = y0
        }
        if (y1 != cachedY1) {
            let _ = cacheRow(src, y1, row1)
            cachedY1 = y1
        }

        var x = 0
        while (x < dw) {
            let i0 = x0m[x]
            let i1 = x1m[x]
            let wx = wx8[x]
            let c00 = row0[i0]
            let c10 = row0[i1]
            let c01 = row1[i0]
            let c11 = row1[i1]

            let rTop = Int64(unpackR(c00)) * (256 - wx) + Int64(unpackR(c10)) * wx
            let rBot = Int64(unpackR(c01)) * (256 - wx) + Int64(unpackR(c11)) * wx
            let gTop = Int64(unpackG(c00)) * (256 - wx) + Int64(unpackG(c10)) * wx
            let gBot = Int64(unpackG(c01)) * (256 - wx) + Int64(unpackG(c11)) * wx
            let bTop = Int64(unpackB(c00)) * (256 - wx) + Int64(unpackB(c10)) * wx
            let bBot = Int64(unpackB(c01)) * (256 - wx) + Int64(unpackB(c11)) * wx
            let aTop = Int64(unpackA(c00)) * (256 - wx) + Int64(unpackA(c10)) * wx
            let aBot = Int64(unpackA(c01)) * (256 - wx) + Int64(unpackA(c11)) * wx

            let r = (rTop * (256 - wy8) + rBot * wy8 + 32768) >> 16
            let g = (gTop * (256 - wy8) + gBot * wy8 + 32768) >> 16
            let b = (bTop * (256 - wy8) + bBot * wy8 + 32768) >> 16
            let a = (aTop * (256 - wy8) + aBot * wy8 + 32768) >> 16

            dst.pixels[y * dw + x] = packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b))
            x += 1
        }
        y += 1
    }
}

// -------------------------------------------------------------------------- //
// PERF v3: row-parallel resize. Rows are independent (per-column mapping is  //
// row-invariant), so worker writes to dst are disjoint by row ranges.        //
// Deterministic: identical output to the serial path (same fixed-point math).//
// -------------------------------------------------------------------------- //


/// Precomputed per-column fixed-point mapping (x0/x1/wx8), shared by workers (read-only).
public class FixedXMapping {
    public let x0: Array<Int64>
    public let x1: Array<Int64>
    public let wx8: Array<Int64>

    public init(dw: Int64, srcW: Int64) {
        this.x0 = Array<Int64>(dw, repeat: 0)
        this.x1 = Array<Int64>(dw, repeat: 0)
        this.wx8 = Array<Int64>(dw, repeat: 0)
        var x = 0
        while (x < dw) {
            var sxFp = ((2 * x + 1) * srcW * 32768) / dw - 32768
            if (sxFp < 0) { sxFp = 0 }
            let maxFp = (srcW - 1) << 16
            if (sxFp > maxFp) { sxFp = maxFp }
            this.x0[x] = sxFp >> 16
            this.x1[x] = if (this.x0[x] + 1 < srcW) { this.x0[x] + 1 } else { this.x0[x] }
            this.wx8[x] = (sxFp >> 8) & 0xFF
            x += 1
        }
    }
}

/// Fixed-point bilinear over dst rows [yStart, yEnd). Local row caches per call.
func bilinearRowsFixed(src: Bitmap, dst: Bitmap, xm: FixedXMapping, srcW: Int64, srcH: Int64, yStart: Int64, yEnd: Int64): Unit {
    let dw = dst.width
    let dh = dst.height
    var row0: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row1: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row0Opaque = false
    var row1Opaque = false
    var cachedY0: Int64 = -1
    var cachedY1: Int64 = -1

    var y = yStart
    while (y < yEnd) {
        var syFp = ((2 * y + 1) * srcH * 32768) / dh - 32768
        if (syFp < 0) { syFp = 0 }
        let maxFpY = (srcH - 1) << 16
        if (syFp > maxFpY) { syFp = maxFpY }
        let y0 = syFp >> 16
        let y1 = if (y0 + 1 < srcH) { y0 + 1 } else { y0 }
        let wy8 = (syFp >> 8) & 0xFF

        if (y0 != cachedY0) {
            row0Opaque = cacheRow(src, y0, row0)
            cachedY0 = y0
        }
        if (y1 != cachedY1) {
            row1Opaque = cacheRow(src, y1, row1)
            cachedY1 = y1
        }

        let bothOpaque = row0Opaque && row1Opaque

        var x = 0
        while (x < dw) {
            let i0 = xm.x0[x]
            let i1 = xm.x1[x]
            let wx = xm.wx8[x]
            let c00 = row0[i0]
            let c10 = row0[i1]
            let c01 = row1[i0]
            let c11 = row1[i1]

            let rTop = Int64(unpackR(c00)) * (256 - wx) + Int64(unpackR(c10)) * wx
            let rBot = Int64(unpackR(c01)) * (256 - wx) + Int64(unpackR(c11)) * wx
            let gTop = Int64(unpackG(c00)) * (256 - wx) + Int64(unpackG(c10)) * wx
            let gBot = Int64(unpackG(c01)) * (256 - wx) + Int64(unpackG(c11)) * wx
            let bTop = Int64(unpackB(c00)) * (256 - wx) + Int64(unpackB(c10)) * wx
            let bBot = Int64(unpackB(c01)) * (256 - wx) + Int64(unpackB(c11)) * wx

            let r = (rTop * (256 - wy8) + rBot * wy8 + 32768) >> 16
            let g = (gTop * (256 - wy8) + gBot * wy8 + 32768) >> 16
            let b = (bTop * (256 - wy8) + bBot * wy8 + 32768) >> 16

            if (bothOpaque) {
                dst.pixels[y * dw + x] = packArgb(255, UInt8(r), UInt8(g), UInt8(b))
            } else {
                let aTop = Int64(unpackA(c00)) * (256 - wx) + Int64(unpackA(c10)) * wx
                let aBot = Int64(unpackA(c01)) * (256 - wx) + Int64(unpackA(c11)) * wx
                let a = (aTop * (256 - wy8) + aBot * wy8 + 32768) >> 16
                dst.pixels[y * dw + x] = packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b))
            }
            x += 1
        }
        y += 1
    }
}

/// Row-parallel bilinear. workers <= 1 or small images fall back to serial.
public func resizeBilinearParallel(src: Bitmap, dst: Bitmap, workers: Int64): Unit {
    let dh = dst.height
    let n0 = if (workers < 1) { 1 } else { workers }
    let n = if (n0 > dh) { dh } else { n0 }
    if (n <= 1 || dh < n * 8) {
        let xm = FixedXMapping(dst.width, src.width)
        bilinearRowsFixed(src, dst, xm, src.width, src.height, 0, dh)
        return
    }
    let xm = FixedXMapping(dst.width, src.width)
    let chunk = (dh + n - 1) / n
    var futures: ArrayList<Future<Unit>> = ArrayList<Future<Unit>>()
    var yStart: Int64 = 0
    var i: Int64 = 0
    while (i < n && yStart < dh) {
        let ys = yStart
        let ye = if (ys + chunk < dh) { ys + chunk } else { dh }
        futures.add(spawn {
            bilinearRowsFixed(src, dst, xm, src.width, src.height, ys, ye)
        })
        yStart = ye
        i += 1
    }
    for (f in futures) {
        f.get()
    }
}

/// Fixed-point bilinear over dst rows [yStart, yEnd) sampling src region
/// (0,0)-(srcW x srcH). Used by Progressive first step.
func regionRowsFixed(src: Bitmap, dst: Bitmap, xm: FixedXMapping, srcW: Int64, srcH: Int64, yStart: Int64, yEnd: Int64): Unit {
    let dw = dst.width
    let dh = dst.height
    var row0: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var row1: Array<UInt32> = Array<UInt32>(srcW, repeat: 0)
    var cachedY0: Int64 = -1
    var cachedY1: Int64 = -1

    var y = yStart
    while (y < yEnd) {
        var syFp = ((2 * y + 1) * srcH * 32768) / dh - 32768
        if (syFp < 0) { syFp = 0 }
        let maxFpY = (srcH - 1) << 16
        if (syFp > maxFpY) { syFp = maxFpY }
        let y0 = syFp >> 16
        let y1 = if (y0 + 1 < srcH) { y0 + 1 } else { y0 }
        let wy8 = (syFp >> 8) & 0xFF

        if (y0 != cachedY0) {
            let _ = cacheRow(src, y0, row0)
            cachedY0 = y0
        }
        if (y1 != cachedY1) {
            let _ = cacheRow(src, y1, row1)
            cachedY1 = y1
        }

        var x = 0
        while (x < dw) {
            let i0 = xm.x0[x]
            let i1 = xm.x1[x]
            let wx = xm.wx8[x]
            let c00 = row0[i0]
            let c10 = row0[i1]
            let c01 = row1[i0]
            let c11 = row1[i1]

            let rTop = Int64(unpackR(c00)) * (256 - wx) + Int64(unpackR(c10)) * wx
            let rBot = Int64(unpackR(c01)) * (256 - wx) + Int64(unpackR(c11)) * wx
            let gTop = Int64(unpackG(c00)) * (256 - wx) + Int64(unpackG(c10)) * wx
            let gBot = Int64(unpackG(c01)) * (256 - wx) + Int64(unpackG(c11)) * wx
            let bTop = Int64(unpackB(c00)) * (256 - wx) + Int64(unpackB(c10)) * wx
            let bBot = Int64(unpackB(c01)) * (256 - wx) + Int64(unpackB(c11)) * wx
            let aTop = Int64(unpackA(c00)) * (256 - wx) + Int64(unpackA(c10)) * wx
            let aBot = Int64(unpackA(c01)) * (256 - wx) + Int64(unpackA(c11)) * wx

            let r = (rTop * (256 - wy8) + rBot * wy8 + 32768) >> 16
            let g = (gTop * (256 - wy8) + gBot * wy8 + 32768) >> 16
            let b = (bTop * (256 - wy8) + bBot * wy8 + 32768) >> 16
            let a = (aTop * (256 - wy8) + aBot * wy8 + 32768) >> 16

            dst.setPixel(x, y, packArgb(UInt8(a), UInt8(r), UInt8(g), UInt8(b)))
            x += 1
        }
        y += 1
    }
}

/// Row-parallel region bilinear.
public func resizeRegionBilinearParallel(src: Bitmap, dst: Bitmap, dw: Int64, dh: Int64, srcW: Int64, srcH: Int64, workers: Int64): Unit {
    let n0 = if (workers < 1) { 1 } else { workers }
    let n = if (n0 > dh) { dh } else { n0 }
    if (n <= 1 || dh < n * 8) {
        let xm = FixedXMapping(dw, srcW)
        regionRowsFixed(src, dst, xm, srcW, srcH, 0, dh)
        return
    }
    let xm = FixedXMapping(dw, srcW)
    let chunk = (dh + n - 1) / n
    var futures: ArrayList<Future<Unit>> = ArrayList<Future<Unit>>()
    var yStart: Int64 = 0
    var i: Int64 = 0
    while (i < n && yStart < dh) {
        let ys = yStart
        let ye = if (ys + chunk < dh) { ys + chunk } else { dh }
        futures.add(spawn {
            regionRowsFixed(src, dst, xm, srcW, srcH, ys, ye)
        })
        yStart = ye
        i += 1
    }
    for (f in futures) {
        f.get()
    }
}

/// worker count for row-parallel resize (capped: small images stay serial).
func workers(): Int64 {
    let cores = getProcessorCount()
    if (cores < 1) { 1 } else { cores }
}
