package dd_plist.lib_binary_write
import std.collection.*
import std.convert.*
import std.unicode.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func function_name_lambdai_13_5(root: NSObject): Array < UInt8 > {
    func writeBigEndian(out: ArrayList < UInt8 >, value: Int64, size: Int64): Unit {
        for(i in 0 .. size) {
            let shift =(size - 1 - i) * 8
            let byte =(value >> shift) & 0xFF
            out.add(UInt8(byte))
        }
    }
    let out = ArrayList < UInt8 >()
    out.add(0x62)
    out.add(0x70)
    out.add(0x6C)
    out.add(0x69)
    out.add(0x73)
    out.add(0x74)
    out.add(0x30)
    out.add(0x30)
    let objects = ArrayList < NSObject >()
    assignId(root, objects)
    let numObjects = objects.size
    let idSize: Int64
    if(numObjects < 256) {
        idSize = 1
    }
    else if(numObjects < 65536) {
        idSize = 2
    }
    else {
        idSize = 4
    }
    let offsets = ArrayList < Int64 >()
    for(i in 0 .. numObjects) {
        offsets.add(out.size)
        writeObject(out, objects[i], objects, idSize)
    }
    let offsetTableOffset = out.size
    var maxOffset: Int64 = 0
    for(off in offsets) {
        if(off > maxOffset) {
            maxOffset = off
        }
    }
    let offsetSize: Int64
    if(maxOffset < 256) {
        offsetSize = 1
    }
    else if(maxOffset < 65536) {
        offsetSize = 2
    }
    else if(maxOffset < 4294967296) {
        offsetSize = 4
    }
    else {
        offsetSize = 8
    }
    for(off in offsets) {
        writeBigEndian(out, off, offsetSize)
    }
    for(_ in 0 .. 6) {
        out.add(0x00)
    }
    out.add(UInt8(offsetSize))
    out.add(UInt8(idSize))
    writeBigEndian(out, numObjects, 8)
    writeBigEndian(out, 0, 8)
    writeBigEndian(out, offsetTableOffset, 8)
    return toArray(out)
}

public func nsObjectToBinary(root: NSObject): Array < UInt8 > {
    return function_name_lambdai_13_5(root)
}