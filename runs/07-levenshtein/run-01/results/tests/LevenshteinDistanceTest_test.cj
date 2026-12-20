package leven4cj

import std.unittest.*
import std.unittest.testmacro.*

@Test
class LevenshteinDistanceTest {
    @TestCase
    func testGetLevenshteinDistance_StringString() {
        @Assert(leven("", ""), 0)
        @Assert(leven("", "a"), 1)
        @Assert(leven("aaapppp", ""), 7)
        @Assert(leven("frog", "fog"), 1)
        @Assert(leven("fly", "ant"), 3)
        @Assert(leven("elephant", "hippo"), 7)
        @Assert(leven("hippo", "elephant"), 7)
        @Assert(leven("hippo", "zzzzzzzz"), 8)
        @Assert(leven("zzzzzzzz", "hippo"), 8)
        @Assert(leven("hello", "hallo"), 1)
    }
}
