package dd_plist.lib_ascii_parse

import dd_plist.lib_ns_types.PropertyListFormatException

// ParseException 是 PropertyListFormatException 的子类，专用于 ASCII 解析阶段，
// 携带行/列位置信息（见 ASCIIPropertyListParser.createParseException）。
public open class ParseException <: PropertyListFormatException {
    public init(message: String) {
        super(message)
    }
    public open override func getClassName(): String {
        "ParseException"
    }
}