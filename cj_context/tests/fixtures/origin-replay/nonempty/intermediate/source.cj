package diffUtils4cj
import std.collection.*
import std.unittest.*
import std.unittest.testmacro.*
@Test
class TranslatedTask {
    @TestCase
    func testDiff_EmptyListWithNonEmpty(): Unit {
        /* FRAGMENT_BEGIN:BODY */
let produced = DiffUtils.diff<String>(ArrayList<String>(), ArrayList<String>(["aaa"]))
        let alias = produced
        @Assert(alias is Patch<String>)
        let changes = alias.getDeltas()
        let count = changes.size
        @Assert(Int64(1), count)
        let first = changes[0]
        @Assert(first is InsertDelta<String>)
/* FRAGMENT_END:BODY */
    }
}
