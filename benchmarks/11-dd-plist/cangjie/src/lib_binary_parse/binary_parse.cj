package dd_plist.lib_binary_parse
import std.collection.*
import std.convert.*

import dd_plist.lib_ns_types.*
import std.core.*
import std.math.*

func parseBinaryPlist_lambdai_13_5(bytes: Array<UInt8>): NSObject {
    if (!startsWithBytes(bytes, 0, "bplist00")) {
        throw PropertyListFormatException("Invalid header: not bplist00 at offset 0")
    }
    if (bytes.size < 32) {
        throw PropertyListFormatException("Invalid length: file too short")
    }

    let trailerStart = bytes.size - 32
    let offsetSize = readUInt(bytes, trailerStart + 6, trailerStart + 7)
    let refSize = readUInt(bytes, trailerStart + 7, trailerStart + 8)
    let numObjects = readUInt(bytes, trailerStart + 8, trailerStart + 16)
    let topObject = readUInt(bytes, trailerStart + 16, trailerStart + 24)
    let offsetTable = readUInt(bytes, trailerStart + 24, trailerStart + 32)

    if (offsetSize <= 0 || refSize <= 0 || offsetSize > 8 || refSize > 8) {
        throw PropertyListFormatException("Invalid offset size or ref size")
    }
    if (numObjects <= 0 || topObject < 0 || topObject >= numObjects) {
        throw PropertyListFormatException("Invalid object count or top object offset")
    }
    if (offsetTable < 0 || offsetTable > bytes.size) {
        throw PropertyListFormatException("Invalid offset table position")
    }

    let cache = HashMap<Int64, NSObject>()
    let visited = HashSet<Int64>()

    func lengthAndDelta(off: Int64, info: Int64): (Int64, Int64) {
        if (off < 0 || off >= bytes.size) {
            throw PropertyListFormatException("offset out of bounds in length")
        }
        if (info < 15) {
            return (info, 1)
        }
        if (off + 1 >= bytes.size) {
            throw PropertyListFormatException("length offset out of bounds")
        }
        let intInfo = Int64(bytes[off + 1]) % 16
        let lenBytes = Int64(pow(2.0, Float64(intInfo)))
        if (lenBytes <= 0) {
            throw PropertyListFormatException("invalid length size")
        }
        if (off + 2 + lenBytes > bytes.size) {
            throw PropertyListFormatException("length integer exceeds file size")
        }
        if (lenBytes <= 8) {
            let u = readUInt64(bytes, off + 2, off + 2 + lenBytes)
            if (u > UInt64(bytes.size)) {
                throw PropertyListFormatException("length value exceeds file size")
            }
            return (Int64(u), 2 + lenBytes)
        }
        let firstData = off + 2 + lenBytes - 8
        var i = off + 2
        while (i < firstData) {
            if (bytes[i] != UInt8(0)) {
                throw PropertyListFormatException("length value too large")
            }
            i += 1
        }
        let u = readUInt64(bytes, firstData, off + 2 + lenBytes)
        if (u > UInt64(bytes.size)) {
            throw PropertyListFormatException("length value exceeds file size")
        }
        return (Int64(u), 2 + lenBytes)
    }

    func parseObject(ref: Int64, depth: Int64): NSObject {
        if (depth > 512) {
            throw PropertyListFormatException("depth exceeds 512")
        }
        if (cache.contains(ref)) {
            match (cache.get(ref)) {
                case Some(obj) => return obj
                case None => ()
            }
        }
        if (visited.contains(ref)) {
            throw PropertyListFormatException("cyclic reference detected")
        }

        visited.add(ref)
        var result: NSObject = NSNull.NULL
        try {
            if (offsetTable > bytes.size || offsetSize <= 0 || ref < 0 ||
                ref > (bytes.size - offsetTable) / offsetSize) {
                throw PropertyListFormatException("offset out of bounds")
            }
            let entryPos = offsetTable + ref * offsetSize
            let start = readUInt(bytes, entryPos, entryPos + offsetSize)
            if (start < 0 || start >= bytes.size) {
                throw PropertyListFormatException("offset out of bounds")
            }

            let marker = Int64(bytes[start])
            let typ = marker / 16
            let info = marker % 16

            if (typ == 0) {
                if (info == 0) {
                    result = NSNull.NULL
                } else if (info == 8) {
                    result = NSNumber(false)
                } else if (info == 9) {
                    result = NSNumber(true)
                } else {
                    throw PropertyListFormatException("unknown boolean marker at offset ${start}")
                }
            } else if (typ == 1) {
                let len = Int64(pow(2.0, Float64(info)))
                if (len <= 0 || len > 16) {
                    throw PropertyListFormatException("integer length exceeds supported size")
                }
                if (start + 1 + len > bytes.size) {
                    throw PropertyListFormatException("integer length out of bounds")
                }
                var value: Int64 = 0
                if (len <= 8) {
                    value = readIntSigned(bytes, start + 1, start + 1 + len)
                } else {
                    let leadingCount = len - 8
                    let signByte = bytes[start + 1]
                    if ((Int64(signByte) & 0x80) == 0) {
                        for (i in 0..leadingCount) {
                            if (bytes[start + 1 + i] != UInt8(0)) {
                                throw PropertyListFormatException("integer length value out of range")
                            }
                        }
                        let lastStart = start + 1 + leadingCount
                        let u = readUInt64(bytes, lastStart, start + 1 + len)
                        if (u > UInt64(0x7FFFFFFFFFFFFFFF)) {
                            throw PropertyListFormatException("integer length value out of range")
                        }
                        value = Int64(u)
                    } else {
                        for (i in 0..leadingCount) {
                            if (bytes[start + 1 + i] != UInt8(0xFF)) {
                                throw PropertyListFormatException("integer length value out of range")
                            }
                        }
                        let lastStart = start + 1 + leadingCount
                        let lower = readIntSigned(bytes, lastStart, start + 1 + len)
                        if (lower >= 0) {
                            throw PropertyListFormatException("integer length value out of range")
                        }
                        value = lower
                    }
                }
                result = NSNumber(value)
            } else if (typ == 2) {
                let len = Int64(pow(2.0, Float64(info)))
                if (len != 4 && len != 8) {
                    throw PropertyListFormatException("invalid real length")
                }
                if (start + 1 + len > bytes.size) {
                    throw PropertyListFormatException("real length out of bounds")
                }
                let bits = readUInt64(bytes, start + 1, start + 1 + len)
                if (len == 4) {
                    let f32 = Float32.fromBits(UInt32(bits))
                    result = NSNumber(Float64(f32))
                } else {
                    let f64 = Float64.fromBits(bits)
                    result = NSNumber(f64)
                }
            } else if (typ == 3) {
                if (start + 1 + 8 > bytes.size) {
                    throw PropertyListFormatException("date length out of bounds")
                }
                let bits = readUInt64(bytes, start + 1, start + 1 + 8)
                let ts = Float64.fromBits(bits)
                result = NSDate(ts)
            } else if (typ == 4) {
                let (len, delta) = lengthAndDelta(start, info)
                let dataStart = start + delta
                if (len < 0 || dataStart < 0 || dataStart + len > bytes.size) {
                    throw PropertyListFormatException("data length out of bounds")
                }
                result = NSData(copyByte(bytes, dataStart, dataStart + len))
            } else if (typ == 5 || typ == 6 || typ == 7) {
                let (chars, delta) = lengthAndDelta(start, info)
                let dataStart = start + delta
                if (chars < 0 || dataStart < 0 || dataStart > bytes.size) {
                    throw PropertyListFormatException("string offset out of bounds")
                }
                if (dataStart > offsetTable) {
                    throw PropertyListFormatException("string offset out of bounds")
                }
                if (typ == 5) {
                    if (chars > bytes.size - dataStart) {
                        throw PropertyListFormatException("ascii string length out of bounds")
                    }
                    let raw = copyByte(bytes, dataStart, dataStart + chars)
                    result = NSString(String.fromUtf8(raw))
                } else if (typ == 6) {
                    if (chars > (bytes.size - dataStart) / 2) {
                        throw PropertyListFormatException("utf16 string length out of bounds")
                    }
                    let raw = copyByte(bytes, dataStart, dataStart + chars * 2)
                    result = NSString(decodeUtf16BE(raw))
                } else {
                    let byteLen = calcUtf8ByteLen(bytes, dataStart, chars, offsetTable)
                    if (byteLen < 0 || dataStart + byteLen > bytes.size) {
                        throw PropertyListFormatException("utf8 string length out of bounds")
                    }
                    let raw = copyByte(bytes, dataStart, dataStart + byteLen)
                    result = NSString(String.fromUtf8(raw))
                }
            } else if (typ == 8) {
                let len = info + 1
                if (start + 1 + len > bytes.size) {
                    throw PropertyListFormatException("uid length out of bounds")
                }
                let raw = copyByte(bytes, start + 1, start + 1 + len)
                result = UID("", raw)
            } else if (typ == 10) {
                let (len, delta) = lengthAndDelta(start, info)
                let refsStart = start + delta
                if (refsStart < 0 || refsStart > offsetTable) {
                    throw PropertyListFormatException("array offset out of bounds")
                }
                if (len < 0 || len > (offsetTable - refsStart) / refSize) {
                    throw PropertyListFormatException("array length out of bounds")
                }
                let arr = NSArray(len)
                for (j in 0..len) {
                    let refPos = refsStart + j * refSize
                    let childRef = readUInt(bytes, refPos, refPos + refSize)
                    let obj = parseObject(childRef, depth + 1)
                    arr.setValue(j, obj)
                }
                result = arr
            } else if (typ == 11 || typ == 12) {
                let ordered = typ == 11
                let (len, delta) = lengthAndDelta(start, info)
                let refsStart = start + delta
                if (refsStart < 0 || refsStart > offsetTable) {
                    throw PropertyListFormatException("set offset out of bounds")
                }
                if (len < 0 || len > (offsetTable - refsStart) / refSize) {
                    throw PropertyListFormatException("set length out of bounds")
                }
                let set = NSSet(ordered)
                let localRefs = HashSet<Int64>()
                for (j in 0..len) {
                    let refPos = refsStart + j * refSize
                    let childRef = readUInt(bytes, refPos, refPos + refSize)
                    if (!localRefs.contains(childRef)) {
                        localRefs.add(childRef)
                        let obj = parseObject(childRef, depth + 1)
                        set.addObject(obj)
                    }
                }
                result = set
            } else if (typ == 13) {
                let (len, delta) = lengthAndDelta(start, info)
                let refsStart = start + delta
                if (refsStart < 0 || refsStart > offsetTable) {
                    throw PropertyListFormatException("dictionary offset out of bounds")
                }
                if (len < 0 || len > (offsetTable - refsStart) / (2 * refSize)) {
                    throw PropertyListFormatException("dictionary length out of bounds")
                }
                let dict = NSDictionary()
                for (j in 0..len) {
                    let keyRefPos = refsStart + j * refSize
                    let valRefPos = refsStart + len * refSize + j * refSize
                    let keyRef = readUInt(bytes, keyRefPos, keyRefPos + refSize)
                    let valRef = readUInt(bytes, valRefPos, valRefPos + refSize)
                    let keyObj = parseObject(keyRef, depth + 1)
                    let valObj = parseObject(valRef, depth + 1)
                    var keyStr = keyObj.toString()
                    match (keyObj as NSString) {
                        case Some(s) => keyStr = s.getContent()
                        case None => ()
                    }
                    dict.put(keyStr, valObj)
                }
                result = dict
            } else {
                throw PropertyListFormatException("unknown object type at offset ${start}")
            }

            result.setLocationInformation(BinaryLocationInformation(ref, start))
            cache.add(ref, result)
        } catch (e: Exception) {
            visited.remove(ref)
            throw e
        }
        visited.remove(ref)
        return result
    }

    return parseObject(topObject, 0)
}
public func parseBinaryToNSObject(bytes: Array < UInt8 >): NSObject {
    return parseBinaryPlist_lambdai_13_5(bytes)
}