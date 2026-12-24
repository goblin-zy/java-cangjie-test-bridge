// Adapter between image4cj images and thumbnail4cj Bitmap,
// plus CLI codec dispatch helpers.

package thumbnail4cj.image

import image4cj.image.*
import image4cj.color.*
import image4cj.internals.model.*
import image4cj.jpeg.register as jpegRegister
import image4cj.jpeg.encode as jpegEncode
import image4cj.jpeg.Options
import image4cj.png.register as pngRegister
import image4cj.png.encode as pngEncode
import image4cj.image.decodeFormat as imageDecodeFormat
import std.fs.*
import std.io.*

// ---- image4cj Image <-> Bitmap ----

/// image4cj Image (any concrete model) -> Bitmap (ARGB packed, 8-bit).
public func fromImage4cj(img: Image): Bitmap {
    let r = img.bounds()
    let w = r.max.x - r.min.x
    let h = r.max.y - r.min.y
    let out = Bitmap(w, h)
    var y = 0
    while (y < h) {
        var x = 0
        while (x < w) {
            let (rv, gv, bv, av) = img.at(x, y).rgba()
            out.setPixel(x, y, packArgb(narrow(av), narrow(rv), narrow(gv), narrow(bv)))
            x += 1
        }
        y += 1
    }
    out
}

func narrow(v: UInt32): UInt8 {
    if (v <= 255) {
        UInt8(v)
    } else {
        UInt8(v >> 8)
    }
}

/// Bitmap -> image4cj RGBA64 (8-bit channels widened to 16-bit via <<8|v).
public func toImage4cj(bmp: Bitmap): RGBA64 {
    let img = RGBA64(Rectangle(0, 0, bmp.width, bmp.height))
    var y = 0
    while (y < bmp.height) {
        var x = 0
        while (x < bmp.width) {
            let c = bmp.getPixel(x, y)
            let a16 = UInt16(unpackA(c)) << 8 | UInt16(unpackA(c))
            let r16 = UInt16(unpackR(c)) << 8 | UInt16(unpackR(c))
            let g16 = UInt16(unpackG(c)) << 8 | UInt16(unpackG(c))
            let b16 = UInt16(unpackB(c)) << 8 | UInt16(unpackB(c))
            img.setRGBA64(x, y, RGBA64C(r16, g16, b16, a16))
            x += 1
        }
        y += 1
    }
    img
}

// ---- CLI codec dispatch (used by main.cj) ----

public func register(): Unit {
    jpegRegister()
}

public func registerPng(): Unit {
    pngRegister()
}

public func decodeFormatFile(f: File): (Image, String) {
    imageDecodeFormat(f)
}

public func encodePngFile(f: File, bmp: Bitmap): Unit {
    pngEncode(f, toImage4cj(bmp))
}

public func encodeJpegFile(f: File, bmp: Bitmap, qualityPercent: Int64): Unit {
    jpegEncode(f, toImage4cj(bmp), Some(Options(qualityPercent)))
}
