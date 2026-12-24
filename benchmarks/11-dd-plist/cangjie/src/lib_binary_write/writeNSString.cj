package dd_plist.lib_binary_write
import std.collection.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func writeNSString_lambdai_14_5(obj: NSString, out: ArrayList < UInt8 >): Unit {
    let content = obj.getContent()
    let runes = content.toRuneArray()
    var allASCII = true
    for(r in runes) {
        if(UInt32(r) > 127) {
            allASCII = false
            break
        }
    }
    if(allASCII) {
        writeIntHeader(out, 0x5, runes.size)
        for(r in runes) {
            out.add(UInt8(UInt32(r)))
        }
    }
    else {
        let utf16Bytes = ArrayList < UInt8 >()
        for(r in runes) {
            let cp = UInt32(r)
            if(cp <= 0xFFFF) {
                utf16Bytes.add(UInt8((cp >> 8) & 0xFF))
                utf16Bytes.add(UInt8(cp & 0xFF))
            }
            else {
                let cpOffset = cp - 0x10000
                let high = 0xD800 +(cpOffset >> 10)
                let low = 0xDC00 +(cpOffset & 0x3FF)
                utf16Bytes.add(UInt8((high >> 8) & 0xFF))
                utf16Bytes.add(UInt8(high & 0xFF))
                utf16Bytes.add(UInt8((low >> 8) & 0xFF))
                utf16Bytes.add(UInt8(low & 0xFF))
            }
        }
        let codeUnitCount = utf16Bytes.size / 2
        writeIntHeader(out, 0x6, codeUnitCount)
        out.add(all: utf16Bytes)
    }
}

public func writeNSString(obj: NSString, out: ArrayList < UInt8 >): Unit {
    return writeNSString_lambdai_14_5(obj, out)
}