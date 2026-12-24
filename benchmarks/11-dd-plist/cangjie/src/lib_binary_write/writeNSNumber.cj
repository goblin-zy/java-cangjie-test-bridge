package dd_plist.lib_binary_write
import std.collection.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func writeNSNumber_lambdai_14_5(obj: NSNumber, out: ArrayList < UInt8 >): Unit {
    if(obj.isBoolean()) {
        if(obj.boolValue()) {
            out.add(0x09u8)
        }
        else {
            out.add(0x08u8)
        }
    }
    else if(obj.isInteger()) {
        let val = obj.intValue()
        if(val < 0) {
            out.add(0x13u8)
            for(i in 0 .. 8) {
                let shift =(7 - i) * 8
                let byte = UInt8((val >> Int64(shift)) & 0xFF)
                out.add(byte)
            }
        }
        else {
            if(val < 256) {
                out.add(0x10u8)
                out.add(UInt8(val & 0xFF))
            }
            else if(val < 65536) {
                out.add(0x11u8)
                out.add(UInt8((val >> 8) & 0xFF))
                out.add(UInt8(val & 0xFF))
            }
            else if(val < 0x100000000) {
                out.add(0x12u8)
                out.add(UInt8((val >> 24) & 0xFF))
                out.add(UInt8((val >> 16) & 0xFF))
                out.add(UInt8((val >> 8) & 0xFF))
                out.add(UInt8(val & 0xFF))
            }
            else {
                out.add(0x13u8)
                for(i in 0 .. 8) {
                    let shift =(7 - i) * 8
                    let byte = UInt8((val >> Int64(shift)) & 0xFF)
                    out.add(byte)
                }
            }
        }
    }
    else if(obj.isReal()) {
        out.add(0x23u8)
        let bits = obj.doubleValue().toBits()
        for(i in 0 .. 8) {
            let shift =(7 - i) * 8
            let byte = UInt8((bits >> UInt64(shift)) & 0xFFu64)
            out.add(byte)
        }
    }
    else {
        throw PropertyListFormatException("unsupported NSNumber type")
    }
}

public func writeNSNumber(obj: NSNumber, out: ArrayList < UInt8 >): Unit {
    return writeNSNumber_lambdai_14_5(obj, out)
}