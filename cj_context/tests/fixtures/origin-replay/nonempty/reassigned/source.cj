package diffUtils4cj
import std.collection.*
import std.unittest.*
import std.unittest.testmacro.*
@Test
class TranslatedTask {
    @TestCase
    func testDiff_EmptyListWithNonEmpty(): Unit {
        /* FRAGMENT_BEGIN:BODY */
var patch = DiffUtils.diff<String>(ArrayList<String>(), ArrayList<String>(["aaa"]))
        patch = DiffUtils.diff<String>(ArrayList<String>(), ArrayList<String>(["aaa"]))
        @Assert(patch is Patch<String>)
        @Assert(Int64(1), patch.getDeltas().size)
        let delta = patch.getDeltas()[0]
        @Assert(delta is InsertDelta<String>)
/* FRAGMENT_END:BODY */
    }
}
