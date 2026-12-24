package dd_plist.lib_ns_types

import std.collection.*
import std.convert.*
import std.unicode.*
import std.math.*

public class NSString <: NSObject {
    private var _content: String
    public init(s: String) { _content = s }
    public func getContent(): String { _content }
    public func setContent(c: String): Unit { _content = c }
    public func intValue(): Int64 {
        // 直接解析前缀整数，不经过 double（避免大整数精度丢失，如 9007199254740993）
        let t = _content.trim()
        var i: Int64 = 0
        var neg = false
        if (i < t.size && (t[i] == UInt8(0x2B) || t[i] == UInt8(0x2D))) {
            neg = t[i] == UInt8(0x2D)
            i += 1
        }
        var result: Int64 = 0
        var hasDigits = false
        while (i < t.size && t[i] >= UInt8(0x30) && t[i] <= UInt8(0x39)) {
            let digit = Int64(t[i] - UInt8(0x30))
            if (result > (9223372036854775807 - digit) / 10) {
                return if (neg) { -9223372036854775807 - 1 } else { 9223372036854775807 }
            }
            result = result * 10 + digit
            hasDigits = true
            i += 1
        }
        if (!hasDigits) { return 0 }
        if (neg) { return -result }
        result
    }
    public func toDouble(): Float64 { doubleValue() }
    public func doubleValue(): Float64 {
        let t = _content.trim()
        var i: Int64 = 0
        var sign: Float64 = 1.0
        if (i < t.size && (t[i] == UInt8(0x2B) || t[i] == UInt8(0x2D))) {
            if (t[i] == UInt8(0x2D)) { sign = -1.0 }
            i += 1
        }
        var intPart: Float64 = 0.0
        var hasDigits = false
        while (i < t.size && t[i] >= UInt8(0x30) && t[i] <= UInt8(0x39)) {
            intPart = intPart * 10.0 + Float64(t[i] - UInt8(0x30))
            hasDigits = true
            i += 1
        }
        var frac: Float64 = 0.0
        var scale: Float64 = 0.1
        if (i < t.size && t[i] == UInt8(0x2E)) {
            i += 1
            while (i < t.size && t[i] >= UInt8(0x30) && t[i] <= UInt8(0x39)) {
                frac += scale * Float64(t[i] - UInt8(0x30))
                scale *= 0.1
                hasDigits = true
                i += 1
            }
        }
        if (!hasDigits) { return 0.0 }
        var value = sign * (intPart + frac)
        if (i < t.size && (t[i] == UInt8(0x65) || t[i] == UInt8(0x45))) {
            i += 1
            var expSign: Int64 = 1
            if (i < t.size && (t[i] == UInt8(0x2B) || t[i] == UInt8(0x2D))) {
                if (t[i] == UInt8(0x2D)) { expSign = -1 }
                i += 1
            }
            var exp: Int64 = 0
            while (i < t.size && t[i] >= UInt8(0x30) && t[i] <= UInt8(0x39)) {
                exp = exp * 10 + Int64(t[i] - UInt8(0x30))
                i += 1
            }
            value = value * Float64(pow(10.0, Float64(expSign * exp)))
        }
        value
    }
    public func floatValue(): Float64 {
        let d = doubleValue()
        if (d > 3.4028234663852886e38) { return 3.4028234663852886e38 }
        if (d < -3.4028234663852886e38) { return -3.4028234663852886e38 }
        d
    }
    public func boolValue(): Bool {
        let t = _content.trim()
        var i: Int64 = 0
        if (i < t.size && (t[i] == UInt8(0x2B) || t[i] == UInt8(0x2D))) { i += 1 }
        while (i < t.size && t[i] == UInt8(0x30)) { i += 1 }
        if (i >= t.size) { return false }
        let c = t[i]
        return c == UInt8(0x59) || c == UInt8(0x79) || c == UInt8(0x54) || c == UInt8(0x74) ||
            (c >= UInt8(0x31) && c <= UInt8(0x39))
    }
    public override func cloneObj(): NSObject { NSString(_content) }
    public override func toString(): String { _content }
    public override func equalsObj(other: ?NSObject): Bool { match (other) { case Some(o) => match (o as NSString) { case Some(s) => _content == s._content; case None => false }; case None => false } }
    public override func hashCode(): Int64 { var h: Int64 = 0; for (c in _content.toArray()) { h = 31 * h + Int64(c) }; h }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}