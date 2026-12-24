package dd_plist.lib_ns_types

import std.collection.*

public class NSDictionary <: NSObject {
    public let _d: HashMap<String, NSObject>

    public init() { _d = HashMap<String, NSObject>() }
    public func objectForKey(k: String): ?NSObject { _d.get(k) }
    public func put(k: String, obj: NSObject): Unit { _d.add(k, obj) }
    public func remove(k: String): Unit { _d.remove(k) }
    public func count(): Int64 { _d.size }
    public func containsKey(k: String): Bool { _d.contains(k) }
    public func getDict() { _d}
    public func allKeys(): Array<String> {
        let keys = Array<String>(_d.size, repeat: "")
        var i = 0
        for (k in _d.keys()) { keys[i] = k; i += 1 }
        keys
    }
    public override func cloneObj(): NSObject {
        let c = NSDictionary()
        for (key in _d.keys()) {
            match (_d.get(key)) {
                case Some(v) => c.put(key, v.cloneObj())
                case None => ()
            }
        }
        c
    }
    public override func toString(): String {
        let sb = StringBuilder()
        sb.append("{")
        var first = true
        for (key in _d.keys()) {
            if (!first) { sb.append(", ") }
            first = false
            sb.append("\"")
            sb.append(key)
            sb.append("\": ")
            match (_d.get(key)) {
                case Some(v) => sb.append(v.toString())
                case None => sb.append("null")
            }
        }
        sb.append("}")
        sb.toString()
    }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as NSDictionary) {
                case Some(d) =>
                    if (_d.size != d._d.size) { return false }
                    for (key in _d.keys()) {
                        match (_d.get(key)) {
                            case Some(mv) => match (d._d.get(key)) {
                                case None => return false
                                case Some(ov) => if (!mv.equalsObj(Some(ov))) { return false }
                            }
                            case None => return false
                        }
                    }
                    true
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 { 7 + 83 * _d.size }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}