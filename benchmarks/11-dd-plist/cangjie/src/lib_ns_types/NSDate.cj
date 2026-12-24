package dd_plist.lib_ns_types

import std.convert.*

public class NSDate <: NSObject {
    public static let APPLE_EPOCH_SEC: Int64 = 978307200
    private let _ts: Float64
    public init(text: String) {
        // 严格解析，非法输入抛异常。
        // 支持两种格式：Apple "YYYY-MM-DDTHH:MM:SSZ"（20 字符）与 GNUstep "YYYY-MM-DD HH:MM:SS +ZZZZ"（25 字符）
        let t = text
        let apple = t.size == 20
        let gnu = t.size == 25 && t[10] == UInt8(0x20) && t[19] == UInt8(0x20)
        if (!apple && !gnu) {
            throw PropertyListFormatException("Invalid date string: " + text)
        }
        if (t[4] != UInt8(0x2D) || t[7] != UInt8(0x2D) || t[13] != UInt8(0x3A) || t[16] != UInt8(0x3A)) {
            throw PropertyListFormatException("Invalid date string: " + text)
        }
        if (apple && (t[10] != UInt8(0x54) || t[19] != UInt8(0x5A))) {
            throw PropertyListFormatException("Invalid date string: " + text)
        }
        let y = _strictI64(t, 0, 4)
        let mo = _strictI64(t, 5, 7)
        let d = _strictI64(t, 8, 10)
        let h = _strictI64(t, 11, 13)
        let mi = _strictI64(t, 14, 16)
        let s = _strictI64(t, 17, 19)
        if (mo < 1 || mo > 12 || d < 1 || d > 31 || h < 0 || h > 23 || mi < 0 || mi > 59 || s < 0 || s > 59) {
            throw PropertyListFormatException("Invalid date value: " + text)
        }
        _ts = _calcEpoch(y, mo, d, h, mi, s)
    }
    public init(ts: Float64) { _ts = ts }
    public func getTimestamp(): Float64 { _ts }
    public override func cloneObj(): NSObject { NSDate(_ts) }
    public override func toString(): String { "<NSDate: ${_ts}s>" }
    public override func equalsObj(other: ?NSObject): Bool { match (other) { case Some(o) => match (o as NSDate) { case Some(d) => _ts == d._ts; case None => false }; case None => false } }
    public override func hashCode(): Int64 { Int64(_ts * 1000.0) }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}
private func _strictI64(str: String, start: Int64, end: Int64): Int64 {
    match (Int64.tryParse(str[start..end])) {
        case Some(v) => v
        case None => throw PropertyListFormatException("Invalid date field: " + str[start..end])
    }
}
private func _calcEpoch(y:Int64,mo:Int64,d:Int64,h:Int64,mi:Int64,s:Int64):Float64 {
    func isLeap(yr: Int64): Bool { (yr % 4 == 0 && yr % 100 != 0) || (yr % 400 == 0) }
    var days: Int64 = 0
    for (yr in 2001..y) { days += if (isLeap(yr)) { 366 } else { 365 } }
    let mdays = [31, if (isLeap(y)) { 29 } else { 28 }, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for (m in 1..mo) { days += mdays[m-1] }
    days += d - 1
    Float64(days)*86400.0 + Float64(h)*3600.0 + Float64(mi)*60.0 + Float64(s)
}