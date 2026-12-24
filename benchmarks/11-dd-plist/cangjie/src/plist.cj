package dd_plist

import std.fs.*
import dd_plist.lib_ns_types.*
import dd_plist.lib_xml_parse.*
import dd_plist.lib_xml_write.*
import dd_plist.lib_binary_parse.*
import dd_plist.lib_binary_write.*
import dd_plist.lib_ascii_parse.*
import dd_plist.lib_ascii_write.*
import dd_plist.lib_encoding.*

// ===== XML =====
public func parseXml(data: Array<UInt8>): NSObject {
    let text = decodePlistBytes(data)
    parseXmlToNSObject(text)
}

public func parseXmlString(text: String): NSObject {
    parseXmlToNSObject(text)
}

public func toXml(obj: NSObject): String {
    nsObjectToXml(obj)
}

public func writeXmlFile(path: String, obj: NSObject): Unit {
    let f = File(path, OpenMode.Write)
    f.write(toXml(obj).toArray())
    f.close()
}

// ===== Binary =====
public func parseBinary(data: Array<UInt8>): NSObject {
    parseBinaryToNSObject(data)
}

public func parseBinaryFile(path: String): NSObject {
    let bytes = File.readFrom(path)
    parseBinaryToNSObject(bytes)
}

public func toBinary(obj: NSObject): Array<UInt8> {
    nsObjectToBinary(obj)
}

public func writeBinaryFile(path: String, obj: NSObject): Unit {
    let f = File(path, OpenMode.Write)
    f.write(toBinary(obj))
    f.close()
}

// ===== ASCII =====
public func parseAscii(text: String): NSObject {
    ASCIIPropertyListParser.parse(text)
}

public func parseAsciiFile(path: String): NSObject {
    let bytes = File.readFrom(path)
    ASCIIPropertyListParser.parse(Array<Int64>(bytes.size, {i => Int64(bytes[i])}))
}

// ===== ASCII write =====
public func toAscii(obj: NSObject): String {
    ASCIIPropertyListWriter.write(obj)
}

public func toAsciiGnuStep(obj: NSObject): String {
    ASCIIPropertyListWriter.write(obj, gnuStep: true)
}

public func writeAsciiFile(path: String, obj: NSObject): Unit {
    ASCIIPropertyListWriter.writeToFile(obj, path)
}

public func writeAsciiGnuStepFile(path: String, obj: NSObject): Unit {
    ASCIIPropertyListWriter.writeToFile(obj, path, gnuStep: true)
}

// ===== Auto-detect =====
public func parseAny(data: Array<UInt8>): NSObject {
    var i: Int64 = 0
    if (data.size >= 3 && data[0] == UInt8(0xEF) && data[1] == UInt8(0xBB) && data[2] == UInt8(0xBF)) {
        i = 3
    }
    // 处理 UTF-16 / UTF-32 BOM：先解码成文本，再按首字符判断 XML 还是 ASCII
    let hasUtf16Or32Bom =
        (data.size >= 4 && data[0] == UInt8(0x00) && data[1] == UInt8(0x00) && data[2] == UInt8(0xFE) && data[3] == UInt8(0xFF)) ||
        (data.size >= 4 && data[0] == UInt8(0xFF) && data[1] == UInt8(0xFE) && data[2] == UInt8(0x00) && data[3] == UInt8(0x00)) ||
        (data.size >= 2 && data[0] == UInt8(0xFE) && data[1] == UInt8(0xFF)) ||
        (data.size >= 2 && data[0] == UInt8(0xFF) && data[1] == UInt8(0xFE))
    if (hasUtf16Or32Bom) {
        let text = decodePlistBytes(data)
        var k: Int64 = 0
        while (k < text.size) {
            let c = text[k]
            if (c == UInt8(32) || c == UInt8(9) || c == UInt8(10) || c == UInt8(13)) {
                k += 1
            } else {
                break
            }
        }
        if (k < text.size && text[k] == UInt8(0x3C)) {
            return parseXmlString(text)
        }
        return ASCIIPropertyListParser.parse(text)
    }
    while (i < data.size) {
        let c = data[i]
        if (c == UInt8(32) || c == UInt8(9) || c == UInt8(10) || c == UInt8(13)) {
            i += 1
        } else {
            break
        }
    }
    if (i >= data.size) {
        throw PropertyListFormatException("plist: input is empty")
    }
    let first = data[i]
    if (first == UInt8(0x62)) {
        let magic: Array<UInt8> = [0x62, 0x70, 0x6C, 0x69, 0x73, 0x74]
        if (i + 6 <= data.size && data[i..i+6] == magic) {
            return parseBinaryToNSObject(data[i..])
        }
        throw PropertyListFormatException("plist: unknown format")
    }
    if (first == UInt8(0x28) || first == UInt8(0x7B) || first == UInt8(0x2F)) {
        return ASCIIPropertyListParser.parse(Array<Int64>(data.size, {j => Int64(data[j])}))
    }
    if (first == UInt8(0x3C)) {
        return parseXmlToNSObject(decodePlistBytes(data[i..]))
    }
    if (first == UInt8(0xFF) || first == UInt8(0xFE)) {
        return ASCIIPropertyListParser.parse(Array<Int64>(data.size, {j => Int64(data[j])}))
    }
    // 无 BOM 的 UTF-16BE / UTF-32BE（以 NUL 开头），交给 decodePlistBytes 识别
    let noBomUtf16Be = data.size >= 2 && data[i] == UInt8(0x00) && data[i + 1] != UInt8(0x00)
    let noBomUtf32Be = data.size >= 4 && data[i] == UInt8(0x00) && data[i + 1] == UInt8(0x00) && data[i + 2] == UInt8(0x00) && data[i + 3] != UInt8(0x00)
    if (noBomUtf16Be || noBomUtf32Be) {
        let text = decodePlistBytes(data)
        var k: Int64 = 0
        while (k < text.size) {
            let c = text[k]
            if (c == UInt8(32) || c == UInt8(9) || c == UInt8(10) || c == UInt8(13)) {
                k += 1
            } else {
                break
            }
        }
        if (k < text.size && text[k] == UInt8(0x3C)) {
            return parseXmlString(text)
        }
        return ASCIIPropertyListParser.parse(text)
    }
    throw PropertyListFormatException("plist: unknown format")
}