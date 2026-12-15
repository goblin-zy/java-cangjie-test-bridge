package cjmustache

import std.unittest.*
import std.unittest.testmacro.*
import std.io.*
import std.sync.*
import std.collection.*

@Test
class ThreadSafetyTest {
    static let templateA: String = /* FRAGMENT_BEGIN:C002_T001 */ "Template A content\n{{> templateB}}" /* FRAGMENT_END:C002_T001 */

    static let templateB: String = /* FRAGMENT_BEGIN:C002_T002 */ "Template B content" /* FRAGMENT_END:C002_T002 */

    @TestCase
    func testTemplateLoading(): Unit {
        /* FRAGMENT_BEGIN:C002_T006 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C002_T006 */
    }

    func templateLoadingIsThreadSafe(nThreads: Int64): Unit {
        /* FRAGMENT_BEGIN:C002_T007 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C002_T007 */
    }

    @TestCase
    func testPartialThreadSafe(): Unit {
        /* FRAGMENT_BEGIN:C002_T008 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C002_T008 */
    }
}

private class CountingLoader <: TemplateLoader {
    private let loadCounter: AtomicInt64 = /* FRAGMENT_BEGIN:C002_T003 */ AtomicInt64(0) /* FRAGMENT_END:C002_T003 */

    public func getTemplate(name: String): InputStream {
        /* FRAGMENT_BEGIN:C002_T004 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C002_T004 */
    }

    public func counter(): Int64 {
        /* FRAGMENT_BEGIN:C002_T005 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C002_T005 */
    }
}
