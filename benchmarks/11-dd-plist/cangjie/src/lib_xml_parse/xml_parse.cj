package dd_plist.lib_xml_parse
import std.core.StringBuilder
import std.convert.*
import std.unicode.*
import std.collection.ArrayList

import dd_plist.lib_ns_types.*

func parseXmlToNSObject_lambdai_11_5(text: String): NSObject {
    let runes = text.toRuneArray()
    let len = runes.size
    var pos: Int64 = 0
    var line: Int64 = 1
    var col: Int64 = 1
    // 记录文档 DOCTYPE 的名字（如 <!DOCTYPE plist ...> → "plist"），用于对齐 Java 原版
    // XMLPropertyListParser 对"根元素是否必须包裹 <plist>"的判断（issue30）
    var doctypeName: String = ""

    func advance(): Unit {
        if (pos < len) {
            let c = runes[pos]
            pos += 1
            if (c == r'\n') {
                line += 1
                col = 1
            } else {
                col += 1
            }
        }
    }

    func isXMLSpace(c: Rune): Bool {
        c == r' ' || c == r'\t' || c == r'\n' || c == r'\r'
    }

    func runesSubstring(start: Int64, end: Int64): String {
        let sb = StringBuilder()
        for (i in start..end) {
            sb.append(runes[i])
        }
        sb.toString()
    }

    func skipWs(): Unit {
        while (pos < len && isXMLSpace(runes[pos])) {
            advance()
        }
    }

    func readName(): String {
        let sb = StringBuilder()
        var consumed = false
        while (pos < len) {
            let c = runes[pos]
            if (c == r'>' || c == r'/' || c == r'=' || isXMLSpace(c)) {
                break
            }
            sb.append(c)
            advance()
            consumed = true
        }
        if (!consumed) {
            throw PropertyListFormatException("Expected tag name")
        }
        sb.toString()
    }

    func skipPI(): Unit {
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Malformed processing instruction")
        }
        advance()
        if (pos >= len || runes[pos] != r'?') {
            throw PropertyListFormatException("Malformed processing instruction")
        }
        advance()
        while (pos + 1 < len && !(runes[pos] == r'?' && runes[pos + 1] == r'>')) {
            advance()
        }
        if (pos + 1 >= len) {
            throw PropertyListFormatException("Unterminated processing instruction")
        }
        advance()
        advance()
    }

    func skipComment(): Unit {
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Malformed comment")
        }
        advance()
        if (pos >= len || runes[pos] != r'!') {
            throw PropertyListFormatException("Malformed comment")
        }
        advance()
        if (pos >= len || runes[pos] != r'-') {
            throw PropertyListFormatException("Malformed comment")
        }
        advance()
        if (pos >= len || runes[pos] != r'-') {
            throw PropertyListFormatException("Malformed comment")
        }
        advance()
        while (pos + 2 < len && !(runes[pos] == r'-' && runes[pos + 1] == r'-' && runes[pos + 2] == r'>')) {
            advance()
        }
        if (pos + 2 >= len) {
            throw PropertyListFormatException("Unterminated comment")
        }
        advance()
        advance()
        advance()
    }

    func skipDoctype(): Unit {
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Malformed DOCTYPE declaration")
        }
        advance()
        if (pos >= len || runes[pos] != r'!') {
            throw PropertyListFormatException("Malformed DOCTYPE declaration")
        }
        advance()
        let _ = readName()   // 跳过 "DOCTYPE" 关键字
        skipWs()
        doctypeName = readName()  // 读取文档类型名（<!DOCTYPE plist ...> → "plist"）
        var bracketDepth: Int64 = 0
        while (pos < len) {
            let c = runes[pos]
            if (c == r'[') {
                bracketDepth += 1
                advance()
            } else if (c == r']') {
                bracketDepth -= 1
                advance()
            } else if (c == r'>' && bracketDepth <= 0) {
                advance()
                return
            } else {
                advance()
            }
        }
        throw PropertyListFormatException("Unterminated DOCTYPE declaration")
    }

    func skipXmlMisc(): Unit {
        while (pos < len) {
            let c = runes[pos]
            if (isXMLSpace(c)) {
                advance()
            } else if (c == r'<' && pos + 1 < len && runes[pos + 1] == r'?') {
                skipPI()
            } else if (c == r'<' && pos + 1 < len && runes[pos + 1] == r'!') {
                if (pos + 3 < len && runes[pos + 2] == r'-' && runes[pos + 3] == r'-') {
                    skipComment()
                } else {
                    skipDoctype()
                }
            } else {
                break
            }
        }
    }

    func parseAttrsAndEnd(): Bool {
        skipWs()
        if (pos >= len) {
            throw PropertyListFormatException("Unterminated start tag")
        }
        let c = runes[pos]
        if (c == r'>') {
            advance()
            return false
        }
        if (c == r'/') {
            advance()
            skipWs()
            if (pos >= len || runes[pos] != r'>') {
                throw PropertyListFormatException("Malformed self-closing tag")
            }
            advance()
            return true
        }
        while (pos < len && runes[pos] != r'=' && !isXMLSpace(runes[pos]) && runes[pos] != r'>' && runes[pos] != r'/') {
            advance()
        }
        skipWs()
        if (pos < len && runes[pos] == r'=') {
            advance()
            skipWs()
            if (pos >= len) {
                throw PropertyListFormatException("Unterminated attribute value")
            }
            let q = runes[pos]
            if (q != r'"' && q != r"'") {
                throw PropertyListFormatException("Malformed attribute value")
            }
            advance()
            while (pos < len && runes[pos] != q) {
                advance()
            }
            if (pos >= len) {
                throw PropertyListFormatException("Unterminated attribute value")
            }
            advance()
        }
        return parseAttrsAndEnd()
    }

    func readText(): String {
        let sb = StringBuilder()
        while (pos < len && runes[pos] != r'<') {
            let c = runes[pos]
            if (c == r'&') {
                advance()
                let entStart = pos
                while (pos < len && runes[pos] != r';') {
                    advance()
                }
                if (pos >= len) {
                    throw PropertyListFormatException("Unterminated XML entity")
                }
                let ent = runesSubstring(entStart, pos)
                advance()
                match (ent) {
                    case "amp" => sb.append(r'&')
                    case "lt" => sb.append(r'<')
                    case "gt" => sb.append(r'>')
                    case "quot" => sb.append(r'"')
                    case "apos" => sb.append(r"'")
                    case _ =>
                        // 数字字符引用 &#NNNN; 与 &#xHHHH;（XML 规范，对齐 Java 原版行为，见 issue21）
                        let entRunes = ent.toRuneArray()
                        if (entRunes.size >= 2 && entRunes[0] == r'#') {
                            var radix: Int64 = 10
                            var idx: Int64 = 1
                            if (entRunes[1] == r'x' || entRunes[1] == r'X') {
                                radix = 16
                                idx = 2
                            }
                            if (idx >= entRunes.size) {
                                throw PropertyListFormatException("Invalid numeric character reference")
                            }
                            let numSb = StringBuilder()
                            while (idx < entRunes.size) {
                                numSb.append(entRunes[idx])
                                idx += 1
                            }
                            var cp: Int64 = 0
                            try {
                                cp = Int64.parse(numSb.toString(), radix: radix)
                            } catch (_) {
                                throw PropertyListFormatException("Invalid numeric character reference")
                            }
                            // XML 规范禁止引用代理区与超出 Unicode 范围的码点
                            if (cp < 0 || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
                                throw PropertyListFormatException("Invalid numeric character reference")
                            }
                            sb.append(Rune(cp))
                        } else {
                            sb.append("&${ent};")
                        }
                }
            } else {
                sb.append(c)
                advance()
            }
        }
        sb.toString()
    }

    func expectEndTag(name: String): Unit {
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Expected </${name}>")
        }
        advance()
        if (pos >= len || runes[pos] != r'/') {
            throw PropertyListFormatException("Expected </${name}>")
        }
        advance()
        let actual = readName()
        if (actual != name) {
            throw PropertyListFormatException("Expected </${name}> but found </${actual}>")
        }
        skipWs()
        if (pos >= len || runes[pos] != r'>') {
            throw PropertyListFormatException("Expected </${name}>")
        }
        advance()
    }

    func parseKeyElement(xpath: String, depth: Int64): String {
        if (depth > 512) {
            throw PropertyListFormatException("The nesting depth of the property list exceeds the maximum supported depth of 512")
        }
        skipXmlMisc()
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Expected <key>")
        }
        advance()
        let tag = readName()
        if (tag != "key") {
            throw PropertyListFormatException("Expected <key> but found <${tag}>")
        }
        let selfClosing = parseAttrsAndEnd()
        let locLine = line
        let locCol = col
        var content = ""
        if (!selfClosing) {
            content = readText()
            expectEndTag("key")
        }
        let keyObj = NSString(content)
        keyObj.setLocationInformation(XMLLocationInformation(xpath, locLine, locCol))
        return content
    }

    func parseElement(xpath: String, depth: Int64): NSObject {
        if (depth > 512) {
            throw PropertyListFormatException("The nesting depth of the property list exceeds the maximum supported depth of 512")
        }
        skipXmlMisc()
        if (pos >= len || runes[pos] != r'<') {
            throw PropertyListFormatException("Expected an XML element")
        }
        advance()
        let tag = readName()
        let selfClosing = parseAttrsAndEnd()
        let locLine = line
        let locCol = col
        var elementXPath = xpath
        if (depth == 0) {
            elementXPath = "/plist/${tag}"
        }

        var obj: NSObject = NSNull.NULL
        match (tag) {
            case "array" =>
                let elems = ArrayList<NSObject>()
                if (!selfClosing) {
                    var idx: Int64 = 1
                    while (true) {
                        skipXmlMisc()
                        if (pos >= len) {
                            throw PropertyListFormatException("Unterminated <array>")
                        }
                        if (runes[pos] == r'<' && pos + 1 < len && runes[pos + 1] == r'/') {
                            expectEndTag("array")
                            break
                        }
                        if (runes[pos] != r'<') {
                            throw PropertyListFormatException("Unexpected content in <array>")
                        }
                        let child = parseElement("${elementXPath}/*[${idx}]", depth + 1)
                        elems.add(child)
                        idx += 1
                    }
                }
                let arr = Array<NSObject>(elems.size, repeat: NSNull.NULL)
                for (i in 0..elems.size) {
                    arr[i] = elems[i]
                }
                obj = NSArray(arr)
            case "dict" =>
                let dict = NSDictionary()
                if (!selfClosing) {
                    var nodeIndex: Int64 = 1
                    while (true) {
                        skipXmlMisc()
                        if (pos >= len) {
                            throw PropertyListFormatException("Unterminated <dict>")
                        }
                        if (runes[pos] == r'<' && pos + 1 < len && runes[pos + 1] == r'/') {
                            expectEndTag("dict")
                            break
                        }
                        if (runes[pos] != r'<') {
                            throw PropertyListFormatException("Unexpected content in <dict>")
                        }
                        let key = parseKeyElement("${elementXPath}/*[${nodeIndex}]", depth + 1)
                        nodeIndex += 1
                        let valueObj = parseElement("${elementXPath}/*[${nodeIndex}]", depth + 1)
                        nodeIndex += 1
                        dict.put(key, valueObj)
                    }
                }
                obj = dict
            case "string" =>
                var content = ""
                if (!selfClosing) {
                    content = readText()
                    expectEndTag("string")
                }
                obj = NSString(content)
            case "integer" =>
                var content = ""
                if (!selfClosing) {
                    content = readText()
                    expectEndTag("integer")
                }
                match (Int64.tryParse(content.trim())) {
                    case Some(v) => obj = NSNumber(v)
                    case None => throw PropertyListFormatException("Invalid integer value")
                }
            case "real" =>
                var content = ""
                if (!selfClosing) {
                    content = readText()
                    expectEndTag("real")
                }
                let realText = content.trim()
                match (Float64.tryParse(realText)) {
                    case Some(v) => obj = NSNumber(v)
                    case None =>
                        let lower = realText.toLower()
                        if (lower == "nan") {
                            obj = NSNumber(Float64.NaN)
                        } else if (lower == "+infinity" || lower == "infinity") {
                            obj = NSNumber(1.0 / 0.0)
                        } else if (lower == "-infinity") {
                            obj = NSNumber(-1.0 / 0.0)
                        } else {
                            throw PropertyListFormatException("Invalid real value")
                        }
                }
            case "true" =>
                if (!selfClosing) {
                    readText()
                    expectEndTag("true")
                }
                obj = NSNumber(true)
            case "false" =>
                if (!selfClosing) {
                    readText()
                    expectEndTag("false")
                }
                obj = NSNumber(false)
            case "data" =>
                var content = ""
                if (!selfClosing) {
                    content = readText()
                    expectEndTag("data")
                }
                try {
                    obj = NSData(content)
                } catch (_) {
                    throw PropertyListFormatException("Invalid data element")
                }
            case "date" =>
                var content = ""
                if (!selfClosing) {
                    content = readText()
                    expectEndTag("date")
                }
                if (content.trim().size == 0) {
                    throw PropertyListFormatException("Empty date element")
                }
                obj = NSDate(content.trim())
            case _ =>
                throw PropertyListFormatException("Unexpected element <${tag}> at line ${locLine}, column ${locCol}")
        }

        obj.setLocationInformation(XMLLocationInformation(elementXPath, locLine, locCol))
        return obj
    }

    skipXmlMisc()
    if (pos >= len || runes[pos] != r'<') {
        throw PropertyListFormatException("Expected <plist>")
    }
    advance()
    let rootName = readName()
    if (rootName != "plist") {
        // 对齐 Java 原版 XMLPropertyListParser.parse(Document)：仅当文档带 DOCTYPE plist 时，
        // 根元素允许不包裹 <plist>（直接作为根对象解析，见 issue30）。
        if (doctypeName != "plist") {
            throw PropertyListFormatException("Expected <plist> but found <${rootName}>")
        }
        // 回退到该根元素的开标签起点，交给 parseElement 按普通元素完整解析。
        // 注：回退不修正 line/col（仅诊断信息），根元素 location xpath 记为 /plist/<tag>（Java 为 /<tag>），无行为影响。
        pos -= Int64(rootName.toRuneArray().size) + 1
        return parseElement("", 0)
    }
    let rootSelfClosing = parseAttrsAndEnd()
    if (rootSelfClosing) {
        let n = NSNull.NULL
        n.setLocationInformation(XMLLocationInformation("/plist", line, col))
        return n
    }

    skipXmlMisc()
    if (pos >= len) {
        throw PropertyListFormatException("Expected property list content")
    }
    let result = parseElement("", 0)

    skipXmlMisc()
    if (pos < len && runes[pos] == r'<' && pos + 1 < len && runes[pos + 1] == r'/') {
        expectEndTag("plist")
    } else {
        throw PropertyListFormatException("Expected </plist>")
    }
    return result
}
public func parseXmlToNSObject(text: String): NSObject {
    return parseXmlToNSObject_lambdai_11_5(text)
}