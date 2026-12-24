package dd_plist.lib_encoding
import std.collection.*

func decodePlistBytes_lambdai_10_5(data: Array < UInt8 >): String {
    func sliceFrom(start: Int64): Array < UInt8 > {
        let len = data.size - start
        var result = Array < UInt8 >(len, repeat: UInt8(0))
        var i = 0
        while(i < len) {
            result[i] = data[start + i]
            i += 1
        }
        return result
    }
    func appendUtf8(out: ArrayList < UInt8 >, cp: Int64): Unit {
        if(cp <= 0x7f) {
            out.add(UInt8(cp))
        }
        else if(cp <= 0x7ff) {
            out.add(UInt8(0xc0 + cp / 64))
            out.add(UInt8(0x80 + cp % 64))
        }
        else if(cp <= 0xffff) {
            out.add(UInt8(0xe0 + cp / 4096))
            out.add(UInt8(0x80 +(cp / 64) % 64))
            out.add(UInt8(0x80 + cp % 64))
        }
        else {
            out.add(UInt8(0xf0 + cp / 262144))
            out.add(UInt8(0x80 +(cp / 4096) % 64))
            out.add(UInt8(0x80 +(cp / 64) % 64))
            out.add(UInt8(0x80 + cp % 64))
        }
    }
    func listToArray(xs: ArrayList < UInt8 >): Array < UInt8 > {
        var arr = Array < UInt8 >(xs.size, repeat: UInt8(0))
        var i = 0
        while(i < xs.size) {
            arr[i] = xs[i]
            i += 1
        }
        return arr
    }
    func decodeUtf16(bytes: Array < UInt8 >, littleEndian: Bool): String {
        func readUnit(at: Int64): Int64 {
            if(littleEndian) {
                Int64(bytes[at + 1]) * 256 + Int64(bytes[at])
            }
            else {
                Int64(bytes[at]) * 256 + Int64(bytes[at + 1])
            }
        }
        var out = ArrayList < UInt8 >()
        var i = 0
        while(i + 1 < bytes.size) {
            let unit = readUnit(i)
            i += 2
            if(unit >= 0xD800 && unit <= 0xDBFF) {
                if(i + 1 < bytes.size) {
                    let low = readUnit(i)
                    if(low >= 0xDC00 && low <= 0xDFFF) {
                        i += 2
                        appendUtf8(out, 0x10000 +(unit - 0xD800) * 1024 +(low - 0xDC00))
                    }
                    else {
                        appendUtf8(out, 0xFFFD)
                    }
                }
                else {
                    appendUtf8(out, 0xFFFD)
                }
            }
            else if(unit >= 0xDC00 && unit <= 0xDFFF) {
                appendUtf8(out, 0xFFFD)
            }
            else {
                appendUtf8(out, unit)
            }
        }
        return String.fromUtf8(listToArray(out))
    }
    func decodeUtf32(bytes: Array < UInt8 >, littleEndian: Bool): String {
        var out = ArrayList < UInt8 >()
        var i = 0
        while(i + 3 < bytes.size) {
            var cp: Int64 = 0
            if(littleEndian) {
                cp = Int64(bytes[i]) + Int64(bytes[i + 1]) * 256 + Int64(bytes[i + 2]) * 65536 + Int64(bytes[i + 3]) * 16777216
            }
            else {
                cp = Int64(bytes[i]) * 16777216 + Int64(bytes[i + 1]) * 65536 + Int64(bytes[i + 2]) * 256 + Int64(bytes[i + 3])
            }
            i += 4
            if((cp >= 0xD800 && cp <= 0xDFFF) || cp > 0x10FFFF) {
                appendUtf8(out, 0xFFFD)
            }
            else {
                appendUtf8(out, cp)
            }
        }
        return String.fromUtf8(listToArray(out))
    }
    func isLikelyText(cp: Int64): Bool {
        if(cp >= 0x4E00 && cp <= 0x9FFF) {
            return true
        }
        if(cp >= 0x3040 && cp <= 0x309F) {
            return true
        }
        if(cp >= 0x30A0 && cp <= 0x30FF) {
            return true
        }
        if(cp >= 0xAC00 && cp <= 0xD7AF) {
            return true
        }
        if(cp >= 0x0370 && cp <= 0x03FF) {
            return true
        }
        if(cp >= 0x0400 && cp <= 0x04FF) {
            return true
        }
        if(cp >= 0x0100 && cp <= 0x024F) {
            return true
        }
        return false
    }
    if(data.size >= 3 && data[0] == UInt8(0xEF) && data[1] == UInt8(0xBB) && data[2] == UInt8(0xBF)) {
        return String.fromUtf8(sliceFrom(3))
    }
    if(data.size >= 4 && data[0] == UInt8(0x00) && data[1] == UInt8(0x00) && data[2] == UInt8(0xFE) && data[3] == UInt8(0xFF)) {
        return decodeUtf32(sliceFrom(4), false)
    }
    if(data.size >= 4 && data[0] == UInt8(0xFF) && data[1] == UInt8(0xFE) && data[2] == UInt8(0x00) && data[3] == UInt8(0x00)) {
        return decodeUtf32(sliceFrom(4), true)
    }
    if(data.size >= 2 && data[0] == UInt8(0xFE) && data[1] == UInt8(0xFF)) {
        return decodeUtf16(sliceFrom(2), false)
    }
    if(data.size >= 2 && data[0] == UInt8(0xFF) && data[1] == UInt8(0xFE)) {
        return decodeUtf16(sliceFrom(2), true)
    }
    if(data.size >= 4 && data[0] == UInt8(0x00) && data[1] == UInt8(0x00)) {
        return decodeUtf32(data, false)
    }
    if(data.size >= 4 && data[2] == UInt8(0x00) && data[3] == UInt8(0x00)) {
        return decodeUtf32(data, true)
    }
    if(data.size >= 2 && data[0] == UInt8(0x00)) {
        return decodeUtf16(data, false)
    }
    if(data.size >= 2 && data[1] == UInt8(0x00)) {
        return decodeUtf16(data, true)
    }
    if(data.size >= 2) {
        let b0 = Int64(data[0])
        let b1 = Int64(data[1])
        let possibleUtf8MultiLead = b0 >= 0xC2 && b0 <= 0xF4 && b1 >= 0x80 && b1 <= 0xBF
        if(! possibleUtf8MultiLead) {
            let utf16Be = b0 * 256 + b1
            let utf16Le = b1 * 256 + b0
            if(isLikelyText(utf16Be) && ! isLikelyText(utf16Le)) {
                return decodeUtf16(data, false)
            }
            if(isLikelyText(utf16Le) && ! isLikelyText(utf16Be)) {
                return decodeUtf16(data, true)
            }
        }
    }
    return String.fromUtf8(data)
}

public func decodePlistBytes(data: Array < UInt8 >): String {
    return decodePlistBytes_lambdai_10_5(data)
}