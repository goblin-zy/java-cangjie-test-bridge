package dd_plist.lib_binary_parse

import dd_plist.lib_ns_types.*
import std.math.*

public class binaryParser {
    let bytes: Array<UInt8>
    var offsetSize: Int64 = 0
    var refSize: Int64 = 0
    var numObjects: Int64 = 0
    var topObject: Int64 = 0
    var offsetTable: Int64 = 0
    public init(bytes: Array<UInt8>) { 
        this.bytes = bytes 
    }
    func lengthAndDelta(off: Int64, info: Int64): (Int64, Int64) {
        if (info < 15) { return (info, 1) }
        let intInfo = Int64(this.bytes[off + 1]) % 16
        let lenBytes = Int64(pow(2.0,intInfo))
        if (lenBytes <= 8) {
            let u = readUInt64(this.bytes, off + 2, off + 2 + lenBytes)
            if (u > UInt64(this.bytes.size)) {
                throw PropertyListFormatException("The length integer at offset ${off} is negative or exceeds the maximum supported value")
            }
            return (Int64(u), 2 + lenBytes)
        }
        let value = readUInt(this.bytes, off + 2, off + 2 + lenBytes)
        if (value < 0 || value > this.bytes.size) {
            throw PropertyListFormatException("The length integer at offset ${off} is negative or exceeds the maximum supported value")
        }
        return (value, 2 + lenBytes)
    }
    
}