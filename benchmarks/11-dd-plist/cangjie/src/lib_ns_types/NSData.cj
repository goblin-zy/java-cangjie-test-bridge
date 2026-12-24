package dd_plist.lib_ns_types

public class NSData <: NSObject {
    private let _bytes: Array<UInt8>

    public init(arr: Array<UInt8>) { _bytes = arr }
    public init(base64: String) { _bytes = decodeBase64(base64) }
    public func getBytes(): Array<UInt8> { _bytes }
    public func length(): Int64 { _bytes.size }
    public func getBase64EncodedData(): String { encodeBase64(_bytes) }
    public override func cloneObj(): NSObject { NSData(copyBytes(_bytes)) }
    public override func toString(): String { getBase64EncodedData() }
    public override func equalsObj(other: ?NSObject): Bool {
        match (other) {
            case Some(o) => match (o as NSData) {
                case Some(d) =>
                    if (_bytes.size != d._bytes.size) { return false }
                    for (i in 0.._bytes.size) {
                        if (_bytes[i] != d._bytes[i]) { return false }
                    }
                    true
                case None => false
            }
            case None => false
        }
    }
    public override func hashCode(): Int64 {
        var h: Int64 = 5
        for (b in _bytes) { h = 67 * h + Int64(b) }
        h
    }
    public override operator func ==(rhs: NSObject): Bool { equalsObj(Some(rhs)) }
}