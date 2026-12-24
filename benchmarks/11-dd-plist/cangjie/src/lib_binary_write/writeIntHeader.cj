package dd_plist.lib_binary_write
import std.collection.*
import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func writeIntHeader_13_5(out: ArrayList < UInt8 >, kind: Int64, value: Int64): Unit {
    if(value < 0) {
        throw PropertyListFormatException("writeIntHeader_13_5: negative value")
    }
    if(value < 15) {
        out.add(UInt8(kind * 16 + value))
    }
    else {
        out.add(UInt8(kind * 16 + 15))
        if(value < 256) {
            out.add(UInt8(0x10))
            out.add(UInt8(value))
        }
        else if(value < 65536) {
            out.add(UInt8(0x11))
            out.add(UInt8((value >> 8) & 0xFF))
            out.add(UInt8(value & 0xFF))
        }
        else {
            out.add(UInt8(0x12))
            out.add(UInt8((value >> 24) & 0xFF))
            out.add(UInt8((value >> 16) & 0xFF))
            out.add(UInt8((value >> 8) & 0xFF))
            out.add(UInt8(value & 0xFF))
        }
    }
}

public func writeIntHeader(out: ArrayList < UInt8 >, kind: Int64, value: Int64): Unit {
    return writeIntHeader_13_5(out, kind, value)
}