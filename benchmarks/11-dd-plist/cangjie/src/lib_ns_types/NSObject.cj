package dd_plist.lib_ns_types

import std.collection.*
import std.core.StringBuilder

public open class NSObject <: Hashable & Equatable<NSObject> {
    public var locationInfo: ?LocationInformation = None
    public open func cloneObj(): NSObject { NSObject() }
    public open func toString(): String { "NSObject" }
    public open func equalsObj(other: ?NSObject): Bool { false }
    public open func hashCode(): Int64 { 0 }
    public open operator func ==(rhs: NSObject): Bool { false }
    public func getLocationInformation(): ?LocationInformation {
        return locationInfo
    }
    public func setLocationInformation<T>(locationInfo: T ) where T<: LocationInformation{
        this.locationInfo = Some(locationInfo)
    }
    public func indent(sb: StringBuilder, level: Int64) {
        for (i in 0..level) {
            sb.append("\t")
        }
    }
}