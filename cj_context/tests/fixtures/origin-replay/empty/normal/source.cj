package diffUtils4cj
import std.collection.*
import std.unittest.*
import std.unittest.testmacro.*
@Test
class TranslatedTask {
    @TestCase
    func testDiff_EmptyList(): Unit {
        /* FRAGMENT_BEGIN:BODY */
let patch = DiffUtils.diff<String>(ArrayList<String>(), ArrayList<String>())
        @Assert(patch is Patch<String>)
        @Assert(Int64(0), patch.getDeltas().size)
/* FRAGMENT_END:BODY */
    }
}
