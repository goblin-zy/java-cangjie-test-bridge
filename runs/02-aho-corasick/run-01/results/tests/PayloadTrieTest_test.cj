package ahoCorasick4cj

import std.unittest.*
import std.unittest.testmacro.*
import std.collection.*

@Test
class PayloadTrieTest {
    private static let ALPHABET: Array<String> =
        ["abc", "bcd", "cde"]

    private static let ALPHABET_PAYLOAD: Array<String> =
        ["alpha:abc", "alpha:bcd", "alpha:cde"]

    private static let ALPHABET_WITH_PAYLOADS: ArrayList<Payload<String>> =
        ArrayList<Payload<String>>([
            Payload<String>(ALPHABET[0], Some(ALPHABET_PAYLOAD[0])),
            Payload<String>(ALPHABET[1], Some(ALPHABET_PAYLOAD[1])),
            Payload<String>(ALPHABET[2], Some(ALPHABET_PAYLOAD[2]))
        ])

    private static let PRONOUNS: Array<String> =
        ["hers", "his", "she", "he"]

    private static let PRONOUNS_PAYLOAD_ID: Array<Int32> =
        [Int32(9), Int32(12), Int32(4), Int32(20)]

    private static let PRONOUNS_WITH_PAYLOADS: ArrayList<Payload<Int32>> =
        ArrayList<Payload<Int32>>([
            Payload<Int32>(PRONOUNS[0], Some(PRONOUNS_PAYLOAD_ID[0])),
            Payload<Int32>(PRONOUNS[1], Some(PRONOUNS_PAYLOAD_ID[1])),
            Payload<Int32>(PRONOUNS[2], Some(PRONOUNS_PAYLOAD_ID[2])),
            Payload<Int32>(PRONOUNS[3], Some(PRONOUNS_PAYLOAD_ID[3]))
        ])

    private static let FOOD: Array<String> =
        ["veal", "cauliflower", "broccoli", "tomatoes"]

    private static let FOOD_PAYLOAD: Array<PayloadTrieTestFood> =
        [PayloadTrieTestFood("veal"), PayloadTrieTestFood("cauliflower"), PayloadTrieTestFood("broccoli"), PayloadTrieTestFood("tomatoes")]

    private static let FOOD_WITH_PAYLOADS: ArrayList<Payload<PayloadTrieTestFood>> =
        ArrayList<Payload<PayloadTrieTestFood>>([
            Payload<PayloadTrieTestFood>(FOOD[0], Some(FOOD_PAYLOAD[0])),
            Payload<PayloadTrieTestFood>(FOOD[1], Some(FOOD_PAYLOAD[1])),
            Payload<PayloadTrieTestFood>(FOOD[2], Some(FOOD_PAYLOAD[2])),
            Payload<PayloadTrieTestFood>(FOOD[3], Some(FOOD_PAYLOAD[3]))
        ])

    private static let GREEK_LETTERS: Array<String> =
        ["Alpha", "Beta", "Gamma"]

    private static let GREEK_LETTERS_PAYLOAD: Array<String> =
        ["greek:Alpha", "greek:Beta", "greek:Gamma"]

    private static let GREEK_LETTERS_WITH_PAYLOADS: ArrayList<Payload<String>> =
        ArrayList<Payload<String>>([
            Payload<String>(GREEK_LETTERS[0], Some(GREEK_LETTERS_PAYLOAD[0])),
            Payload<String>(GREEK_LETTERS[1], Some(GREEK_LETTERS_PAYLOAD[1])),
            Payload<String>(GREEK_LETTERS[2], Some(GREEK_LETTERS_PAYLOAD[2]))
        ])

    private static let UNICODE: Array<String> =
        ["turning", "once", "again", "börkü"]

    private static let UNICODE_PAYLOAD: Array<String> =
        ["uni:turning", "uni:once", "uni:again", "uni:börkü"]

    private static let UNICODE_WITH_PAYLOADS: ArrayList<Payload<String>> =
        ArrayList<Payload<String>>([
            Payload<String>(UNICODE[0], Some(UNICODE_PAYLOAD[0])),
            Payload<String>(UNICODE[1], Some(UNICODE_PAYLOAD[1])),
            Payload<String>(UNICODE[2], Some(UNICODE_PAYLOAD[2])),
            Payload<String>(UNICODE[3], Some(UNICODE_PAYLOAD[3]))
        ])

    @TestCase
    func keywordAndTextAreTheSame() {
        let trie = PayloadTrie<String>.builder().addKeyword(ALPHABET[0], Some(ALPHABET_PAYLOAD[0])).build()
        let emits = trie.parseText(ALPHABET[0])
        checkEmitString(emits[0], 0, 2, ALPHABET[0], ALPHABET_PAYLOAD[0])
    }

    @TestCase
    func keywordAndTextAreTheSameFirstMatch() {
        let trie = PayloadTrie<String>.builder().addKeyword(ALPHABET[0], Some(ALPHABET_PAYLOAD[0])).build()
        let firstMatch = trie.firstMatch(ALPHABET[0]).getOrThrow()
        checkEmitString(firstMatch, 0, 2, ALPHABET[0], ALPHABET_PAYLOAD[0])
    }

    @TestCase
    func textIsLongerThanKeyword() {
        let trie = PayloadTrie<String>.builder().addKeyword(ALPHABET[0], Some(ALPHABET_PAYLOAD[0])).build()
        let emits = trie.parseText(" " + ALPHABET[0])
        checkEmitString(emits[0], 1, 3, ALPHABET[0], ALPHABET_PAYLOAD[0])
    }

    @TestCase
    func textIsLongerThanKeywordFirstMatch() {
        let trie = PayloadTrie<String>.builder().addKeyword(ALPHABET[0], Some(ALPHABET_PAYLOAD[0])).build()
        let firstMatch = trie.firstMatch(" " + ALPHABET[0]).getOrThrow()
        checkEmitString(firstMatch, 1, 3, ALPHABET[0], ALPHABET_PAYLOAD[0])
    }

    @TestCase
    func variousKeywordsOneMatch() {
        let trie = PayloadTrie<String>.builder().addKeywords(ALPHABET_WITH_PAYLOADS).build()
        let emits = trie.parseText("bcd")
        checkEmitString(emits[0], 0, 2, "bcd", "alpha:bcd")
    }

    @TestCase
    func variousKeywordsFirstMatch() {
        let trie = PayloadTrie<String>.builder().addKeywords(ALPHABET_WITH_PAYLOADS).build()
        let firstMatch = trie.firstMatch("bcd").getOrThrow()
        checkEmitString(firstMatch, 0, 2, "bcd", "alpha:bcd")
    }

    @TestCase
    func ushersTestAndStopOnHit() {
        let trie = PayloadTrie<Int32>.builder().addKeywords(PRONOUNS_WITH_PAYLOADS).stopOnHit().build()
        let emits = trie.parseText("ushers")
        @Assert(emits.size, 1)
        checkEmitInt(emits[0], 2, 3, "he", 20)
    }

    @TestCase
    func ushersTestStopOnHitSkipOne() {
        let trie = PayloadTrie<Int32>.builder().addKeywords(PRONOUNS_WITH_PAYLOADS).stopOnHit().build()
        let collected = ArrayList<PayloadEmit<Int32>>()
        let first: Array<Bool> = [true]
        let handler = AhoPayloadStatefulCallback<Int32>({ emit: PayloadEmit<Int32> =>
            if (first[0]) {
                first[0] = false
                false
            } else {
                collected.add(emit)
                true
            }
        }, collected)
        trie.parseText("ushers", handler)
        let emits = handler.getEmits()
        @Assert(emits.size, 1)
        checkEmitInt(emits[0], 1, 3, "she", 4)
    }

    @TestCase
    func ushersTest() {
        let trie = PayloadTrie<Int32>.builder().addKeywords(PRONOUNS_WITH_PAYLOADS).build()
        let emits = trie.parseText("ushers")
        @Assert(emits.size, 3)
        checkEmitInt(emits[0], 2, 3, "he", 20)
        checkEmitInt(emits[1], 1, 3, "she", 4)
        checkEmitInt(emits[2], 2, 5, "hers", 9)
    }

    @TestCase
    func ushersTestWithCapitalKeywords() {
        let trie = PayloadTrie<String>.builder().ignoreCase().addKeyword("HERS", Some("hers"))
            .addKeyword("HIS", Some("his")).addKeyword("SHE", Some("she")).addKeyword("HE", Some("he")).build()
        let emits = trie.parseText("ushers")
        @Assert(emits.size, 3)
        checkEmitString(emits[0], 2, 3, "HE", "he")
        checkEmitString(emits[1], 1, 3, "SHE", "she")
        checkEmitString(emits[2], 2, 5, "HERS", "hers")
    }

    @TestCase
    func ushersTestFirstMatch() {
        let trie = PayloadTrie<Int32>.builder().addKeywords(PRONOUNS_WITH_PAYLOADS).build()
        let firstMatch = trie.firstMatch("ushers").getOrThrow()
        checkEmitInt(firstMatch, 2, 3, "he", 20)
    }

    @TestCase
    func ushersTestByCallback() {
        let trie = PayloadTrie<Int32>.builder().addKeywords(PRONOUNS_WITH_PAYLOADS).build()
        let emits = ArrayList<PayloadEmit<Int32>>()
        let handler = AhoPayloadCallback<Int32>({ emit: PayloadEmit<Int32> =>
            emits.add(emit)
            true
        })
        trie.parseText("ushers", handler)
        @Assert(emits.size, 3)
        checkEmitInt(emits[0], 2, 3, "he", 20)
        checkEmitInt(emits[1], 1, 3, "she", 4)
        checkEmitInt(emits[2], 2, 5, "hers", 9)
    }

    @TestCase
    func misleadingTest() {
        let trie = PayloadTrie<String>.builder().addKeyword("hers", Some("pronon:hers")).build()
        let emits = trie.parseText("h he her hers")
        checkEmitString(emits[0], 9, 12, "hers", "pronon:hers")
    }

    @TestCase
    func misleadingTestFirstMatch() {
        let trie = PayloadTrie<String>.builder().addKeyword("hers", Some("pronon:hers")).build()
        let firstMatch = trie.firstMatch("h he her hers").getOrThrow()
        checkEmitString(firstMatch, 9, 12, "hers", "pronon:hers")
    }

    @TestCase
    func recipes() {
        let trie = PayloadTrie<PayloadTrieTestFood>.builder().addKeywords(FOOD_WITH_PAYLOADS).build()
        let emits = trie.parseText("2 cauliflowers, 3 tomatoes, 4 slices of veal, 100g broccoli")
        checkEmitFood(emits[0], 2, 12, "cauliflower", PayloadTrieTestFood("cauliflower"))
        checkEmitFood(emits[1], 18, 25, "tomatoes", PayloadTrieTestFood("tomatoes"))
        checkEmitFood(emits[2], 40, 43, "veal", PayloadTrieTestFood("veal"))
        checkEmitFood(emits[3], 51, 58, "broccoli", PayloadTrieTestFood("broccoli"))
    }

    @TestCase
    func recipesFirstMatch() {
        let trie = PayloadTrie<PayloadTrieTestFood>.builder().addKeywords(FOOD_WITH_PAYLOADS).build()
        let firstMatch = trie.firstMatch("2 cauliflowers, 3 tomatoes, 4 slices of veal, 100g broccoli").getOrThrow()
        checkEmitFood(firstMatch, 2, 12, "cauliflower", PayloadTrieTestFood("cauliflower"))
    }

    @TestCase
    func longAndShortOverlappingMatch() {
        let trie = PayloadTrie<String>.builder().addKeyword("he", Some("pronon:he"))
            .addKeyword("hehehehe", Some("garbage")).build()
        let emits = trie.parseText("hehehehehe")
        checkEmitString(emits[0], 0, 1, "he", "pronon:he")
        checkEmitString(emits[1], 2, 3, "he", "pronon:he")
        checkEmitString(emits[2], 4, 5, "he", "pronon:he")
        checkEmitString(emits[3], 6, 7, "he", "pronon:he")
        checkEmitString(emits[4], 0, 7, "hehehehe", "garbage")
        checkEmitString(emits[5], 8, 9, "he", "pronon:he")
        checkEmitString(emits[6], 2, 9, "hehehehe", "garbage")
    }

    @TestCase
    func nonOverlapping() {
        let trie = PayloadTrie<String>.builder().ignoreOverlaps()
            .addKeyword("ab", Some("alpha:ab")).addKeyword("cba", Some("alpha:cba"))
            .addKeyword("ababc", Some("alpha:ababc")).build()
        let emits = trie.parseText("ababcbab")
        @Assert(emits.size, 2)
        checkEmitString(emits[0], 0, 4, "ababc", "alpha:ababc")
        checkEmitString(emits[1], 6, 7, "ab", "alpha:ab")
    }

    @TestCase
    func nonOverlappingFirstMatch() {
        let trie = PayloadTrie<String>.builder().ignoreOverlaps()
            .addKeyword("ab", Some("alpha:ab")).addKeyword("cba", Some("alpha:cba"))
            .addKeyword("ababc", Some("alpha:ababc")).build()
        let firstMatch = trie.firstMatch("ababcbab").getOrThrow()
        checkEmitString(firstMatch, 0, 4, "ababc", "alpha:ababc")
    }

    @TestCase
    func containsMatch() {
        let trie = PayloadTrie<String>.builder().ignoreOverlaps()
            .addKeyword("ab", Some("alpha:ab")).addKeyword("cba", Some("alpha:cba"))
            .addKeyword("ababc", Some("alpha:ababc")).build()
        @Assert(trie.containsMatch("ababcbab"))
    }

    @TestCase
    func startOfChurchillSpeech() {
        let trie = PayloadTrie<String>.builder().ignoreOverlaps().addKeyword("T").addKeyword("u").addKeyword("ur")
            .addKeyword("r").addKeyword("urn").addKeyword("ni").addKeyword("i").addKeyword("in").addKeyword("n")
            .addKeyword("urning").build()
        let emits = trie.parseText("Turning")
        @Assert(emits.size, 2)
    }

    @TestCase
    func partialMatch() {
        let trie = PayloadTrie<String>.builder().onlyWholeWords().addKeyword("sugar", Some("food:sugar")).build()
        let emits = trie.parseText("sugarcane sugarcane sugar canesugar")
        @Assert(emits.size, 1)
        checkEmitString(emits[0], 20, 24, "sugar", "food:sugar")
    }

    @TestCase
    func partialMatchFirstMatch() {
        let trie = PayloadTrie<String>.builder().onlyWholeWords().addKeyword("sugar", Some("food:sugar")).build()
        let firstMatch = trie.firstMatch("sugarcane sugarcane sugar canesugar").getOrThrow()
        checkEmitString(firstMatch, 20, 24, "sugar", "food:sugar")
    }

    @TestCase
    func tokenizeFullSentence() {
        let trie = PayloadTrie<String>.builder().addKeywords(GREEK_LETTERS_WITH_PAYLOADS).build()
        let tokens = trie.tokenize("Hear: Alpha team first, Beta from the rear, Gamma in reserve")
        @Assert(tokens.size, 7)
        @Assert(tokens[0].getFragment(), "Hear: ")
        @Assert(tokens[1].getFragment(), "Alpha")
        @Assert(tokens[2].getFragment(), " team first, ")
        @Assert(tokens[3].getFragment(), "Beta")
        @Assert(tokens[4].getFragment(), " from the rear, ")
        @Assert(tokens[5].getFragment(), "Gamma")
        @Assert(tokens[6].getFragment(), " in reserve")
    }

    @TestCase
    func testStringIndexOutOfBoundsException() {
        let trie = PayloadTrie<String>.builder().ignoreCase().onlyWholeWords().addKeywords(UNICODE_WITH_PAYLOADS).build()
        let emits = trie.parseText("TurninG OnCe AgAiN BÖRKÜ")
        @Assert(emits.size, Int64(4))
        checkEmitString(emits[0], Int32(0), Int32(6), "turning", "uni:turning")
        checkEmitString(emits[1], Int32(8), Int32(11), "once", "uni:once")
        checkEmitString(emits[2], Int32(13), Int32(17), "again", "uni:again")
        checkEmitString(emits[3], Int32(19), Int32(23), "börkü", "uni:börkü")
    }

    @TestCase
    func testIgnoreCase() {
        let trie = PayloadTrie<String>.builder().ignoreCase().addKeywords(UNICODE_WITH_PAYLOADS).build()
        let emits = trie.parseText("TurninG OnCe AgAiN BÖRKÜ")
        @Assert(emits.size, Int64(4))
        checkEmitString(emits[0], Int32(0), Int32(6), "turning", "uni:turning")
        checkEmitString(emits[1], Int32(8), Int32(11), "once", "uni:once")
        checkEmitString(emits[2], Int32(13), Int32(17), "again", "uni:again")
        checkEmitString(emits[3], Int32(19), Int32(23), "börkü", "uni:börkü")
    }

    @TestCase
    func testIgnoreCaseFirstMatch() {
        let trie = PayloadTrie<String>.builder().ignoreCase().addKeywords(UNICODE_WITH_PAYLOADS).build()
        let first = trie.firstMatch("TurninG OnCe AgAiN BÖRKÜ").getOrThrow()
        checkEmitString(first, Int32(0), Int32(6), "turning", "uni:turning")
    }

    @TestCase
    func tokenizeTokensInSequence() {
        let trie = PayloadTrie<String>.builder().addKeywords(GREEK_LETTERS_WITH_PAYLOADS).build()
        let tokens = trie.tokenize("Alpha Beta Gamma")
        @Assert(tokens.size, Int64(5))
    }

    @TestCase
    func testZeroLength() {
        let trie = PayloadTrie<String>.builder().ignoreOverlaps().onlyWholeWords().ignoreCase().addKeyword("").build()
        trie.tokenize("Try a natural lip and subtle bronzer to keep all the focus on those big bright eyes with NARS Eyeshadow Duo in Rated R And the winner is... Boots No7 Advanced Renewal Anti-ageing Glycolic Peel Kit ($25 amazon.com) won most-appealing peel.")
    }

    @TestCase
    func testUnicode1() {
        let target = "LİKE THIS"
        let runes = target.toRuneArray()
        @Assert("${runes[5]}${runes[6]}${runes[7]}${runes[8]}", "THIS")
        let trie = PayloadTrie<String>.builder().ignoreCase().onlyWholeWords().addKeyword("this", Some("pronon:this")).build()
        let emits = trie.parseText(target)
        @Assert(emits.size, Int64(1))
        checkEmitString(emits[0], Int32(5), Int32(8), "this", "pronon:this")
    }

    @TestCase
    func testUnicode2() {
        let target = "LİKE THIS"
        let trie = PayloadTrie<String>.builder().ignoreCase().onlyWholeWords().addKeyword("this", Some("pronon:this")).build()
        let runes = target.toRuneArray()
        @Assert("${runes[5]}${runes[6]}${runes[7]}${runes[8]}", "THIS")
        let first = trie.firstMatch(target).getOrThrow()
        checkEmitString(first, Int32(5), Int32(8), "this", "pronon:this")
    }

    @TestCase
    func testPartialMatchWhiteSpaces() {
        let trie = PayloadTrie<String>.builder().onlyWholeWordsWhiteSpaceSeparated().addKeyword("#sugar-123", Some("sugar")).build()
        let emits = trie.parseText("#sugar-123 #sugar-1234")
        @Assert(emits.size, Int64(1))
        checkEmitString(emits[0], Int32(0), Int32(9), "#sugar-123", "sugar")
    }

    @TestCase
    func testLargeString() {
        let interval: Int64 = 100
        let textSize: Int64 = 1000000
        let keyword = FOOD[1]
        let payload = FOOD_PAYLOAD[1]
        var digitBytes = Array<UInt8>(textSize - 1, repeat: UInt8(0))
        var randomState: Int64 = 1
        for (position in 0..digitBytes.size) {
            randomState = (randomState * 16807) % 2147483647
            digitBytes[position] = UInt8(48 + randomState % 10)
        }
        let keywordBytes = keyword.toArray()
        var start: Int64 = 0
        while (start < digitBytes.size) {
            for (offset in 0..keywordBytes.size) {
                digitBytes[start + offset] = keywordBytes[offset]
            }
            start += interval
        }
        let text = String.fromUtf8(digitBytes)
        let trie = PayloadTrie<PayloadTrieTestFood>.builder().onlyWholeWords().addKeyword(keyword, Some(payload)).build()
        let emits = trie.parseText(text)
        @Assert(emits.size, textSize / interval)
    }

    @TestCase
    func test_containsMatchWithCaseInsensitive() {
        let trie = PayloadTrie<String>.builder().ignoreCase().addKeyword("foo", Some("bar")).build()
        @Assert(trie.containsMatch("FOOBAR"))
        @Assert(!trie.containsMatch("FO!?AR"))
    }

    @TestCase
    func test_wholeWords() {
        let trie = PayloadTrie<String>.builder().addKeyword("foo", Some("bar")).onlyWholeWords().build()
        let result1 = trie.parseText("foobar")
        let result2 = ArrayList<PayloadEmit<String>>()
        let callback = AhoPayloadCallback<String>({value: PayloadEmit<String> =>
            result2.add(value)
            true
        })
        trie.parseText("foobar", callback)
        @Assert(result1.isEmpty())
        @Assert(result1.size, result2.size)
        for (index in 0..result1.size) {
            @Assert(result1[index] == result2[index])
        }
    }

    @TestCase
    func test_wholeWordsWhiteSpaceSeparated() {
        let trie = PayloadTrie<String>.builder().addKeyword("foo", Some("bar")).onlyWholeWordsWhiteSpaceSeparated().build()
        let result1 = trie.parseText("foo#bar")
        let result2 = ArrayList<PayloadEmit<String>>()
        let callback = AhoPayloadCallback<String>({value: PayloadEmit<String> =>
            result2.add(value)
            true
        })
        trie.parseText("foo#bar", callback)
        @Assert(result1.isEmpty())
        @Assert(result1.size, result2.size)
        for (index in 0..result1.size) {
            @Assert(result1[index] == result2[index])
        }
    }

    private func checkEmitFood(next: PayloadEmit<PayloadTrieTestFood>, expectedStart: Int32, expectedEnd: Int32, expectedKeyword: String, expectedPayload: PayloadTrieTestFood) {
        @Assert(next.getStart(), expectedStart)
        @Assert(next.getEnd(), expectedEnd)
        @Assert(next.getKeyword(), expectedKeyword)
        let payloadMatches = match (next.getPayload()) {
            case Some(actualPayload) => actualPayload.equals(expectedPayload)
            case None => false
        }
        @Assert(payloadMatches)
    }

    private func checkEmitInt(next: PayloadEmit<Int32>, expectedStart: Int32, expectedEnd: Int32, expectedKeyword: String, expectedPayload: Int32) {
        @Assert(next.getStart(), expectedStart)
        @Assert(next.getEnd(), expectedEnd)
        @Assert(next.getKeyword(), expectedKeyword)
        let payloadMatches = match (next.getPayload()) {
            case Some(actualPayload) => actualPayload == expectedPayload
            case None => false
        }
        @Assert(payloadMatches)
    }

    private func checkEmitString(next: PayloadEmit<String>, expectedStart: Int32, expectedEnd: Int32, expectedKeyword: String, expectedPayload: String) {
        @Assert(next.getStart(), expectedStart)
        @Assert(next.getEnd(), expectedEnd)
        @Assert(next.getKeyword(), expectedKeyword)
        let payloadMatches = match (next.getPayload()) {
            case Some(actualPayload) => actualPayload == expectedPayload
            case None => false
        }
        @Assert(payloadMatches)
    }

}

class PayloadTrieTestFood {
    private let name: String

    public init(name: String) {
        this.name = name
    }

    public func hashCode(): Int64 {
        return 31 + name.hashCode()
    }

    public func equals(other: PayloadTrieTestFood): Bool {
        return this.name == other.name
    }

}

class AhoPayloadCallback<T> <: PayloadEmitHandler<T> {
    private let action: (PayloadEmit<T>) -> Bool

    public init(action: (PayloadEmit<T>) -> Bool) {
        this.action = action
    }

    public func emit(emit: PayloadEmit<T>): Bool {
        return this.action(emit)
    }
}

class AhoPayloadStatefulCallback<T> <: StatefulPayloadEmitHandler<T> {
    private let action: (PayloadEmit<T>) -> Bool
    private let emits: ArrayList<PayloadEmit<T>>

    public init(action: (PayloadEmit<T>) -> Bool, emits: ArrayList<PayloadEmit<T>>) {
        this.action = action
        this.emits = emits
    }

    public func emit(emit: PayloadEmit<T>): Bool {
        return this.action(emit)
    }

    public func getEmits(): ArrayList<PayloadEmit<T>> {
        return this.emits
    }
}
