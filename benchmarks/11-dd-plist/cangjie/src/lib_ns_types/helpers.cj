package dd_plist.lib_ns_types

import std.convert.*
import std.unicode.*

public func copyBytes(a: Array<UInt8>): Array<UInt8> { let r = Array<UInt8>(a.size, repeat: 0); for (i in 0..a.size) { r[i] = a[i] }; r }
public func appendU(a: Array<UInt8>, b: UInt8): Array<UInt8> { let r = Array<UInt8>(a.size + 1, repeat: 0); for (i in 0..a.size) { r[i] = a[i] }; r[a.size] = b; r }
public func prependU(a: Array<UInt8>, b: UInt8): Array<UInt8> { let r = Array<UInt8>(a.size + 1, repeat: 0); r[0] = b; for (i in 0..a.size) { r[i + 1] = a[i] }; r }
public func formatHex(value: Int64, width: Int64): String {
    let hex = "0123456789abcdef"; var result = ""; var v = value
    for (_ in 0..width) { let d = v & 0xF; result = "${Rune(hex[d])}${result}"; v = v >> 4 }; result
}
public func stripWs(s: String): String {
    let sb = StringBuilder()
    for (c in s.toArray()) { if (c != 32 && c != 9 && c != 10 && c != 13) { sb.append(Rune(c)) } }
    sb.toString()
}
public func encodeBase64(data: Array<UInt8>): String {
    let A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; let P: UInt8 = 61
    let sb = StringBuilder(); var i: Int64 = 0; let len = data.size
    while (i < len) {
        let rem = len - i; var b1: Int64 = 0; var b2: Int64 = 0; var b3: Int64 = 0
        if (i < len) { b1 = Int64(data[i]); i += 1 }; if (i < len) { b2 = Int64(data[i]); i += 1 }; if (i < len) { b3 = Int64(data[i]); i += 1 }
        let w = (b1 << 16) | (b2 << 8) | b3
        sb.append(Rune(A[(w >> 18) & 0x3F])); sb.append(Rune(A[(w >> 12) & 0x3F]))
        if (rem >= 3) { sb.append(Rune(A[(w >> 6) & 0x3F])); sb.append(Rune(A[w & 0x3F])) }
        else if (rem == 2) { sb.append(Rune(A[(w >> 6) & 0x3F])); sb.append(Rune(P)) }
        else { sb.append(Rune(P)); sb.append(Rune(P)) }
    }; sb.toString()
}
public func decodeBase64(data: String): Array<UInt8> {
    let A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"; let P: UInt8 = 61
    let clean = stripWs(data); var result = Array<UInt8>(0, repeat: 0)
    var dtab = Array<Int64>(256, repeat: -1); for (j in 0..A.size) { dtab[Int64(A[j])] = j }
    var i: Int64 = 0; let len = clean.size
    while (i < len) {
        if (i + 4 > len) { throw PropertyListFormatException("Bad Base64") }
        let v1 = dtab[Int64(clean[i]) & 0xFF]; let v2 = dtab[Int64(clean[i + 1]) & 0xFF]
        let v3 = dtab[Int64(clean[i + 2]) & 0xFF]; let v4 = dtab[Int64(clean[i + 3]) & 0xFF]
        if (v1 < 0 || v2 < 0) { throw PropertyListFormatException("Bad Base64") }
        var w = (v1 << 18) | (v2 << 12)
        if (clean[i + 2] != P) {
            if (v3 < 0) { throw PropertyListFormatException("Bad Base64") }; w = w | (v3 << 6)
            result = appendU(result, UInt8((w >> 16) & 0xFF)); result = appendU(result, UInt8((w >> 8) & 0xFF))
            if (clean[i + 3] != P) { if (v4 < 0) { throw PropertyListFormatException("Bad Base64") }; w = w | v4; result = appendU(result, UInt8(w & 0xFF)) }
        } else { result = appendU(result, UInt8((w >> 16) & 0xFF)) }
        i += 4
    }; result
}