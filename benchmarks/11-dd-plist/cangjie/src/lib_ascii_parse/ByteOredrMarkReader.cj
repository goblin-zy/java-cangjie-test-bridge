package dd_plist.lib_ascii_parse

public class ByteOrderMarkReader {
    public static func detect(bytes: Array<Int64>): Option<String> {
        if (bytes.size > 3) {
            if (bytes[0] == 0x00 && bytes[1] == 0x00 && bytes[2] == 0xFE && bytes[3] == 0xFF) {
                return Some("utf-32be")
            }
            if (bytes[0] == 0xFF && bytes[1] == 0xFE && bytes[2] == 0x00 && bytes[3] == 0x00) {
                return Some("utf-32le")
            }
        }
        if (bytes.size > 2) {
            if (bytes[0] == 0xEF && bytes[1] == 0xBB && bytes[2] == 0xBF) {
                return Some("utf-8")
            }
            if (bytes[0] == 0xFE && bytes[1] == 0xFF) {
                return Some("utf-16be")
            }
            if (bytes[0] == 0xFF && bytes[1] == 0xFE) {
                return Some("utf-16le")
            }
        }
        return None
    }
}