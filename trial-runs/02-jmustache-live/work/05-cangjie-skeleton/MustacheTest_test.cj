package cjmustache
import std.unittest.*
import std.unittest.testmacro.*


@Test
class MustacheTest {
    private func hasDefaultGetFoo(): String {
        /* FRAGMENT_BEGIN:C001_T001 */
        @Fail("SKELETON_PLACEHOLDER")
        return ""
        /* FRAGMENT_END:C001_T001 */
    }

    private func interloperGetFoo(): String {
        /* FRAGMENT_BEGIN:C001_T002 */
        @Fail("SKELETON_PLACEHOLDER")
        return ""
        /* FRAGMENT_END:C001_T002 */
    }

    @TestCase
    func testFieldVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T003 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T003 */
    }

    @TestCase
    func testMethodVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T004 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T004 */
    }

    @TestCase
    func testPropertyVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T005 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T005 */
    }

    @TestCase
    func testCustomContext(): Unit {
        /* FRAGMENT_BEGIN:C001_T006 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T006 */
    }

    @TestCase
    func testCharSequenceVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T007 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T007 */
    }

    @TestCase
    func testDefaultMethodVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T008 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T008 */
    }

    @TestCase
    func testBooleanPropertyVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T009 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T009 */
    }

    @TestCase
    func testPrimitiveBooleanPropertyVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T010 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T010 */
    }

    @TestCase
    func testSkipVoidReturn(): Unit {
        /* FRAGMENT_BEGIN:C001_T011 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T011 */
    }

    @TestCase
    func testCallSiteReuse(): Unit {
        /* FRAGMENT_BEGIN:C001_T012 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T012 */
    }

    @TestCase
    func testCallSiteChange(): Unit {
        /* FRAGMENT_BEGIN:C001_T013 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T013 */
    }

    @TestCase
    func testSectionWithNonFalseyZero(): Unit {
        /* FRAGMENT_BEGIN:C001_T014 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T014 */
    }

    @TestCase
    func testSectionWithFalseyZero(): Unit {
        /* FRAGMENT_BEGIN:C001_T015 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T015 */
    }

    @TestCase
    func testOptionalSupportingCollector(): Unit {
        /* FRAGMENT_BEGIN:C001_T016 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T016 */
    }

    @TestCase
    func testCompoundVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T017 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T017 */
    }

    @TestCase
    func testNullComponentInCompoundVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T018 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T018 */
    }

    @TestCase
    func testMissingComponentInCompoundVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T019 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T019 */
    }

    @TestCase
    func testNullComponentInCompoundVariableWithDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T020 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T020 */
    }

    @TestCase
    func testMissingComponentInCompoundVariableWithDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T021 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T021 */
    }

    @TestCase
    func testCompoundVariableAsPlain(): Unit {
        /* FRAGMENT_BEGIN:C001_T022 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T022 */
    }

    @TestCase
    func testShadowedContextWithNull(): Unit {
        /* FRAGMENT_BEGIN:C001_T023 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T023 */
    }

    @TestCase
    func testContextPokingLambda(): Unit {
        /* FRAGMENT_BEGIN:C001_T024 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T024 */
    }

    @TestCase
    func testCustomFormatter(): Unit {
        /* FRAGMENT_BEGIN:C001_T025 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T025 */
    }

    @TestCase
    func testMapEntriesPlusReflectSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T026 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T026 */
    }

    @TestCase
    func testNoAccesCoercion(): Unit {
        /* FRAGMENT_BEGIN:C001_T027 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T027 */
    }

    @TestCase
    func testSimpleVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T028 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T028 */
    }

    @TestCase
    func testPrimitiveArrayVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T029 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T029 */
    }

    @TestCase
    func testPrimitiveArrayIndexVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T030 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T030 */
    }

    @TestCase
    func testPrimitiveArrayIndexOutOfBoundsVariable(): Unit {
        /* FRAGMENT_BEGIN:C001_T031 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T031 */
    }

    @TestCase
    func testOneShotSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T032 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T032 */
    }

    @TestCase
    func testListSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T033 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T033 */
    }

    @TestCase
    func testListIndexSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T034 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T034 */
    }

    @TestCase
    func testListIndexOutOfBoundsSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T035 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T035 */
    }

    @TestCase
    func testListItemSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T036 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T036 */
    }

    @TestCase
    func testMapEntriesSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T037 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T037 */
    }

    @TestCase
    func testArraySection(): Unit {
        /* FRAGMENT_BEGIN:C001_T038 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T038 */
    }

    @TestCase
    func testArrayIndexSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T039 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T039 */
    }

    @TestCase
    func testArrayIndexOutOfBoundsSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T040 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T040 */
    }

    @TestCase
    func testArrayItemSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T041 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T041 */
    }

    @TestCase
    func testIteratorSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T042 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T042 */
    }

    @TestCase
    func testIteratorIndexSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T043 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T043 */
    }

    @TestCase
    func testIteratorIndexOutOfBoundsSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T044 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T044 */
    }

    @TestCase
    func testIteratorItemSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T045 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T045 */
    }

    @TestCase
    func testEmptyListSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T046 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T046 */
    }

    @TestCase
    func testEmptyArraySection(): Unit {
        /* FRAGMENT_BEGIN:C001_T047 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T047 */
    }

    @TestCase
    func testEmptyIteratorSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T048 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T048 */
    }

    @TestCase
    func testFalseSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T049 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T049 */
    }

    @TestCase
    func testNestedListSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T050 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T050 */
    }

    @TestCase
    func testNullSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T051 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T051 */
    }

    @TestCase
    func testMissingNonStrictSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T052 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T052 */
    }

    @TestCase
    func testMissingStrictSection(): Unit {
        /* FRAGMENT_BEGIN:C001_T053 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T053 */
    }

    @TestCase
    func testMissingStrictSectionNullValue(): Unit {
        /* FRAGMENT_BEGIN:C001_T054 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T054 */
    }

    @TestCase
    func testMissingStrictSectionDefaultValue(): Unit {
        /* FRAGMENT_BEGIN:C001_T055 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T055 */
    }

    @TestCase
    func testSectionWithNonFalseyEmptyString(): Unit {
        /* FRAGMENT_BEGIN:C001_T056 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T056 */
    }

    @TestCase
    func testSectionWithFalseyEmptyString(): Unit {
        /* FRAGMENT_BEGIN:C001_T057 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T057 */
    }

    @TestCase
    func testComment(): Unit {
        /* FRAGMENT_BEGIN:C001_T058 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T058 */
    }

    @TestCase
    func testCommentWithFunnyChars(): Unit {
        /* FRAGMENT_BEGIN:C001_T059 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T059 */
    }

    @TestCase
    func testPartialUseWhenUnconfigured(): Unit {
        /* FRAGMENT_BEGIN:C001_T060 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T060 */
    }

    @TestCase
    func testPartial(): Unit {
        /* FRAGMENT_BEGIN:C001_T061 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T061 */
    }

    @TestCase
    func testPartialIndent(): Unit {
        /* FRAGMENT_BEGIN:C001_T062 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T062 */
    }

    @TestCase
    func testPartialBlankLines(): Unit {
        /* FRAGMENT_BEGIN:C001_T063 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T063 */
    }

    @TestCase
    func testNestedPartialBlankLines(): Unit {
        /* FRAGMENT_BEGIN:C001_T064 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T064 */
    }

    @TestCase
    func testNestedPartialBlankLinesCRLF(): Unit {
        /* FRAGMENT_BEGIN:C001_T065 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T065 */
    }

    @TestCase
    func testNestedPartialIndent(): Unit {
        /* FRAGMENT_BEGIN:C001_T066 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T066 */
    }

    @TestCase
    func testPartialIndentWithVariableAtTheStart(): Unit {
        /* FRAGMENT_BEGIN:C001_T067 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T067 */
    }

    @TestCase
    func testPartialIndentWithBlock(): Unit {
        /* FRAGMENT_BEGIN:C001_T068 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T068 */
    }

    @TestCase
    func testPartialIndentInBlock(): Unit {
        /* FRAGMENT_BEGIN:C001_T069 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T069 */
    }

    @TestCase
    func testPartialIndentWithBlockAtStart(): Unit {
        /* FRAGMENT_BEGIN:C001_T070 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T070 */
    }

    @TestCase
    func testPartialIndentWithInlineBlock(): Unit {
        /* FRAGMENT_BEGIN:C001_T071 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T071 */
    }

    @TestCase
    func testPartialPlusNestedContext(): Unit {
        /* FRAGMENT_BEGIN:C001_T072 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T072 */
    }

    @TestCase
    func testRecursivePartial(): Unit {
        /* FRAGMENT_BEGIN:C001_T073 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T073 */
    }

    @TestCase
    func testDelimiterChange(): Unit {
        /* FRAGMENT_BEGIN:C001_T074 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T074 */
    }

    @TestCase
    func testUnescapeHTML(): Unit {
        /* FRAGMENT_BEGIN:C001_T075 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T075 */
    }

    @TestCase
    func testDanglingTag(): Unit { /* FRAGMENT_BEGIN:C001_T076 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T076 */ }

    @TestCase
    func testStrayTagCharacters(): Unit { /* FRAGMENT_BEGIN:C001_T077 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T077 */ }

    @TestCase
    func testInvalidUnescapeHTML(): Unit { /* FRAGMENT_BEGIN:C001_T078 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T078 */ }

    @TestCase
    func testEscapeHTML(): Unit { /* FRAGMENT_BEGIN:C001_T079 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T079 */ }

    @TestCase
    func testUserDefinedEscaping(): Unit { /* FRAGMENT_BEGIN:C001_T080 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T080 */ }

    @TestCase
    func testPartialDelimiterMatch(): Unit { /* FRAGMENT_BEGIN:C001_T081 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T081 */ }

    @TestCase
    func testTopLevelThis(): Unit { /* FRAGMENT_BEGIN:C001_T082 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T082 */ }

    @TestCase
    func testNestedThis(): Unit { /* FRAGMENT_BEGIN:C001_T083 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T083 */ }

    @TestCase
    func testNestedNullThis(): Unit { /* FRAGMENT_BEGIN:C001_T084 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T084 */ }

    @TestCase
    func testNewlineSkipping(): Unit { /* FRAGMENT_BEGIN:C001_T085 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T085 */ }

    @TestCase
    func testNewlineSkippingCRLF(): Unit { /* FRAGMENT_BEGIN:C001_T086 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T086 */ }

    @TestCase
    func testNewlineSkippingDelimsTag(): Unit { /* FRAGMENT_BEGIN:C001_T087 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T087 */ }

    @TestCase
    func testNoTrimNewlineFromNestedTagAt0(): Unit { /* FRAGMENT_BEGIN:C001_T088 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T088 */ }

    @TestCase
    func testTrimBlank(): Unit { /* FRAGMENT_BEGIN:C001_T089 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T089 */ }

    @TestCase
    func testVisit(): Unit { /* FRAGMENT_BEGIN:C001_T090 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T090 */ }

    @TestCase
    func testVisitNested(): Unit { /* FRAGMENT_BEGIN:C001_T091 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T091 */ }

    @TestCase
    func testNewlineNonSkipping(): Unit { /* FRAGMENT_BEGIN:C001_T092 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T092 */ }

    @TestCase
    func testNestedContexts(): Unit { /* FRAGMENT_BEGIN:C001_T093 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T093 */ }

    @TestCase
    func testShadowedContext(): Unit { /* FRAGMENT_BEGIN:C001_T094 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T094 */ }

    @TestCase
    func testFirst(): Unit { /* FRAGMENT_BEGIN:C001_T095 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T095 */ }

    @TestCase
    func testLast(): Unit { /* FRAGMENT_BEGIN:C001_T096 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T096 */ }

    @TestCase
    func testFirstLast(): Unit { /* FRAGMENT_BEGIN:C001_T097 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T097 */ }

    @TestCase
    func testFirstLastCombo(): Unit { /* FRAGMENT_BEGIN:C001_T098 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T098 */ }

    @TestCase
    func testInverseFirstLastCombo(): Unit { /* FRAGMENT_BEGIN:C001_T099 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T099 */ }

    @TestCase
    func testNotFirst(): Unit { /* FRAGMENT_BEGIN:C001_T100 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:C001_T100 */ }

    @TestCase
    func testNotLast(): Unit {
        /* FRAGMENT_BEGIN:C001_T101 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T101 */
    }

    @TestCase
    func testIndex(): Unit {
        /* FRAGMENT_BEGIN:C001_T102 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T102 */
    }

    @TestCase
    func testNestedIndex(): Unit {
        /* FRAGMENT_BEGIN:C001_T103 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T103 */
    }

    @TestCase
    func testLineReporting(): Unit {
        /* FRAGMENT_BEGIN:C001_T104 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T104 */
    }

    @TestCase
    func testStandardsModeWithNullValuesInLoop(): Unit {
        /* FRAGMENT_BEGIN:C001_T105 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T105 */
    }

    @TestCase
    func testStandardsModeWithNullValuesInInverseLoop(): Unit {
        /* FRAGMENT_BEGIN:C001_T106 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T106 */
    }

    @TestCase
    func testStandardsModeWithDotValue(): Unit {
        /* FRAGMENT_BEGIN:C001_T107 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T107 */
    }

    @TestCase
    func testStandardsModeWithNoParentContextSearching(): Unit {
        /* FRAGMENT_BEGIN:C001_T108 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T108 */
    }

    @TestCase
    func testMissingValue(): Unit {
        /* FRAGMENT_BEGIN:C001_T109 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T109 */
    }

    @TestCase
    func testMissingValueWithDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T110 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T110 */
    }

    @TestCase
    func testMissingValueWithDefaultNonEmptyString(): Unit {
        /* FRAGMENT_BEGIN:C001_T111 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T111 */
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution(): Unit {
        /* FRAGMENT_BEGIN:C001_T112 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T112 */
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution2(): Unit {
        /* FRAGMENT_BEGIN:C001_T113 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T113 */
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution3(): Unit {
        /* FRAGMENT_BEGIN:C001_T114 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T114 */
    }

    @TestCase
    func testNullValueGetsDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T115 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T115 */
    }

    @TestCase
    func testMissingValueWithNullDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T116 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T116 */
    }

    @TestCase
    func testInvalidTripleMustache(): Unit {
        /* FRAGMENT_BEGIN:C001_T117 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T117 */
    }

    @TestCase
    func testNullValueGetsNullDefault(): Unit {
        /* FRAGMENT_BEGIN:C001_T118 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T118 */
    }

    @TestCase
    func testCompilingDoesntChangeCompilersDelimiters(): Unit {
        /* FRAGMENT_BEGIN:C001_T119 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T119 */
    }

    @TestCase
    func testLambda1(): Unit {
        /* FRAGMENT_BEGIN:C001_T120 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T120 */
    }

    @TestCase
    func testLambda2(): Unit {
        /* FRAGMENT_BEGIN:C001_T121 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T121 */
    }

    @TestCase
    func testInvertibleLambda(): Unit {
        /* FRAGMENT_BEGIN:C001_T122 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T122 */
    }

    @TestCase
    func testLambdaWithContext(): Unit {
        /* FRAGMENT_BEGIN:C001_T123 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T123 */
    }

    @TestCase
    func testLambdaDecompile(): Unit {
        /* FRAGMENT_BEGIN:C001_T124 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T124 */
    }

    @TestCase
    func testLambdaFragExecTemplate(): Unit {
        /* FRAGMENT_BEGIN:C001_T125 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T125 */
    }

    @TestCase
    public func testNonStandardDefaultDelims(): Unit {
        /* FRAGMENT_BEGIN:C001_T126 */
        @Fail("SKELETON_PLACEHOLDER")
        /* FRAGMENT_END:C001_T126 */
    }
}
