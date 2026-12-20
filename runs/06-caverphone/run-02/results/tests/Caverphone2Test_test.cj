package caverphone

import std.unittest.*
import std.unittest.testmacro.*

@Test
public class Caverphone2Test {
    private func createStringEncoder(): (String) -> String {
        return { word: String => caverphone(word) }
    }

    @TestCase
    func testCaverphoneRevisitedCommonCodeAT11111111(): Unit {
        let encode = createStringEncoder()
        let expected = "AT11111111"
        let words: Array<String> = [
            "add", "aid", "at", "art", "eat", "earth", "head", "hit",
            "hot", "hold", "hard", "heart", "it", "out", "old"
        ]
        for (word in words) {
            @Assert(encode(word), expected)
        }
    }

    @TestCase
    func testCaverphoneRevisitedExamples(): Unit {
        let encode = createStringEncoder()
        let data: Array<Array<String>> = [
            ["Stevenson", "STFNSN1111"],
            ["Peter", "PTA1111111"]
        ]
        for (entry in data) {
            @Assert(encode(entry[0]), entry[1])
        }
    }

    @TestCase
    func testCaverphoneRevisitedRandomNameKLN1111111(): Unit {
        let encode = createStringEncoder()
        let expected = "KLN1111111"
        let names: Array<String> = [
            "Cailean", "Calan", "Calen", "Callahan", "Callan", "Callean",
            "Carleen", "Carlen", "Carlene", "Carlin", "Carline", "Carlyn",
            "Carlynn", "Carlynne", "Charlean", "Charleen", "Charlene", "Charline",
            "Cherlyn", "Chirlin", "Clein", "Cleon", "Cline", "Cohleen",
            "Colan", "Coleen", "Colene", "Colin", "Colleen", "Collen",
            "Collin", "Colline", "Colon", "Cullan", "Cullen", "Cullin",
            "Gaelan", "Galan", "Galen", "Garlan", "Garlen", "Gaulin",
            "Gayleen", "Gaylene", "Giliane", "Gillan", "Gillian", "Glen",
            "Glenn", "Glyn", "Glynn", "Gollin", "Gorlin", "Kalin",
            "Karlan", "Karleen", "Karlen", "Karlene", "Karlin", "Karlyn",
            "Kaylyn", "Keelin", "Kellen", "Kellene", "Kellyann", "Kellyn",
            "Khalin", "Kilan", "Kilian", "Killen", "Killian", "Killion",
            "Klein", "Kleon", "Kline", "Koerlin", "Kylen", "Kylynn",
            "Quillan", "Quillon", "Qulllon", "Xylon"
        ]
        for (name in names) {
            @Assert(encode(name), expected)
        }
    }

    @TestCase
    func testCaverphoneRevisitedRandomNameTN11111111(): Unit {
        let encode = createStringEncoder()
        let sources: Array<String> = [
            "Dan",
            "Dane",
            "Dann",
            "Darn",
            "Daune",
            "Dawn",
            "Ddene",
            "Dean",
            "Deane",
            "Deanne",
            "DeeAnn",
            "Deeann",
            "Deeanne",
            "Deeyn",
            "Den",
            "Dene",
            "Denn",
            "Deonne",
            "Diahann",
            "Dian",
            "Diane",
            "Diann",
            "Dianne",
            "Diannne",
            "Dine",
            "Dion",
            "Dione",
            "Dionne",
            "Doane",
            "Doehne",
            "Don",
            "Donn",
            "Doone",
            "Dorn",
            "Down",
            "Downe",
            "Duane",
            "Dun",
            "Dunn",
            "Duyne",
            "Dyan",
            "Dyane",
            "Dyann",
            "Dyanne",
            "Dyun",
            "Tan",
            "Tann",
            "Teahan",
            "Ten",
            "Tenn",
            "Terhune",
            "Thain",
            "Thaine",
            "Thane",
            "Thanh",
            "Thayne",
            "Theone",
            "Thin",
            "Thorn",
            "Thorne",
            "Thun",
            "Thynne",
            "Tien",
            "Tine",
            "Tjon",
            "Town",
            "Towne",
            "Turne",
            "Tyne"
        ]
        for (source in sources) {
            @Assert(encode(source), "TN11111111")
        }
    }

    @TestCase
    func testCaverphoneRevisitedRandomNameTTA1111111(): Unit {
        let encode = createStringEncoder()
        let sources: Array<String> = [
            "Darda",
            "Datha",
            "Dedie",
            "Deedee",
            "Deerdre",
            "Deidre",
            "Deirdre",
            "Detta",
            "Didi",
            "Didier",
            "Dido",
            "Dierdre",
            "Dieter",
            "Dita",
            "Ditter",
            "Dodi",
            "Dodie",
            "Dody",
            "Doherty",
            "Dorthea",
            "Dorthy",
            "Doti",
            "Dotti",
            "Dottie",
            "Dotty",
            "Doty",
            "Doughty",
            "Douty",
            "Dowdell",
            "Duthie",
            "Tada",
            "Taddeo",
            "Tadeo",
            "Tadio",
            "Tati",
            "Teador",
            "Tedda",
            "Tedder",
            "Teddi",
            "Teddie",
            "Teddy",
            "Tedi",
            "Tedie",
            "Teeter",
            "Teodoor",
            "Teodor",
            "Terti",
            "Theda",
            "Theodor",
            "Theodore",
            "Theta",
            "Thilda",
            "Thordia",
            "Tilda",
            "Tildi",
            "Tildie",
            "Tildy",
            "Tita",
            "Tito",
            "Tjader",
            "Toddie",
            "Toddy",
            "Torto",
            "Tuddor",
            "Tudor",
            "Turtle",
            "Tuttle",
            "Tutto"
        ]
        for (source in sources) {
            @Assert(encode(source), "TTA1111111")
        }
    }

    @TestCase
    func testCaverphoneRevisitedRandomWords(): Unit {
        let encode = createStringEncoder()
        for (source in ["rather", "ready", "writer"]) {
            @Assert(encode(source), "RTA1111111")
        }
        @Assert(encode("social"), "SSA1111111")
        for (source in ["able", "appear"]) {
            @Assert(encode(source), "APA1111111")
        }
    }

    @TestCase
    func testEndMb(): Unit {
        let data: Array<Array<String>> = [
            ["mb", "M111111111"],
            ["mbmb", "MPM1111111"]
        ]
        let encode = createStringEncoder()
        for (element in data) {
            @Assert(encode(element[0]), element[1])
        }
    }

    @TestCase
    func testIsCaverphoneEquals(): Unit {
        let firstPeterEncoding = caverphone("Peter")
        let stevensonEncoding = caverphone("Stevenson")
        @Assert(firstPeterEncoding != stevensonEncoding)

        let secondPeterEncoding = caverphone("Peter")
        let peadyEncoding = caverphone("Peady")
        @Assert(secondPeterEncoding == peadyEncoding)
    }

    @TestCase
    func testSpecificationExamples(): Unit {
        let data: Array<Array<String>> = [
            ["Peter", "PTA1111111"],
            ["ready", "RTA1111111"],
            ["social", "SSA1111111"],
            ["able", "APA1111111"],
            ["Tedder", "TTA1111111"],
            ["Karleen", "KLN1111111"],
            ["Dyun", "TN11111111"]
        ]
        let encode = createStringEncoder()
        for (element in data) {
            @Assert(encode(element[0]), element[1])
        }
    }

    @TestCase
    func testEncodeEmpty(): Unit {
        let encoder = this.createStringEncoder()
        encoder("")
        encoder(" ")
        encoder("\t")
        return
    }
}
