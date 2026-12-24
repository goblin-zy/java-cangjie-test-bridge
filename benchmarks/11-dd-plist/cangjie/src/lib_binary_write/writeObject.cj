package dd_plist.lib_binary_write
import std.collection.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func writeObject_lambdai_14_5(out: ArrayList < UInt8 >, obj: NSObject, objects: ArrayList < NSObject >, idSize: Int64): Unit {
    func writeFloat64(out: ArrayList < UInt8 >, v: Float64): Unit {
        let bits = v.toBits()
        for(i in 0 .. 8) {
            let shift =(7 - i) * 8
            out.add(UInt8((bits >> shift) & 0xFF))
        }
    }
    func writeSize(out: ArrayList < UInt8 >, value: Int64, size: Int64): Unit {
        for(i in 0 .. size) {
            let shift =(size - 1 - i) * 8
            out.add(UInt8((value >> shift) & 0xFF))
        }
    }
    func findIndex(objects: ArrayList < NSObject >, target: NSObject): Int64 {
        for(i in 0 .. objects.size) {
            if(objects[i].equalsObj(Some(target))) {
                return i
            }
        }
        throw PropertyListFormatException("Object not found in objects list")
    }
    func findStringIndex(objects: ArrayList < NSObject >, key: String): Int64 {
        for(i in 0 .. objects.size) {
            match(objects[i] as NSString) {
                case Some(s) => if(s.getContent() == key) {
                    return i
                }
                case None => continue
            }
        }
        throw PropertyListFormatException("Key not found in objects list")
    }
    match(obj) {
        case _: NSNull => out.add(0x00)
        case n: NSNumber => writeNSNumber(n, out)
        case d: NSDate => out.add(0x33)
        writeFloat64(out, d.getTimestamp())
        case data: NSData => writeIntHeader(out, 0x4, data.length())
        let bytes = data.getBytes()
        for(b in bytes) {
            out.add(b)
        }
        case s: NSString => writeNSString(s, out)
        case uid: UID => let uidBytes = uid.getBytes()
        let len = uidBytes.size
        out.add(UInt8(0x80 + len - 1))
        for(b in uidBytes) {
            out.add(b)
        }
        case arr: NSArray => let elems = arr.getArray()
        let n = elems.size
        writeIntHeader(out, 0xA, n)
        for(elem in elems) {
            let idx = findIndex(objects, elem)
            writeSize(out, idx, idSize)
        }
        case set: NSSet => let n = set.count()
        if(set.isOrdered()) {
            writeIntHeader(out, 0xB, n)
        }
        else {
            writeIntHeader(out, 0xC, n)
        }
        let allObjs = set.allObjects()
        for(elem in allObjs) {
            let idx = findIndex(objects, elem)
            writeSize(out, idx, idSize)
        }
        case dict: NSDictionary => let keys = dict.allKeys()
        let n = keys.size
        writeIntHeader(out, 0xD, n)
        for(k in keys) {
            let idx = findStringIndex(objects, k)
            writeSize(out, idx, idSize)
        }
        for(k in keys) {
            let v = dict.objectForKey(k)
            match(v) {
                case Some(val) => let idx = findIndex(objects, val)
                writeSize(out, idx, idSize)
                case None => throw PropertyListFormatException("Value not found for key: ${k}")
            }
        }
        case _ => throw PropertyListFormatException("Unsupported NSObject type")
    }
}

public func writeObject(out: ArrayList < UInt8 >, obj: NSObject, objects: ArrayList < NSObject >, idSize: Int64): Unit {
    return writeObject_lambdai_14_5(out, obj, objects, idSize)
}