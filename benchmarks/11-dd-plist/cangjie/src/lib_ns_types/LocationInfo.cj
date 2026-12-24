package dd_plist.lib_ns_types

public open class LocationInformation {
    public open func toString(): String { "LocationInformation" }
    public open func getDescription(): String { toString() }
}
public class ASCIILocationInformation <: LocationInformation {
    public let lineNo: Int64; public let colNo: Int64; public let offset: Int64
    public init(offset: Int64, lineNo: Int64, colNo: Int64) { this.lineNo = lineNo; this.colNo = colNo;this.offset = offset}
    public override func toString(): String { "line ${lineNo}, column ${colNo}" }
    public func getDescription(): String {
        return "Line: " + this.lineNo.toString() + ", Column: " + this.colNo.toString() + ", Offset: " + this.offset.toString();}
}
public class BinaryLocationInformation <: LocationInformation {
    public let objectId: Int64; public let offset: Int64
    public init(objectId: Int64, offset: Int64) { this.objectId = objectId; this.offset = offset }
    public func getObjectId(): Int64 { objectId }
    public func getOffset(): Int64 { offset }
    public override func toString(): String { "object #${objectId}, offset ${offset}" }
    public override func getDescription(): String { "Object ID: " + objectId.toString() + ", Offset: " + offset.toString() }
}
public class XMLLocationInformation <: LocationInformation {
    public let xpath: String; public let lineNo: Int64; public let colNo: Int64
    public init(xpath: String, lineNo: Int64, colNo: Int64) { this.xpath = xpath; this.lineNo = lineNo; this.colNo = colNo }
    public func getXPath(): String { xpath }
    public func getLineNumber(): Int64 { lineNo }
    public func getColumnNumber(): Int64 { colNo }
    public override func toString(): String { "${xpath}, line ${lineNo}:${colNo}" }
    public override func getDescription(): String { "Line: " + lineNo.toString() + ", Column: " + colNo.toString() + ", XPath: " + xpath }
}