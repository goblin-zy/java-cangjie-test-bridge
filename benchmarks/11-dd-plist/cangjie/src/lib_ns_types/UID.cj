package dd_plist.lib_ns_types

import std.collection.*

public class UID <: NSObject {
    private let _name: String
    private let _bytes: Array<UInt8>

    public init(name: String, bytes: Array<UInt8>) { _name = name; _bytes = copyBytes(bytes) }
    public init(name: String, value: Int64) {
        _name = name
        var v = value
        var parts = Array<UInt8>(0, repeat: 0)
        for (_ in 0..8) {
            parts = prependU(parts, UInt8(v & 0xFF))
            v = v >> 8
        }
        var t = Array<UInt8>(0, repeat: 0)
        var started = false
        for (i in 0..parts.size) {
            if (parts[i] != 0 || started || i == parts.size - 1) {
                started = true
                t = appendU(t, parts[i])
            }
        }
        _bytes = t
    }
    public func getName(): String { _name }
    public func getBytes(): Array<UInt8> { copyBytes(_bytes) }
    public override func cloneObj(): NSObject { UID(_name, _bytes) }
    public override func toString(): String {
        let sb = StringBuilder()
        for (b in _bytes) { sb.append(formatHex(Int64(b), 2)) }
        "${sb.toString()} (${_name})"
    }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as UID) {
                case Some(u) =>
                    if (_bytes.size != u._bytes.size || _name != u._name) { return false }
                    for (i in 0.._bytes.size) {
                        if (_bytes[i] != u._bytes[i]) { return false }
                    }
                    true
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 {
        var h = _name.hashCode()
        for (b in _bytes) { h = 31 * h + Int64(b) }
        h
    }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}