package dd_plist.lib_ns_types


import std.collection.*
public func startsWithBytes(bytes: Array<UInt8>, at: Int64, prefix: String): Bool {
    if (at + prefix.size > bytes.size) { return false }
    var i = 0
    while (i < prefix.size) {
        if (bytes[at + i] != prefix[i]) { return false }
        i += 1
    }
    return true
}

public func readUInt(bytes: Array<UInt8>, start: Int64, end: Int64): Int64 {
    var n: Int64 = 0
    var i = start
    while (i < end) { 
        n = n * 256 + Int64(bytes[i]); 
        i += 1; 
    }
    return n
}
public func readUInt64(bytes: Array<UInt8>, start: Int64, end: Int64): UInt64 {
    var n: UInt64 = 0
    var i = start
    while (i < end) {
        n = n * 256 + UInt64(bytes[i])
        i += 1
    }
    return n
}
public func readIntSigned(bytes: Array<UInt8>, start: Int64, end: Int64): Int64 {
    let len = end - start
    if (len == 8 && bytes[start] >= 128) {
        // 用 UInt64 无溢出读取，再按位拼回补码值
        let u = readUInt64(bytes, start, end)
        let hi = Int64(u >> 32)
        let lo = Int64(u & 0xFFFFFFFF)
        return (hi << 32) | lo
    }
    return readUInt(bytes, start, end)
}
public func realToString(v: Float64): String {
    if (v.isNaN()) { return "nan" }
    if (v == 1.0 / 0.0) { return "+infinity" }
    if (v == -1.0 / 0.0) { return "-infinity" }
    return "${v}"
}
public func copyByte(src: Array<UInt8>, start: Int64, end: Int64): Array<UInt8> {
    let len = end - start
    var out = Array<UInt8>(len, repeat: 0)
    var i = 0
    while (i < len) { out[i] = src[start + i]; i += 1 }
    return out
}
public func calcUtf8ByteLen(bytes: Array<UInt8>, start: Int64, numChars: Int64, limit: Int64): Int64 {
    var pos = start
    var remaining = numChars
    while (remaining > 0 && pos < limit) {
        let b = Int64(bytes[pos])
        if ((b & 0x80) != 0x80) { pos += 1 }
        else if ((b & 0xE0) == 0xC0) { pos += 2 }
        else if ((b & 0xF0) == 0xE0) { pos += 3 }
        else if ((b & 0xF8) == 0xF0) { pos += 4 }
        else { pos += 1 }
        remaining -= 1
    }
    pos - start
}
public func toArray(xs: ArrayList<UInt8>): Array<UInt8> {
    var out = Array<UInt8>(xs.size, repeat: 0)
    var i = 0
    while (i < xs.size) { out[i] = xs[i]; i += 1 }
    return out
}
public func appendUtf8(out: ArrayList<UInt8>, cp: Int64): Unit {
    if (cp <= 0x7f) { out.add(UInt8(cp)) }
    else if (cp <= 0x7ff) {
        out.add(UInt8(0xc0 + cp / 64))
        out.add(UInt8(0x80 + cp % 64))
    } else if (cp <= 0xffff) {
        out.add(UInt8(0xe0 + cp / 4096))
        out.add(UInt8(0x80 + (cp / 64) % 64))
        out.add(UInt8(0x80 + cp % 64))
    } else {
        out.add(UInt8(0xf0 + cp / 262144))
        out.add(UInt8(0x80 + (cp / 4096) % 64))
        out.add(UInt8(0x80 + (cp / 64) % 64))
        out.add(UInt8(0x80 + cp % 64))
    }
}
public func decodeUtf16BE(bytes: Array<UInt8>): String {
    var out = ArrayList<UInt8>()
    var i = 0
    while (i + 1 < bytes.size) {
        let cp = Int64(bytes[i]) * 256 + Int64(bytes[i + 1])
        i += 2
        if (cp >= 0xD800 && cp <= 0xDBFF && i + 1 < bytes.size) {
            let low = Int64(bytes[i]) * 256 + Int64(bytes[i + 1])
            if (low >= 0xDC00 && low <= 0xDFFF) {
                i += 2
                appendUtf8(out, 0x10000 + (cp - 0xD800) * 1024 + (low - 0xDC00))
            } else {
                appendUtf8(out, 0xFFFD)
            }
        } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
            appendUtf8(out, 0xFFFD)
        } else {
            appendUtf8(out, cp)
        }
    }
    return String.fromUtf8(toArray(out))
}