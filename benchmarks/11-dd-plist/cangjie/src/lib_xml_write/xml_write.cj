package dd_plist.lib_xml_write
import std.collection.*
import std.convert.*
import std.unicode.*

import dd_plist.lib_ns_types.*

func nsObjectToXml_lambdai_11_5(obj: NSObject): String {
    func indentStr(level: Int64): String {
        let sb = StringBuilder()
        for (_ in 0..level) {
            sb.append("  ")
        }
        sb.toString()
    }

    func escapeXml(s: String): String {
        let sb = StringBuilder()
        let runes = s.toRuneArray()
        for (c in runes) {
            if (c == Rune(38)) {
                sb.append("&amp;")
            } else if (c == Rune(60)) {
                sb.append("&lt;")
            } else if (c == Rune(62)) {
                sb.append("&gt;")
            } else if (c == Rune(34)) {
                sb.append("&quot;")
            } else if (c == Rune(39)) {
                sb.append("&apos;")
            } else {
                sb.append(c)
            }
        }
        sb.toString()
    }

    func stripTrailingZeros(s: String): String {
        let runes = s.toRuneArray()
        var mantissaEnd = runes.size
        for (i in 0..runes.size) {
            if (runes[i] == Rune(101) || runes[i] == Rune(69)) {
                mantissaEnd = i
                break
            }
        }
        var hasDot = false
        for (i in 0..mantissaEnd) {
            if (runes[i] == Rune(46)) {
                hasDot = true
                break
            }
        }
        var end = mantissaEnd
        if (hasDot) {
            while (end > 0 && runes[end - 1] == Rune(48)) {
                end -= 1
            }
            if (end > 0 && runes[end - 1] == Rune(46)) {
                end -= 1
            }
        }
        let sb = StringBuilder()
        for (i in 0..end) {
            sb.append(runes[i])
        }
        for (i in mantissaEnd..runes.size) {
            sb.append(runes[i])
        }
        sb.toString()
    }

    func pad2(n: Int64): String {
        if (n < 10) { "0${n}" } else { n.toString() }
    }

    func pad4(n: Int64): String {
        if (n < 10) { "000${n}" } else if (n < 100) { "00${n}" } else if (n < 1000) { "0${n}" } else { n.toString() }
    }

    func floorDiv(a: Int64, b: Int64): Int64 {
        var q = a / b
        if (a % b != 0 && ((a < 0) != (b < 0))) {
            q -= 1
        }
        q
    }

    func formatIso8601(ts: Float64): String {
        let unix = ts + 978307200.0
        var secs = Int64(unix)
        if (unix < 0.0 && Float64(secs) != unix) {
            secs -= 1
        }
        let days = floorDiv(secs, 86400)
        let rem = secs - days * 86400
        let h = rem / 3600
        let mi = (rem % 3600) / 60
        let se = rem % 60
        let z = days + 719468
        let era = floorDiv(z, 146097)
        let doe = z - era * 146097
        let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
        let y = yoe + era * 400
        let doy = doe - (365 * yoe + yoe / 4 - yoe / 100)
        let mp = (5 * doy + 2) / 153
        let d = doy - (153 * mp + 2) / 5 + 1
        let m = if (mp < 10) { mp + 3 } else { mp - 9 }
        let year = if (m <= 2) { y + 1 } else { y }
        "${pad4(year)}-${pad2(m)}-${pad2(d)}T${pad2(h)}:${pad2(mi)}:${pad2(se)}Z"
    }

    func uidToInt64(o: UID): Int64 {
        let bytes = o.getBytes()
        var u: UInt64 = 0
        for (b in bytes) {
            u = u * 256 + UInt64(b)
        }
        let hi = Int64(u >> 32)
        let lo = Int64(u & 0xFFFFFFFF)
        (hi << 32) | lo
    }

    func objectToXml(o: NSObject, level: Int64): String {
        match (o as NSString) {
            case Some(str) =>
                let ind = indentStr(level)
                return "${ind}<string>${escapeXml(str.getContent())}</string>"
            case None => ()
        }

        match (o as NSNumber) {
            case Some(n) =>
                let ind = indentStr(level)
                if (n.isBoolean()) {
                    if (n.boolValue()) {
                        return "${ind}<true/>"
                    } else {
                        return "${ind}<false/>"
                    }
                } else if (n.isInteger()) {
                    return "${ind}<integer>${n.intValue()}</integer>"
                } else {
                    return "${ind}<real>${stripTrailingZeros(realToString(n.doubleValue()))}</real>"
                }
            case None => ()
        }

        match (o as NSData) {
            case Some(d) =>
                let ind = indentStr(level)
                return "${ind}<data>${d.getBase64EncodedData()}</data>"
            case None => ()
        }

        match (o as NSDate) {
            case Some(d) =>
                let ind = indentStr(level)
                return "${ind}<date>${formatIso8601(d.getTimestamp())}</date>"
            case None => ()
        }

        match (o as NSArray) {
            case Some(arr) =>
                let ind = indentStr(level)
                let sb = StringBuilder()
                sb.append(ind)
                if (arr.count() == 0) {
                    sb.append("<array></array>")
                } else {
                    sb.append("<array>\n")
                    for (i in 0..arr.count()) {
                        sb.append(objectToXml(arr.objectAtIndex(i), level + 1))
                        sb.append("\n")
                    }
                    sb.append(ind)
                    sb.append("</array>")
                }
                return sb.toString()
            case None => ()
        }

        match (o as NSDictionary) {
            case Some(dict) =>
                let ind = indentStr(level)
                let sb = StringBuilder()
                let keys = dict.allKeys()
                sb.append(ind)
                if (keys.size == 0) {
                    sb.append("<dict></dict>")
                } else {
                    sb.append("<dict>\n")
                    for (k in keys) {
                        let childIndent = indentStr(level + 1)
                        sb.append(childIndent)
                        sb.append("<key>${escapeXml(k)}</key>\n")
                        match (dict.objectForKey(k)) {
                            case Some(v) =>
                                sb.append(objectToXml(v, level + 1))
                                sb.append("\n")
                            case None =>
                                throw PropertyListFormatException("Missing value for dictionary key: ${k}")
                        }
                    }
                    sb.append(ind)
                    sb.append("</dict>")
                }
                return sb.toString()
            case None => ()
        }

        match (o as NSSet) {
            case Some(set) =>
                let ind = indentStr(level)
                let sb = StringBuilder()
                let objs = set.allObjects()
                sb.append(ind)
                if (objs.size == 0) {
                    sb.append("<array></array>")
                } else {
                    sb.append("<array>\n")
                    for (item in objs) {
                        sb.append(objectToXml(item, level + 1))
                        sb.append("\n")
                    }
                    sb.append(ind)
                    sb.append("</array>")
                }
                return sb.toString()
            case None => ()
        }

        match (o as NSNull) {
            case Some(_) =>
                throw PropertyListFormatException("NSNull cannot be written to XML")
            case None => ()
        }

        match (o as UID) {
            case Some(uid) =>
                let ind = indentStr(level)
                let sb = StringBuilder()
                sb.append(ind)
                sb.append("<dict>\n")
                let childIndent = indentStr(level + 1)
                sb.append(childIndent)
                sb.append("<key>CF")
                sb.append("$")
                sb.append("UID</key>\n")
                sb.append(childIndent)
                sb.append("<integer>${uidToInt64(uid)}</integer>\n")
                sb.append(ind)
                sb.append("</dict>")
                return sb.toString()
            case None => ()
        }

        throw PropertyListFormatException("Unknown NSObject type: ${o.toString()}")
    }

    let content = objectToXml(obj, 0)
    let sb = StringBuilder()
    sb.append("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n")
    sb.append("<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n")
    sb.append("<plist version=\"1.0\">\n")
    sb.append(content)
    sb.append("\n")
    sb.append("</plist>")
    sb.toString()
}
public func nsObjectToXml(obj: NSObject): String {
    return nsObjectToXml_lambdai_11_5(obj)
}