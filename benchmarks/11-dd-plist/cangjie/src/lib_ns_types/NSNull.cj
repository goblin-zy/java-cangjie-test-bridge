package dd_plist.lib_ns_types

public class NSNull <: NSObject {
    public static let NULL: NSNull = NSNull()
    private init() {}
    public override func cloneObj(): NSObject { this }
    public override func toString(): String { "NSNull" }
    public override func equalsObj(other: ?NSObject): Bool { match (other) { case Some(o) => o is NSNull; case None => false } }
    public override func hashCode(): Int64 { 0 }
    public override operator func ==(rhs: NSObject): Bool { rhs is NSNull }
}