package dd_plist.lib_ns_types

import std.collection.*

public class NSSet <: NSObject {
    private let _d: HashMap<String, NSObject>
    private var _order: ArrayList<NSObject> = ArrayList<NSObject>()
    private var _c: Int64 = 0
    private var _ordered: Bool = false

    public init(ordered: Bool) {
        _d = HashMap<String, NSObject>()
        _ordered = ordered
    }
    public init(objs: Array<NSObject>) {
        _d = HashMap<String, NSObject>()
        for (o in objs) { addObject(o) }
    }
    public func isOrdered(): Bool { _ordered }
    public func addObject(obj: NSObject): Unit {
        _c += 1
        _d.add("set_item_${_c}", obj)
        // 记录插入顺序（ordered set 保序）
        _order.add(obj)
    }
    public func count(): Int64 { _d.size }
    public func containsObject(obj: NSObject): Bool {
        for (v in _order) {
            if (v.equalsObj(Some(obj))) { return true }
        }
        false
    }
    public func allObjects(): Array<NSObject> {
        // 按插入顺序返回
        let arr = Array<NSObject>(_order.size, repeat: NSNull.NULL)
        for (i in 0.._order.size) { arr[i] = _order[i] }
        arr
    }
    public override func cloneObj(): NSObject { NSSet(allObjects()) }
    public override func toString(): String {
        let sb = StringBuilder()
        sb.append("NSSet{")
        var first = true
        for (o in allObjects()) {
            if (!first) { sb.append(", ") }
            first = false
            sb.append(o.toString())
        }
        sb.append("}")
        sb.toString()
    }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as NSSet) {
                case Some(s) =>
                    if (_d.size != s._d.size) {
                        false
                    } else {
                        var allFound = true
                        for (v in allObjects()) {
                            if (!s.containsObject(v)) {
                                allFound = false
                                break
                            }
                        }
                        allFound
                    }
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 { 7 + 29 * _d.size }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}