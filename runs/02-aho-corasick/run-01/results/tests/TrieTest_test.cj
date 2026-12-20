package ahoCorasick4cj

import std.unittest.*
import std.unittest.testmacro.*
import std.collection.ArrayList

@Test
class TrieTest {
    private static let ALPHABET: Array<String> =
        ["abc", "bcd", "cde"]

    private static let PRONOUNS: Array<String> =
        ["hers", "his", "she", "he"]

    private static let FOOD: Array<String> =
        ["veal", "cauliflower", "broccoli", "tomatoes"]

    private static let GREEK_LETTERS: Array<String> =
        ["Alpha", "Beta", "Gamma"]

    private static let UNICODE: Array<String> =
        ["turning", "once", "again", "börkü"]

    private static func trie(keyword: String): Trie {
        return Trie.builder().addKeyword(keyword).build()
    }

    private static func trie(keywords: Array<String>): Trie {
        return Trie.builder().addKeywords(keywords).build()
    }

    @TestCase
    func test_KeywordAndTextAreTheSame() {
        let automaton = trie(ALPHABET[0])
        let emits = automaton.parseText(ALPHABET[0])
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 0, 2, ALPHABET[0])
    }

    @TestCase
    func test_KeywordAndTextAreTheSameFirstMatch() {
        let automaton = trie(ALPHABET[0])
        let firstMatch = automaton.firstMatch(ALPHABET[0]).getOrThrow()
        checkEmit(firstMatch, 0, 2, ALPHABET[0])
    }

    @TestCase
    func test_TextIsLongerThanKeyword() {
        let automaton = trie(ALPHABET[0])
        let emits = automaton.parseText(" " + ALPHABET[0])
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 1, 3, ALPHABET[0])
    }

    @TestCase
    func test_TextIsLongerThanKeywordFirstMatch() {
        let automaton = trie(ALPHABET[0])
        let firstMatch = automaton.firstMatch(" " + ALPHABET[0]).getOrThrow()
        checkEmit(firstMatch, 1, 3, ALPHABET[0])
    }

    @TestCase
    func test_VariousKeywordsOneMatch() {
        let automaton = trie(ALPHABET)
        let emits = automaton.parseText("bcd")
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 0, 2, "bcd")
    }

    @TestCase
    func test_VariousKeywordsFirstMatch() {
        let automaton = trie(ALPHABET)
        let firstMatch = automaton.firstMatch("bcd").getOrThrow()
        checkEmit(firstMatch, 0, 2, "bcd")
    }

    @TestCase
    func test_UshersTestAndStopOnHit() {
        let automaton = Trie.builder().addKeywords(PRONOUNS).stopOnHit().build()
        let emits = automaton.parseText("ushers")
        @Assert(emits.size, 1)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 2, 3, "he")
    }

    @TestCase
    func test_UshersTestStopOnHitSkipOne() {
        let automaton = Trie.builder().addKeywords(PRONOUNS).stopOnHit().build()
        let accepted = ArrayList<Emit>()
        let first = [true]
        let testEmitHandler: StatefulEmitHandler = AhoTrieStatefulCallback({ emitted: Emit =>
            if (first[0]) {
                first[0] = false
                false
            } else {
                accepted.add(emitted)
                true
            }
        }, accepted)
        automaton.parseText("ushers", testEmitHandler)
        let emits = testEmitHandler.getEmits()
        @Assert(emits.size, 1)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 1, 3, "she")
    }

    @TestCase
    func test_UshersTest() {
        let automaton = trie(PRONOUNS)
        let emits = automaton.parseText("ushers")
        @Assert(emits.size, 3)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 2, 3, "he")
        checkEmit(iterator.next().getOrThrow(), 1, 3, "she")
        checkEmit(iterator.next().getOrThrow(), 2, 5, "hers")
    }

    @TestCase
    func test_UshersTestWithCapitalKeywords() {
        let automaton = Trie.builder().ignoreCase().addKeyword("HERS").addKeyword("HIS").addKeyword("SHE").addKeyword("HE").build()
        let emits = automaton.parseText("ushers")
        @Assert(emits.size, 3)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 2, 3, "HE")
        checkEmit(iterator.next().getOrThrow(), 1, 3, "SHE")
        checkEmit(iterator.next().getOrThrow(), 2, 5, "HERS")
    }

    @TestCase
    func test_UshersTestFirstMatch() {
        let automaton = trie(PRONOUNS)
        let firstMatch = automaton.firstMatch("ushers").getOrThrow()
        checkEmit(firstMatch, 2, 3, "he")
    }

    @TestCase
    func test_UshersTestByCallback() {
        let automaton = trie(PRONOUNS)
        let emits = ArrayList<Emit>()
        let emitHandler: EmitHandler = AhoTrieCallback({ emitted: Emit =>
            emits.add(emitted)
            true
        })
        automaton.parseText("ushers", emitHandler)
        @Assert(emits.size, 3)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 2, 3, "he")
        checkEmit(iterator.next().getOrThrow(), 1, 3, "she")
        checkEmit(iterator.next().getOrThrow(), 2, 5, "hers")
    }

    @TestCase
    func test_MisleadingTest() {
        let automaton = trie("hers")
        let emits = automaton.parseText("h he her hers")
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 9, 12, "hers")
    }

    @TestCase
    func test_MisleadingTestFirstMatch() {
        let automaton = trie("hers")
        let firstMatch = automaton.firstMatch("h he her hers").getOrThrow()
        checkEmit(firstMatch, 9, 12, "hers")
    }

    @TestCase
    func test_Recipes() {
        let automaton = trie(FOOD)
        let emits = automaton.parseText("2 cauliflowers, 3 tomatoes, 4 slices of veal, 100g broccoli")
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 2, 12, "cauliflower")
        checkEmit(iterator.next().getOrThrow(), 18, 25, "tomatoes")
        checkEmit(iterator.next().getOrThrow(), 40, 43, "veal")
        checkEmit(iterator.next().getOrThrow(), 51, 58, "broccoli")
    }

    @TestCase
    func test_RecipesFirstMatch() {
        let automaton = trie(FOOD)
        let firstMatch = automaton.firstMatch("2 cauliflowers, 3 tomatoes, 4 slices of veal, 100g broccoli").getOrThrow()
        checkEmit(firstMatch, 2, 12, "cauliflower")
    }

    @TestCase
    func test_LongAndShortOverlappingMatch() {
        let automaton = Trie.builder().addKeyword("he").addKeyword("hehehehe").build()
        let emits = automaton.parseText("hehehehehe")
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 0, 1, "he")
        checkEmit(iterator.next().getOrThrow(), 2, 3, "he")
        checkEmit(iterator.next().getOrThrow(), 4, 5, "he")
        checkEmit(iterator.next().getOrThrow(), 6, 7, "he")
        checkEmit(iterator.next().getOrThrow(), 0, 7, "hehehehe")
        checkEmit(iterator.next().getOrThrow(), 8, 9, "he")
        checkEmit(iterator.next().getOrThrow(), 2, 9, "hehehehe")
    }

    @TestCase
    func test_NonOverlapping() {
        let automaton = Trie.builder().ignoreOverlaps().addKeyword("ab").addKeyword("cba").addKeyword("ababc").build()
        let emits = automaton.parseText("ababcbab")
        @Assert(emits.size, 2)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 0, 4, "ababc")
        checkEmit(iterator.next().getOrThrow(), 6, 7, "ab")
    }

    @TestCase
    func test_NonOverlappingFirstMatch() {
        let automaton = Trie.builder().ignoreOverlaps().addKeyword("ab").addKeyword("cba").addKeyword("ababc").build()
        let firstMatch = automaton.firstMatch("ababcbab").getOrThrow()
        checkEmit(firstMatch, 0, 4, "ababc")
    }

    @TestCase
    func test_ContainsMatch() {
        let automaton = Trie.builder().ignoreOverlaps().addKeyword("ab").addKeyword("cba").addKeyword("ababc").build()
        @Assert(automaton.containsMatch("ababcbab"))
    }

    @TestCase
    func test_StartOfChurchillSpeech() {
        let automaton = Trie.builder().ignoreOverlaps().addKeyword("T").addKeyword("u").addKeyword("ur").addKeyword("r").addKeyword("urn").addKeyword("ni").addKeyword("i").addKeyword("in").addKeyword("n").addKeyword("urning").build()
        let emits = automaton.parseText("Turning")
        @Assert(emits.size, 2)
    }

    @TestCase
    func test_PartialMatch() {
        let automaton = Trie.builder().onlyWholeWords().addKeyword("sugar").build()
        let emits = automaton.parseText("sugarcane sugarcane sugar canesugar")
        @Assert(emits.size, 1)
        let iterator = emits.iterator()
        checkEmit(iterator.next().getOrThrow(), 20, 24, "sugar")
    }

    @TestCase
    func test_PartialMatchFirstMatch() {
        let automaton = Trie.builder().onlyWholeWords().addKeyword("sugar").build()
        let firstMatch = automaton.firstMatch("sugarcane sugarcane sugar canesugar").getOrThrow()
        checkEmit(firstMatch, 20, 24, "sugar")
    }

    @TestCase
    func test_TokenizeFullSentence() {
        let automaton = trie(GREEK_LETTERS)
        let tokens = automaton.tokenize("Hear: Alpha team first, Beta from the rear, Gamma in reserve")
        @Assert(tokens.size, 7)
        let tokensIt = tokens.iterator()
        @Assert(tokensIt.next().getOrThrow().getFragment(), "Hear: ")
        @Assert(tokensIt.next().getOrThrow().getFragment(), "Alpha")
        @Assert(tokensIt.next().getOrThrow().getFragment(), " team first, ")
        @Assert(tokensIt.next().getOrThrow().getFragment(), "Beta")
        @Assert(tokensIt.next().getOrThrow().getFragment(), " from the rear, ")
        @Assert(tokensIt.next().getOrThrow().getFragment(), "Gamma")
        @Assert(tokensIt.next().getOrThrow().getFragment(), " in reserve")
    }

    @TestCase
    func test_StringIndexOutOfBoundsException() {
        let automaton = Trie.builder().ignoreCase().onlyWholeWords().addKeywords(UNICODE).build()
        let emits = automaton.parseText("TurninG OnCe AgAiN BÖRKÜ")
        @Assert(emits.size, 4)
        let it = emits.iterator()
        checkEmit(it.next().getOrThrow(), 0, 6, "turning")
        checkEmit(it.next().getOrThrow(), 8, 11, "once")
        checkEmit(it.next().getOrThrow(), 13, 17, "again")
        checkEmit(it.next().getOrThrow(), 19, 23, "börkü")
    }

    @TestCase
    func test_IgnoreCase() {
        let automaton = Trie.builder().ignoreCase().addKeywords(UNICODE).build()
        let emits = automaton.parseText("TurninG OnCe AgAiN BÖRKÜ")
        @Assert(emits.size, 4)
        let it = emits.iterator()
        checkEmit(it.next().getOrThrow(), 0, 6, "turning")
        checkEmit(it.next().getOrThrow(), 8, 11, "once")
        checkEmit(it.next().getOrThrow(), 13, 17, "again")
        checkEmit(it.next().getOrThrow(), 19, 23, "börkü")
    }

    @TestCase
    func test_IgnoreCaseFirstMatch() {
        let automaton = Trie.builder().ignoreCase().addKeywords(UNICODE).build()
        let firstMatch = automaton.firstMatch("TurninG OnCe AgAiN BÖRKÜ").getOrThrow()
        checkEmit(firstMatch, 0, 6, "turning")
    }

    @TestCase
    func test_TokenizeTokensInSequence() {
        let automaton = trie(GREEK_LETTERS)
        let tokens = automaton.tokenize("Alpha Beta Gamma")
        @Assert(tokens.size, 5)
    }

    @TestCase
    func test_ZeroLength() {
        let automaton = Trie.builder().ignoreOverlaps().onlyWholeWords().ignoreCase().addKeyword("").build()
        let tokens = automaton.tokenize(
            "Try a natural lip and subtle bronzer to keep all the focus on those " +
            "big bright eyes with NARS Eyeshadow Duo in Rated R And the " +
            "winner is... Boots No7 Advanced Renewal Anti-ageing Glycolic " +
            "Peel Kit ($25 amazon.com) won most-appealing peel."
        )
    }

    @TestCase
    func test_Emit_PunctuatedKeyword_AllOffsetsFound() {
        let keyword = "{{var}}"
        let len = Int32(keyword.size) - 1
        let automaton = Trie.builder().ignoreOverlaps().addKeyword(keyword).build()
        let text = "__" + keyword + "__ **" + keyword + "** {{" + keyword + "}} " + keyword + keyword
        let emits = automaton.parseText(text)
        @Assert(emits.size, 5)
        let it = emits.iterator()
        checkEmit(it.next().getOrThrow(), 2, 2 + len, keyword)
        checkEmit(it.next().getOrThrow(), 14, 14 + len, keyword)
        checkEmit(it.next().getOrThrow(), 26, 26 + len, keyword)
        checkEmit(it.next().getOrThrow(), 36, 36 + len, keyword)
        checkEmit(it.next().getOrThrow(), 43, 43 + len, keyword)
    }

    @TestCase
    func test_Unicode1() {
        let target = "LİKE THIS"
        let runes = target.toRuneArray()
        var selectedText = ""
        for (index in 5..9) {
            selectedText += runes[index].toString()
        }
        @Assert(selectedText, "THIS")
        let automaton = Trie.builder().ignoreCase().onlyWholeWords().addKeyword("this").build()
        let emits = automaton.parseText(target)
        @Assert(emits.size, 1)
        let it = emits.iterator()
        checkEmit(it.next().getOrThrow(), 5, 8, "this")
    }

    @TestCase
    func test_Unicode2() {
        let target = "LİKE THIS"
        let automaton = Trie.builder().ignoreCase().onlyWholeWords().addKeyword("this").build()
        let runes = target.toRuneArray()
        var selectedText = ""
        for (index in 5..9) {
            selectedText += runes[index].toString()
        }
        @Assert(selectedText, "THIS")
        let firstMatch = automaton.firstMatch(target).getOrThrow()
        checkEmit(firstMatch, 5, 8, "this")
    }

    @TestCase
    func test_PartialMatchWhiteSpaces() {
        let automaton = Trie.builder().onlyWholeWordsWhiteSpaceSeparated().addKeyword("#sugar-123").build()
        let emits = automaton.parseText("#sugar-123 #sugar-1234")
        @Assert(emits.size, 1)
        checkEmit(emits.iterator().next().getOrThrow(), 0, 9, "#sugar-123")
    }

    @TestCase
    func test_LargeString() {
        func makeText(requested: Int64, interval: Int64, injected: Array<UInt8>, initialSeed: Int64): String {
            // Java randomNumbers decrements count before each append, yielding requested - 1 digits.
            var seed = initialSeed
            let digits = Array<UInt8>(requested - 1, { _ => UInt8(0) })
            for (index in 0..digits.size) {
                seed = (seed * 48271) % 2147483647
                digits[index] = UInt8(48 + seed % 10)
            }
            var offset = 0
            while (offset < digits.size) {
                for (index in 0..injected.size) {
                    digits[offset + index] = injected[index]
                }
                offset += interval
            }
            return String.fromUtf8(digits)
        }
        let interval = 100
        let textSize = 1000000
        let keyword = FOOD[1]
        let text = makeText(textSize, interval, keyword.toArray(), 20261210)
        let automaton = Trie.builder().onlyWholeWords().addKeyword(keyword).build()
        let emits = automaton.parseText(text)
        @Assert(emits.size, textSize / interval)
    }

    @TestCase
    func test_UnicodeIssueBug39ReportedByHumanzz() {
        let upperLengthOne = "İnt"
        let automaton = Trie.builder().ignoreCase().onlyWholeWords().addKeyword(upperLengthOne).build()
        let emits = automaton.parseText("İnt is good")
        @Assert(emits.size, 1)
        checkEmit(emits.iterator().next().getOrThrow(), 0, 2, upperLengthOne)
    }

    @TestCase
    func test_ParallelSearch() {
        func makeText(requested: Int64, interval: Int64, injected: Array<UInt8>, initialSeed: Int64): String {
            // Java randomNumbers decrements count before each append, yielding requested - 1 digits.
            var seed = initialSeed
            let digits = Array<UInt8>(requested - 1, { _ => UInt8(0) })
            for (index in 0..digits.size) {
                seed = (seed * 48271) % 2147483647
                digits[index] = UInt8(48 + seed % 10)
            }
            var offset = 0
            while (offset < digits.size) {
                for (index in 0..injected.size) {
                    digits[offset + index] = injected[index]
                }
                offset += interval
            }
            return String.fromUtf8(digits)
        }
        let interval = 100
        let textSize = 1000000
        let keyword = FOOD[1]
        let keyBytes = keyword.toArray()
        let matchingText = makeText(textSize, interval, keyBytes, 20261210)
        let shortKey = Array<UInt8>(keyBytes.size - 1, { index => keyBytes[index] })
        let nonMatchingText = makeText(textSize, interval, shortKey, 20261211)
        let automaton = Trie.builder().onlyWholeWords().addKeyword(keyword).build()
        let matchingTask = spawn { => automaton.parseText(matchingText).size }
        let nonMatchingTask = spawn { => automaton.parseText(nonMatchingText).size }
        let matchCount = matchingTask.get()
        let nonMatchCount = nonMatchingTask.get()
        @Assert(matchCount, textSize / interval)
        @Assert(nonMatchCount, 0)
    }

    private func checkEmit(next: Emit, expectedStart: Int32, expectedEnd: Int32, expectedKeyword: String) {
        let start = next.getStart()
        if (start != expectedStart) {
            @Fail("Start of emit should have been ${expectedStart}")
        }
        let end = next.getEnd()
        if (end != expectedEnd) {
            @Fail("End of emit should have been ${expectedEnd}")
        }
        @Assert(next.getKeyword(), expectedKeyword)
    }

}

private class AhoTrieCallback <: EmitHandler {
    private let action: (Emit) -> Bool

    init(action: (Emit) -> Bool) {
        this.action = action
    }

    public func emit(value: Emit): Bool {
        return action(value)
    }
}

private class AhoTrieStatefulCallback <: StatefulEmitHandler {
    private let action: (Emit) -> Bool
    private let emits: ArrayList<Emit>

    init(action: (Emit) -> Bool, emits: ArrayList<Emit>) {
        this.action = action
        this.emits = emits
    }

    public func emit(value: Emit): Bool {
        return action(value)
    }

    public func getEmits(): ArrayList<Emit> {
        return emits
    }
}
