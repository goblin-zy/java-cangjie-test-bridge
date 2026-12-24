package dd_plist.lib_ascii_parse
import std.core.*
import std.convert.*


func octDigit(c: Rune): Int64 {
    if (c >= r'0' && c <= r'7') {
        return Int64(UInt32(c) - UInt32(r'0'))
    }
    return -1
}
protected class EscapeSequenceHandler {
    private var startIndex: Int64
    private var sb: StringBuilder
    private var unicodeReferenceRadix = 0
    private var unicodeReference: Option<StringBuilder> = None
    private let parser: ASCIIPropertyListParser

    public init(sb: StringBuilder, parser: ASCIIPropertyListParser) {
        this.sb = sb
        this.startIndex = parser.index
        this.parser = parser
    }

    public func handleNextChar(c: Rune): Bool {
        match(this.unicodeReferenceRadix) {
            case 8 =>
                return this.handleNextCharOfOctalEscapeSequence(c)
            case 16 =>
                return this.handleNextCharOfHexEscapeSequence(c)
            case _ =>
                return this.handleFirstChar(c)
        }
    }

    public func handleEndofString() {
        let sequence = String(parser.data.slice(startIndex, parser.index - startIndex + 1))
        throw ParseException("The property list contains a string with an incomplete escape sequence: " + sequence)
    }

    public func handleFirstChar(c: Rune): Bool {
        match (c) {
            case r'\\' | r'\"' | r'\'' =>
                sb.append(c)
                return true
            case r'b' =>
                sb.append(r'\b')
                return true
            case r'n' =>
                sb.append(r'\n')
                return true
            case r'r' =>
                sb.append(r'\r')
                return true
            case r't' =>
                sb.append(r'\t')
                return true
            case r'U' | r'u' =>
                this.unicodeReferenceRadix = 16
                this.unicodeReference = Some(StringBuilder(4))
                return false
            case r'0' | r'1' | r'2' | r'3' | r'4' | r'5' | r'6' | r'7' =>
                this.unicodeReferenceRadix = 8
                this.unicodeReference = Some(StringBuilder(3))
                this.unicodeReference.getOrThrow().append(c)
                return false
            case _ =>
                 throw ParseException("The property list contains an invalid escape sequence: \\" + String(c))
        }
    }

    private func handleNextCharOfHexEscapeSequence(c: Rune): Bool {
        if (hexDigit(c) == -1) {
            let sequence = String(parser.data.slice(startIndex, parser.index - startIndex + 1))
            throw ParseException("The property list contains a string with an invalid escape sequence: " + sequence)
        }

        this.unicodeReference.getOrThrow().append(c)
        if (this.unicodeReference.getOrThrow().size == 4) {
            sb.append(String(Rune(Int64.parse(unicodeReference.getOrThrow().toString(), radix: 16))))
            return true
        }
        return false
    }

    private func handleNextCharOfOctalEscapeSequence(c: Rune): Bool {
        if (octDigit(c) == -1) {
            let sequence = String(parser.data.slice(startIndex, parser.index - startIndex + 1))
            throw ParseException("The property list contains a string with an invalid escape sequence: " + sequence)
        }

        this.unicodeReference.getOrThrow().append(c)
        if (this.unicodeReference.getOrThrow().size == 3) {
            sb.append(String(Rune(Int64.parse(unicodeReference.getOrThrow().toString(), radix: 8))))
            return true
        }
        return false
    }
}