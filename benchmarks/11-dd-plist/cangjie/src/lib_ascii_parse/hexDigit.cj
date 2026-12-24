package dd_plist.lib_ascii_parse

public func hexDigit(c: Rune): Int64 {
    if (c >= r'0' && c <= r'9') {
        return Int64(UInt32(c) - UInt32(r'0'))
    } else if (c >= r'a' && c <= r'f') {
        return Int64(UInt32(c) - UInt32(r'a') + 10)
    } else if (c >= r'A' && c <= r'F') {
        return Int64(UInt32(c) - UInt32(r'A') + 10)
    } else {
        return -1
    }
}