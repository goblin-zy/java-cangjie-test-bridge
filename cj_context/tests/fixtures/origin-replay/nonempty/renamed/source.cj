package diffUtils4cj
import std.collection.*
import std.unittest.*
import std.unittest.testmacro.*
@Test
class TranslatedTask {
    @TestCase
    func testDiff_EmptyListWithNonEmpty(): Unit {
        /* FRAGMENT_BEGIN:BODY */
let actualResult = DiffUtils.diff<String>(ArrayList<String>(), ArrayList<String>(["aaa"]))
        @Assert(actualResult is Patch<String>)
        @Assert(Int64(1), actualResult.getDeltas().size)
        let firstChange = actualResult.getDeltas()[0]
        @Assert(firstChange is InsertDelta<String>)
/* FRAGMENT_END:BODY */
    }
}
