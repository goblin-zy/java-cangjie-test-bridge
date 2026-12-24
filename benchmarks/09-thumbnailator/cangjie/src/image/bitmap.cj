// M1: minimal pixel container + ARGB packing aligned with upstream
// BufferedImage.getRGB bit semantics (a<<24 | r<<16 | g<<8 | b).

package thumbnail4cj.image

public func packArgb(a: UInt8, r: UInt8, g: UInt8, b: UInt8): UInt32 {
    (UInt32(a) << 24) | (UInt32(r) << 16) | (UInt32(g) << 8) | UInt32(b)
}

public func unpackA(p: UInt32): UInt8 { UInt8((p >> 24) & 0xFF) }
public func unpackR(p: UInt32): UInt8 { UInt8((p >> 16) & 0xFF) }
public func unpackG(p: UInt32): UInt8 { UInt8((p >> 8) & 0xFF) }
public func unpackB(p: UInt32): UInt8 { UInt8(p & 0xFF) }

/// Minimal pixel container: ARGB-packed, row-major.
public class Bitmap {
    public let width: Int64
    public let height: Int64
    public var pixels: Array<UInt32> // ARGB packed

    public init(width: Int64, height: Int64) {
        this.width = width
        this.height = height
        this.pixels = Array<UInt32>(width * height, repeat: 0xFF000000) // opaque black
    }

    public func getPixel(x: Int64, y: Int64): UInt32 {
        pixels[y * width + x]
    }

    public func setPixel(x: Int64, y: Int64, argb: UInt32): Unit {
        pixels[y * width + x] = argb
    }

    /// True when any pixel has alpha != 255 (upstream ColorModel.hasAlpha analog).
    public func hasAlpha(): Bool {
        var i = 0
        while (i < pixels.size) {
            if ((pixels[i] >> 24) != 0xFF) {
                return true
            }
            i += 1
        }
        false
    }
}
