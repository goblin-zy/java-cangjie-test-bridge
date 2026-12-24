package dd_plist.lib_ascii_parse

import dd_plist.lib_encoding.*
import dd_plist.lib_ns_types.*
import std.fs.*
import std.io.*
import std.core.*
import std.collection.*
import std.regex.*

public class ASCIIPropertyListParser { 
    public static let WHITESPACE_SPACE = r' '
    public static let WHITESPACE_TAB = r'\t'
    public static let WHITESPACE_NEWLINE = r'\n'
    public static let WHITESPACE_CARRIAGE_RETURN = r'\r'

    public static let ARRAY_BEGIN_TOKEN = r'('
    public static let ARRAY_END_TOKEN = r')'
    public static let ARRAY_ITEM_DELIMITER_TOKEN = r','

    public static let DICTIONARY_BEGIN_TOKEN = r'{'
    public static let DICTIONARY_END_TOKEN = r'}'
    public static let DICTIONARY_ASSIGN_TOKEN = r'='
    public static let DICTIONARY_ITEM_DELIMITER_TOKEN = r';'

    public static let QUOTEDSTRING_BEGIN_TOKEN = r'"'
    public static let QUOTEDSTRING_END_TOKEN = r'"'
    public static let QUOTEDSTRING_ESCAPE_TOKEN = r'\\'

    public static let DATA_BEGIN_TOKEN = r'<'
    public static let DATA_END_TOKEN = r'>'

    public static let DATA_BASE64_BEGIN_TOKEN = r'['
    public static let DATA_BASE64_END_TOKEN = r']'

    public static let DATA_GSOBJECT_BEGIN_TOKEN = r'*'
    public static let DATA_GSDATE_BEGIN_TOKEN = r'D'
    public static let DATA_GSBOOL_BEGIN_TOKEN = r'B'
    public static let DATA_GSBOOL_TRUE_TOKEN = r'Y'
    public static let DATA_GSBOOL_FALSE_TOKEN = r'N'
    public static let DATA_GSINT_BEGIN_TOKEN = r'I'
    public static let DATA_GSREAL_BEGIN_TOKEN = r'R'

    public static let DATE_DATE_FIELD_DELIMITER = r'-'
    public static let DATE_TIME_FIELD_DELIMITER = r':'
    public static let DATE_GS_DATE_TIME_DELIMITER = r' '
    public static let DATE_APPLE_DATE_TIME_DELIMITER = r'T'
    public static let DATE_APPLE_END_TOKEN = r'Z'

    public static let COMMENT_BEGIN_TOKEN = r'/'
    public static let MULTILINE_COMMENT_SECOND_TOKEN = r'*'
    public static let SINGLELINE_COMMENT_SECOND_TOKEN = r'/'
    public static let MULTILINE_COMMENT_END_TOKEN = r'/'

    public let data: Array<Rune>
    public var index: Int64 = 0
    private var lineNo: Int64 = 1

    private var lineBeginning: Int64 = -1

    public init(data: Array<Rune>) {
        this.data = data
    }

    public init(bytes: Array<Int64>, encoding: String) {
        let u8 = Array<UInt8>(bytes.size, {i => UInt8(bytes[i])})
        if (encoding == "utf-8") {
            var start: Int64 = 0
            if (u8.size >= 3 && u8[0] == UInt8(0xEF) && u8[1] == UInt8(0xBB) && u8[2] == UInt8(0xBF)) {
                start = 3
            }
            try {
                this.data = String.fromUtf8(u8[start..]).toRuneArray()
            } catch (e: Exception) {
                throw ParseException("Invalid UTF-8 sequence in ASCII property list")
            }
        } else {
            this.data = decodePlistBytes(u8).toRuneArray()
        }
    }

    public static func parse(plist: String) {
        let parser = ASCIIPropertyListParser(plist.toRuneArray())
        parser.parz()
    }

    public static func parse(f: File) {
        let bytes = Array<Byte>(f.length, repeat: 0)
        f.read(bytes)
        let to_parse = Array<Int64>(bytes.size, {i => Int64(bytes[i])})
        parse(to_parse)
    }
    
    public static func parse(bytes: Array<Int64>, encoding: String) {
        let parser = ASCIIPropertyListParser(bytes, encoding)
        parser.parz()
    }

    public static func parse(bytes: Array<Int64>) {
        match(ByteOrderMarkReader.detect(bytes)) {
            case Some(encoding) =>
                parse(bytes, encoding)
            case None =>
                parse(bytes, "utf-8")
        }
    }

    private func createParseException(message: String): ParseException {
        ParseException(message + " (line " + this.lineNo.toString() + ", column " + (this.index - this.lineBeginning).toString() + ")")
    }

    private func acceptSequence(sequence: Array<Rune>): Bool {
        if (this.index + sequence.size > this.data.size) {
            return false
        }
        for (i in 0..sequence.size) {
            if (this.data[this.index + i] != sequence[i]) {
                return false
            }
        }
        return true
    }

    private func accept(acceptableSymbol: Rune): Bool {
        return this.index < this.data.size && this.data[this.index] == acceptableSymbol
    }

    private func accept(acceptableSymbols: Array<Rune>): Bool {
        var symbolPresent = false
        if (this.index < this.data.size) {
            for (symbol in acceptableSymbols) {
                if (this.data[this.index] == symbol) {
                    symbolPresent = true
                    break
                }
            }
        }
        return symbolPresent
    }

    private func expect(expectSymbols: Array<Rune>): Unit {
        if (!this.accept(expectSymbols)) {
            var excString = StringBuilder()
            excString.append("Expected '")
            excString.append(expectSymbols[0])
            excString.append("'")
            for (i in 1..expectSymbols.size) {
                excString.append(" or '")
                excString.append(expectSymbols[i])
                excString.append("'")
            }

            if (this.index < this.data.size) {
                excString.append(" but found '")
                excString.append(this.data[this.index])
                excString.append("'")
            }
            else {
                excString.append(" but reached end of input")
            }

            throw this.createParseException(excString.toString())

        }
    }

    private func expect(expectedSymbol: Rune) {
        if (!this.accept(expectedSymbol)) {
            let excString: String
            if (this.index < this.data.size) {
                excString = "Expected '" + String(expectedSymbol) + "' but found '" + 
                String(this.data[this.index]) + "'"
            }
            else {
                excString = "Expected '" + String(expectedSymbol) + "' but reached end of input"
            }
            throw this.createParseException(excString)
        }
    }

    private func read(symbol: Rune) {
        this.expect(symbol)
        this.index++
    }

    private func skip() {
        this.index++
    }

    private func skip(numSymbols: Int64) {
        this.index += numSymbols
    }

    private func trackLineBreak() {
        if (this.data[this.index] == WHITESPACE_NEWLINE) {
            this.lineNo++
            this.lineBeginning = this.index
        }

        if (this.data[this.index] == WHITESPACE_CARRIAGE_RETURN && !(this.index + 1 < this.data.size && this.data[this.index + 1] == WHITESPACE_NEWLINE)) {
            this.lineNo++
            this.lineBeginning = this.index
        }
    }

    private func skipWhitespacesAndComments() {
        var commentSkipped: Bool
        do {
            commentSkipped = false;

            while (this.accept(WHITESPACE_CARRIAGE_RETURN, WHITESPACE_NEWLINE, WHITESPACE_SPACE, WHITESPACE_TAB)) {
                this.trackLineBreak()
                this.skip()
            }

            if (this.acceptSequence(COMMENT_BEGIN_TOKEN, SINGLELINE_COMMENT_SECOND_TOKEN)) {
                this.skip(2)
                this.readInputUntil(WHITESPACE_CARRIAGE_RETURN, WHITESPACE_NEWLINE)
                commentSkipped = true
            }

            else if (this.acceptSequence(COMMENT_BEGIN_TOKEN, MULTILINE_COMMENT_SECOND_TOKEN)) {
                this.skip(2)
                while (this.index < this.data.size) {
                    if (this.acceptSequence(MULTILINE_COMMENT_SECOND_TOKEN, MULTILINE_COMMENT_END_TOKEN)) {
                        this.skip(2)
                        break
                    }

                    this.trackLineBreak()
                    this.skip()
                }
                commentSkipped = true
            }
        } while(commentSkipped)
    }

    private func readInputUntil(symbols: Array<Rune>): String {
        var strBuf = StringBuilder()
        while (this.index < this.data.size && !this.accept(symbols)) {
            strBuf.append(this.data[this.index])

            this.skip()
        }
        return strBuf.toString()
    }

    private func readInputUntil(symbol: Rune): String {
        var strBuf = StringBuilder()
        while (this.index < this.data.size && !this.accept(symbol)) {
            strBuf.append(this.data[this.index])
            this.trackLineBreak();
            this.skip()
        }
        return strBuf.toString()
    }

    public func parz() {
        this.index = 0
        if (this.data.size == 0) {
            throw this.createParseException("The property list is empty.")
        }

        if (this.data[0] == r'\u{FEFF}') {
            this.skip(1)
        }

        this.skipWhitespacesAndComments();
        this.expect(DICTIONARY_BEGIN_TOKEN, ARRAY_BEGIN_TOKEN, COMMENT_BEGIN_TOKEN)
        try {
            return this.parseObject()
        } catch (e: ParseException) {
            throw e
        } catch (e: Exception) {
            throw this.createParseException("Reached end of input unexpectedly: ")
        }
    }

    private func parseObject(): NSObject {
        let loc = ASCIILocationInformation(this.index, this.lineNo, this.index - this.lineBeginning)
        var result: NSObject = NSNull.NULL
        let c = this.data[this.index]
        if (c == ARRAY_BEGIN_TOKEN) {
            result = this.parseArray()
        } else if (c == DICTIONARY_BEGIN_TOKEN) {
            result = this.parseDictionary()
        } else if (c == DATA_BEGIN_TOKEN) {
            result = this.parseData()
        } else if (c == QUOTEDSTRING_BEGIN_TOKEN) {
            let quotedString = this.parseQuotedString()
            if (quotedString.size == 20 && Rune(quotedString[4]) == DATE_DATE_FIELD_DELIMITER) {
                try {
                    result = NSDate(quotedString)
                } catch (e: Exception) {
                    result = NSString(quotedString)
                }
            } else {
                result = NSString(quotedString)
            }
        } else {
            if (this.data[this.index] >= r'0' && this.data[this.index] <= r'9') {
                    result = this.parseDateString()
            } else {
                    result = NSString(this.parseString())
            }
        }
        if (!(result == NSNull.NULL)) {
            result.setLocationInformation(loc)
        }
        return result
    }

    private func parseArray(): NSArray {
        this.skip()
        this.skipWhitespacesAndComments()
        let objects = LinkedList<NSObject>()

        while(!this.accept(ARRAY_END_TOKEN)) {
            objects.addLast(this.parseObject())
            this.skipWhitespacesAndComments()
            if (this.accept(ARRAY_ITEM_DELIMITER_TOKEN)) {
                this.skip()
            } else {
                break
            }

            this.skipWhitespacesAndComments()
        }
        this.read(ARRAY_END_TOKEN)
        return NSArray(objects.toArray())
    }

    private func parseDictionary(): NSDictionary {
        this.skip()
        this.skipWhitespacesAndComments()
        let dict = NSDictionary()

        while(!this.accept(DICTIONARY_END_TOKEN)) {
            let key: String
            if (this.accept(QUOTEDSTRING_BEGIN_TOKEN)) {
                key = this.parseQuotedString()
            } else {
                key = this.parseString()
            }

            this.skipWhitespacesAndComments()
            this.read(DICTIONARY_ASSIGN_TOKEN)
            this.skipWhitespacesAndComments();

            let object = this.parseObject()
            dict.put(key, object)
            this.skipWhitespacesAndComments()

            this.read(DICTIONARY_ITEM_DELIMITER_TOKEN)
            this.skipWhitespacesAndComments()
        }
        this.skip()
        return dict
    }

    private func parseData(): NSObject {
        let dataStartIndex: Int64 = this.index
        var obj:NSObject = NSNull.NULL
        this.skip()
        if (this.accept(DATA_GSOBJECT_BEGIN_TOKEN)) {
            this.skip()
            this.expect(
                DATA_GSBOOL_BEGIN_TOKEN,
                DATA_GSDATE_BEGIN_TOKEN,
                DATA_GSINT_BEGIN_TOKEN,
                DATA_GSREAL_BEGIN_TOKEN)
            if (this.accept(DATA_GSBOOL_BEGIN_TOKEN)) {
                //Boolean
                this.skip()
                this.expect(DATA_GSBOOL_TRUE_TOKEN, DATA_GSBOOL_FALSE_TOKEN)
                if (this.accept(DATA_GSBOOL_TRUE_TOKEN)) {
                    obj = NSNumber(true)
                } else {
                    obj = NSNumber(false)
                }
                this.skip()
            } else if (this.accept(DATA_GSDATE_BEGIN_TOKEN)) {
                //Date
                this.skip()
                let dateString = this.readInputUntil(DATA_END_TOKEN)
                obj = NSDate(dateString)
            } else if (this.accept(DATA_GSINT_BEGIN_TOKEN, DATA_GSREAL_BEGIN_TOKEN)) {
                //Number
                this.skip()
                let numberString = this.readInputUntil(DATA_END_TOKEN)
                try{
                    obj = NSNumber(numberString)
                } catch(e: Exception) {
                    throw this.createParseException("The NSNumber object has an invalid format.")
                }
            }

            //parse data end token
            this.read(DATA_END_TOKEN)
        } else if (this.accept(DATA_BASE64_BEGIN_TOKEN)) {
            this.skip()
            let dataString = this.readInputUntil(DATA_BASE64_END_TOKEN)

            try {
                obj = NSData(dataString)
            } catch (e: IOException) {
                throw this.createParseException("The NSData object could be parsed.")
            }

            this.skip()
            this.read(DATA_END_TOKEN)
        } else {
            var dataString = this.readInputUntil(DATA_END_TOKEN)
            let cleaned = Regex("\\s+").replaceAll(dataString, "")

            let numBytes = cleaned.size / 2
            let bytes = ArrayList<Byte>()
            for (i in 0 .. numBytes) {
                let c1 = Rune(cleaned[i * 2])
                let c2 = Rune(cleaned[i * 2 + 1])
                let n1 = hexDigit(c1)
                let n2 = hexDigit(c2)
                if (n1 == -1 || n2 == -1) {
                    throw this.createParseException("The NSData object conains non-hexadecimal characters.")
                }

                bytes.add(UInt8(n1 << 4 | n2))
            }

            obj = NSData(bytes.toArray())
            this.skip()
        }
        return obj
    }

    private func parseDateString() {
        let numericalString = this.parseString()
        if (numericalString.size > 4 && Rune(numericalString[4]) == DATE_DATE_FIELD_DELIMITER) {
            try {
                return NSDate(numericalString)
            } catch (e: Exception) {
            }
        }
        return NSString(numericalString)
    }

    private func parseString(): String {
        let symbols = ArrayList<Rune>()
        symbols.add(WHITESPACE_SPACE)
        symbols.add(WHITESPACE_TAB)
        symbols.add(WHITESPACE_NEWLINE)
        symbols.add(WHITESPACE_CARRIAGE_RETURN)
        symbols.add(ARRAY_ITEM_DELIMITER_TOKEN)
        symbols.add(DICTIONARY_ITEM_DELIMITER_TOKEN)
        symbols.add(DICTIONARY_ASSIGN_TOKEN)
        symbols.add(ARRAY_END_TOKEN)
        this.readInputUntil(symbols.toArray())
    }

    private func parseQuotedString(): String {
        var startIndex = this.index
        this.skip()

        var sb = StringBuilder()
        var unescapedBackslash = true
        var escapeSequenceHandler: Option<EscapeSequenceHandler> = None

        while(this.data[this.index] != QUOTEDSTRING_END_TOKEN || !isEmpty(escapeSequenceHandler)) {
            let c = this.data[this.index]
            if (!isEmpty(escapeSequenceHandler)) {
                if (escapeSequenceHandler.getOrThrow().handleNextChar(c)) {
                    escapeSequenceHandler = None
                }
            } else if (c == QUOTEDSTRING_ESCAPE_TOKEN) {
                escapeSequenceHandler = EscapeSequenceHandler(sb, this)
            } else {
                sb.append(c)
            }

            this.trackLineBreak()
            this.skip()
        }

        if (!isEmpty(escapeSequenceHandler)){
            escapeSequenceHandler.getOrThrow().handleEndofString()
        }
        this.skip()
        return sb.toString()
        
    }
    
    private func isEmpty(handler: Option<EscapeSequenceHandler>): Bool {
        match (handler) {
            case None =>
                return true
            case Some(handl) =>
                return false
        }
    }

}