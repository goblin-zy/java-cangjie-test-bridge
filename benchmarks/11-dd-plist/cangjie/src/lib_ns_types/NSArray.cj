package dd_plist.lib_ns_types

import std.collection.*

public class NSArray <: NSObject {
    private var _arr: Array<NSObject>

    public init(len: Int64) { _arr = Array<NSObject>(len, repeat: NSNull.NULL) }
    public init(elems: Array<NSObject>) {
        _arr = Array<NSObject>(elems.size, repeat: NSNull.NULL)
        for (i in 0..elems.size) { _arr[i] = elems[i] }
    }
    public func objectAtIndex(i: Int64): NSObject { _arr[i] }
    public func setValue(idx: Int64, value: NSObject): Unit { _arr[idx] = value }
    public func count(): Int64 { _arr.size }
    public func getArray(): Array<NSObject> { _arr }
    public func containsObject(obj: NSObject): Bool {
        for (e in _arr) {
            if (e.equalsObj(Some(obj))) { return true }
        }
        false
    }
    public func lastObject(): NSObject {
        if (_arr.size == 0) { NSNull.NULL } else { _arr[_arr.size - 1] }
    }
    public override func cloneObj(): NSObject {
        let c = Array<NSObject>(_arr.size, repeat: NSNull.NULL)
        for (i in 0.._arr.size) { c[i] = _arr[i].cloneObj() }
        NSArray(c)
    }
    public override func toString(): String {
        let sb = StringBuilder()
        sb.append("[")
        for (i in 0.._arr.size) {
            if (i > 0) { sb.append(", ") }
            sb.append(_arr[i].toString())
        }
        sb.append("]")
        sb.toString()
    }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as NSArray) {
                case Some(a) =>
                    if (_arr.size != a._arr.size) { return false }
                    for (i in 0.._arr.size) {
                        if (!_arr[i].equalsObj(Some(a._arr[i]))) { return false }
                    }
                    true
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 { 7 + 89 * _arr.size }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}