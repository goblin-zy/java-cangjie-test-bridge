package dd_plist.lib_ascii_write

import std.core.StringBuilder
import dd_plist.lib_ns_types.*
import std.fs.*
import std.convert.*

public class ASCIIPropertyListWriter {
    private let gnuStep: Bool
    private var sb: StringBuilder

    private init(gnuStep: Bool) {
        this.gnuStep = gnuStep
        this.sb = StringBuilder()
    }

    public static func write(root: NSObject, gnuStep!: Bool = false): String {
        let writer = ASCIIPropertyListWriter(gnuStep)
        writer.writeObject(root, 0)
        writer.sb.toString()
    }

    public static func writeToFile(root: NSObject, path: String, gnuStep!: Bool = false): Unit {
        let content = write(root, gnuStep: gnuStep)
        let f = File(path, OpenMode.Write)
        f.write(content.toArray())
        f.close()
    }

    // ========== 分发 ==========
    private func writeObject(obj: NSObject, level: Int64): Unit {
        if (obj is NSString) { writeNSString((obj as NSString).getOrThrow(), level) }
        else if (obj is NSNumber) { writeNSNumber((obj as NSNumber).getOrThrow(), level) }
        else if (obj is NSDate) { writeNSDate((obj as NSDate).getOrThrow(), level) }
        else if (obj is NSData) { writeNSData((obj as NSData).getOrThrow(), level) }
        else if (obj is NSDictionary) { writeNSDictionary((obj as NSDictionary).getOrThrow(), level) }
        else if (obj is NSArray) { writeNSArray((obj as NSArray).getOrThrow(), level) }
        else if (obj is NSSet) { writeNSSet((obj as NSSet).getOrThrow(), level) }
        else if (obj is UID) { writeUID((obj as UID).getOrThrow(), level) }
        else if (obj is NSNull) { throw PropertyListFormatException("NSNull cannot be written to ASCII") }
    }

    // ========== 叶子类型 ==========
    private func writeNSString(str: NSString, level: Int64) {
        str.indent(sb, level)
        sb.append("\"")
        sb.append(escapeString(str.getContent()))
        sb.append("\"")
    }

    private func writeNSNumber(num: NSNumber, level: Int64) {
        num.indent(sb, level)
        if (gnuStep) {
            match (num.getType()) {
                case NumberType.INTEGER =>
                    sb.append("<*I")
                    sb.append(num.intValue())
                    sb.append(">")
                case NumberType.REAL =>
                    sb.append("<*R")
                    sb.append(num.toString())
                    sb.append(">")
                case NumberType.BOOLEAN =>
                    sb.append(if (num.boolValue()) { "<*BY>" } else { "<*BN>" })
            }
        } else {
            match (num.getType()) {
                case NumberType.BOOLEAN =>
                    sb.append(if (num.boolValue()) { "YES" } else { "NO" })
                case NumberType.INTEGER | NumberType.REAL =>
                    sb.append(num.toString())
            }
        }
    }

    private func writeNSData(data: NSData, level: Int64) {
        data.indent(sb, level)
        sb.append('<')
        var indexOfLastNewLine = sb.size
        let bytes = data.getBytes()
        let hexChars = "0123456789abcdef".toRuneArray()

        for (i in 0..bytes.size) {
            let b = Int64(bytes[i])
            sb.append(hexChars[b / 16])
            sb.append(hexChars[b % 16])

            if (sb.size - indexOfLastNewLine > 80) {
                sb.append("\n")
                indexOfLastNewLine = sb.size
            } else if ((i + 1) % 2 == 0 && i != bytes.size - 1) {
                sb.append(' ')
            }
        }
        sb.append('>')
    }

    private func writeNSDate(date: NSDate, level: Int64) {
        date.indent(sb, level)
        let ts = date.getTimestamp()
        let (y, mo, d, h, mi, s) = tsToComponents(ts)

        if (gnuStep) {
            sb.append("<*D" + pad4(y) + "-" + pad2(mo) + "-" + pad2(d) + " " + pad2(h) + ":" + pad2(mi) + ":" + pad2(s) + " +0000>")
        } else {
            sb.append('"' + pad4(y) + "-" + pad2(mo) + "-" + pad2(d) + "T" + pad2(h) + ":" + pad2(mi) + ":" + pad2(s) + "Z" + '"')
        }
    }

    // ========== 容器类型 ==========
    private func writeNSDictionary(dict: NSDictionary, level: Int64) {
        dict.indent(sb, level)
        sb.append("{\n")

        let keys = dict.allKeys()
        for (key in keys) {
            let val = dict.objectForKey(key).getOrThrow()
            dict.indent(sb, level + 1)
            sb.append('"')
            sb.append(escapeString(key))
            sb.append("\" =")

            if (val is NSDictionary || val is NSArray || val is NSData) {
                sb.append('\n')
                writeObject(val, level + 2)
            } else {
                sb.append(' ')
                writeObject(val, 0)
            }
            sb.append(";\n")
        }

        dict.indent(sb, level)
        sb.append('}')
    }

    private func writeNSArray(arr: NSArray, level: Int64) {
        arr.indent(sb, level)
        sb.append('(')
        var indexOfLastNewLine = sb.size
        let items = arr.getArray()

        for (i in 0..items.size) {
            let obj = items[i]
            if (obj is NSDictionary || obj is NSArray || obj is NSData) {
                if (indexOfLastNewLine != sb.size) {
                    sb.append('\n')
                    indexOfLastNewLine = sb.size
                }
                writeObject(obj, level + 1)
            } else {
                if (i != 0) { sb.append(' ') }
                writeObject(obj, 0)
            }

            if (i != items.size - 1) { sb.append(',') }
            if (sb.size - indexOfLastNewLine > 80) {
                sb.append('\n')
                indexOfLastNewLine = sb.size
            }
        }
        sb.append(')')
    }

    private func writeNSSet(set: NSSet, level: Int64) {
        writeNSArray(NSArray(set.allObjects()), level)
    }

    private func writeUID(uid: UID, level: Int64) {
        let hex = StringBuilder()
        for (b in uid.getBytes()) {
            hex.append(formatHex(Int64(b), 2))
        }
        writeNSString(NSString(hex.toString()), level)
    }

    // ========== 辅助 ==========
    private func escapeString(str: String): String {
        var out = StringBuilder()
        for (c in str.toRuneArray()) {
            if (UInt32(c) > 127) {
                let hex = UInt32(c).format("04X")
                out.append("\\U" + hex)
            } else if (c == r'\\') { out.append("\\\\") }
            else if (c == r'\"') { out.append("\\\"") }
            else if (c == r'\b') { out.append("\\b") }
            else if (c == r'\n') { out.append("\\n") }
            else if (c == r'\r') { out.append("\\r") }
            else if (c == r'\t') { out.append("\\t") }
            else { out.append(c) }
        }
        out.toString()
    }

    private func tsToComponents(ts: Float64): (Int64, Int64, Int64, Int64, Int64, Int64) {
        func isLeap(yr: Int64): Bool { (yr % 4 == 0 && yr % 100 != 0) || (yr % 400 == 0) }
        var totalDays = Int64(ts / 86400.0)
        let daySeconds = Int64(ts) - totalDays * 86400
        let h = daySeconds / 3600
        let mi = (daySeconds % 3600) / 60
        let s = daySeconds % 60
        var y: Int64 = 2001
        while (true) {
            let yd = if (isLeap(y)) { 366 } else { 365 }
            if (totalDays < yd) { break }
            totalDays -= yd
            y++
        }
        let mdays = [31, if (isLeap(y)) { 29 } else { 28 }, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        var mo: Int64 = 1
        while (mo <= 12 && totalDays >= mdays[mo - 1]) {
            totalDays -= mdays[mo - 1]
            mo++
        }
        (y, mo, totalDays + 1, h, mi, s)
    }

    private func pad2(n: Int64): String {
        if (n < 10) { "0" + n.toString() } else { n.toString() }
    }

    private func pad4(n: Int64): String {
        let s = n.toString()
        "0000"[s.size..] + s
    }
}