package cjmustache
import std.collection.*
import stdx.serialization.serialization.*
import std.unittest.*
import std.unittest.testmacro.*


@Test
class MustacheTest {
    private func hasDefaultGetFoo(): String {
        return "bar"
    }

    private func interloperGetFoo(): String {
        return "bang"
    }

    // [ISOLATED C001_T003]: blocked or deferred

    // [ISOLATED C001_T004]: blocked or deferred

    // [ISOLATED C001_T005]: blocked or deferred

    // [ISOLATED C001_T006]: blocked or deferred

    // [ISOLATED C001_T007]: blocked or deferred

    // [ISOLATED C001_T008]: blocked or deferred

    // [ISOLATED C001_T009]: blocked or deferred

    // [ISOLATED C001_T010]: blocked or deferred

    // [ISOLATED C001_T011]: blocked or deferred

    // [ISOLATED C001_T012]: blocked or deferred

    // [ISOLATED C001_T013]: blocked or deferred

    @TestCase
    func testSectionWithNonFalseyZero(): Unit {
        let context = DataModelStruct().add(field<Int64>("foo", 0))
        let actual = Mustache.compiler().compile("{{#foo}}test{{/foo}}").execute(context)
        @Assert(actual, "test")
    }

    @TestCase
    func testSectionWithFalseyZero(): Unit {
        let compiler = Mustache.compiler().zeroIsFalse(true)
        let template = "{{#intv}}intv{{/intv}}" +
            "{{#longv}}longv{{/longv}}" +
            "{{#floatv}}floatv{{/floatv}}" +
            "{{#doublev}}doublev{{/doublev}}" +
            "{{#longm}}longm{{/longm}}" +
            "{{#intm}}intm{{/intm}}" +
            "{{#floatm}}floatm{{/floatm}}" +
            "{{#doublem}}doublem{{/doublem}}"
        let context = DataModelStruct()
            .add(field<Int32>("intv", 0))
            .add(field<Int64>("longv", 0))
            .add(field<Float32>("floatv", Float32(0)))
            .add(field<Float64>("doublev", Float64(0)))
            .add(field<Int64>("longm", 0))
            .add(field<Int32>("intm", 0))
            .add(field<Float32>("floatm", Float32(0)))
            .add(field<Float64>("doublem", Float64(0)))
        @Assert(compiler.compile(template).execute(context), "")
    }

    // [ISOLATED C001_T016]: blocked or deferred

    @TestCase
    func testCompoundVariable(): Unit {
        let bar = DataModelStruct().add(field<String>("baz", "hello"))
        let foo = DataModelStruct().add(Field("bar", bar))
        let context = DataModelStruct().add(Field("foo", foo))
        @Assert(Mustache.compiler().compile("{{foo.bar.baz}}").execute(context), "hello")
    }

    @TestCase
    func testNullComponentInCompoundVariable(): Unit {
        let compiler = Mustache.compiler()
        let foo = DataModelStruct().add(Field("bar", DataModelNull()))
        let context = DataModelStruct().add(Field("foo", foo))
        try {
            let actual = compiler.compile("{{foo.bar.baz}}").execute(context)
            @Assert(actual, "unused")
            @Fail("expected MustacheException")
        } catch (e: MustacheException) {
            ()
        }
    }

    @TestCase
    func testMissingComponentInCompoundVariable(): Unit {
        let compiler = Mustache.compiler()
        let context = DataModelStruct().add(Field("foo", DataModelStruct()))
        try {
            let actual = compiler.compile("{{foo.bar.baz}}").execute(context)
            @Assert(actual, "unused")
            @Fail("expected MustacheException")
        } catch (e: MustacheException) {
            ()
        }
    }

    @TestCase
    func testNullComponentInCompoundVariableWithDefault(): Unit {
        let rootNullCompiler = Mustache.compiler().nullValue("null")
        let rootNullContext = DataModelStruct().add(Field("foo", DataModelNull()))
        @Assert(rootNullCompiler.compile("{{foo.bar.baz}}").execute(rootNullContext), "null")

        let nestedNullCompiler = Mustache.compiler().nullValue("null")
        let foo = DataModelStruct().add(Field("bar", DataModelNull()))
        let nestedNullContext = DataModelStruct().add(Field("foo", foo))
        @Assert(nestedNullCompiler.compile("{{foo.bar.baz}}").execute(nestedNullContext), "null")
    }

    @TestCase
    func testMissingComponentInCompoundVariableWithDefault(): Unit {
        let missingFooCompiler = Mustache.compiler().defaultValue("?")
        let missingFooContext = DataModelStruct()
        @Assert(missingFooCompiler.compile("{{foo.bar.baz}}").execute(missingFooContext), "?")

        let missingBarCompiler = Mustache.compiler().defaultValue("?")
        let missingBarContext = DataModelStruct().add(Field("foo", DataModelStruct()))
        @Assert(missingBarCompiler.compile("{{foo.bar.baz}}").execute(missingBarContext), "?")
    }

    @TestCase
    func testCompoundVariableAsPlain(): Unit {
        let foo = DataModelStruct().add(field<String>("bar", "hello"))
        let context = DataModelStruct()
            .add(field<String>("foo.bar", "wholekey"))
            .add(Field("foo", foo))
        @Assert(Mustache.compiler().compile("{{foo.bar}}").execute(context), "wholekey")
    }

    @TestCase
    func testShadowedContextWithNull(): Unit {
        let compiler = Mustache.compiler().nullValue("(null)")
        let template = "{{foo}}{{#inner}}{{foo}}{{/inner}}"
        let expected = "outer(null)"
        let objectInner = DataModelStruct().add(Field("foo", DataModelNull()))
        let objectContext = DataModelStruct()
            .add(field<String>("foo", "outer"))
            .add(Field("inner", objectInner))
        @Assert(compiler.compile(template).execute(objectContext), expected)

        let mapInner = DataModelStruct().add(Field("foo", DataModelNull()))
        let mapContext = DataModelStruct()
            .add(field<String>("foo", "outer"))
            .add(Field("inner", mapInner))
        @Assert(compiler.compile(template).execute(mapContext), expected)
    }

    // [ISOLATED C001_T024]: blocked or deferred

    // [ISOLATED C001_T025]: blocked or deferred

    // [ISOLATED C001_T026]: blocked or deferred

    // [ISOLATED C001_T027]: blocked or deferred

    @TestCase
    func testSimpleVariable(): Unit {
        let ctx = DataModelStruct().add(field<String>("foo", "bar"))
        let actual = Mustache.compiler().compile("{{foo}}").execute(ctx)
        @Assert(actual, "bar")
    }

    // [ISOLATED C001_T029]: blocked or deferred

    // [ISOLATED C001_T030]: blocked or deferred

    // [ISOLATED C001_T031]: blocked or deferred

    @TestCase
    func testOneShotSection(): Unit {
        let foo = DataModelStruct().add(field<String>("bar", "baz"))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testListSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let foo = DataModelSeq(ArrayList<DataModel>(items))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "bazbif")
    }

    @TestCase
    func testListIndexSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let foo = DataModelSeq(ArrayList<DataModel>(items))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testListIndexOutOfBoundsSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let foo = DataModelSeq(ArrayList<DataModel>(items))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testListItemSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let foo = DataModelSeq(ArrayList<DataModel>(items))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx)
        @Assert(actual, "baz")
    }

    // [ISOLATED C001_T037]: blocked or deferred

    @TestCase
    func testArraySection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let foo = DataModelSeq(ArrayList<DataModel>(items))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "bazbif")
    }

    @TestCase
    func testArrayIndexSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testArrayIndexOutOfBoundsSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testArrayItemSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testIteratorSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "bazbif")
    }

    @TestCase
    func testIteratorIndexSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testIteratorIndexOutOfBoundsSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testIteratorItemSection(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("bar", "baz")),
            DataModelStruct().add(field<String>("bar", "bif"))
        ]
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx)
        @Assert(actual, "baz")
    }

    @TestCase
    func testEmptyListSection(): Unit {
        let items: Array<DataModel> = []
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testEmptyArraySection(): Unit {
        let items: Array<DataModel> = []
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testEmptyIteratorSection(): Unit {
        let items: Array<DataModel> = []
        let ctx = DataModelStruct().add(Field("foo", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testFalseSection(): Unit {
        let ctx = DataModelStruct().add(field<Bool>("foo", false))
        let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
    }

    @TestCase
    func testNestedListSection(): Unit {
        let bItems: Array<DataModel> = [
            DataModelStruct().add(field<String>("c", "1")),
            DataModelStruct().add(field<String>("c", "2"))
        ]
        let dItems: Array<DataModel> = [
            DataModelStruct().add(field<String>("e", "3")),
            DataModelStruct().add(field<String>("e", "4"))
        ]
        let nested = DataModelStruct()
            .add(Field("b", DataModelSeq(ArrayList<DataModel>(bItems))))
            .add(Field("d", DataModelSeq(ArrayList<DataModel>(dItems))))
        let ctx = DataModelStruct().add(Field("a", nested))
        let actual = Mustache.compiler().compile("{{#a}}{{#b}}{{c}}{{/b}}{{#d}}{{e}}{{/d}}{{/a}}").execute(ctx)
        @Assert(actual, "1234")
    }

    @TestCase
    func testNullSection(): Unit {
        let ctx = DataModelStruct().add(Field("foo", DataModelNull()))
        let template = "{{#foo}}{{bar}}{{/foo}}"
        @Assert(Mustache.compiler().compile(template).execute(ctx), "")
        @Assert(Mustache.compiler().defaultValue("").compile(template).execute(ctx), "")
        @Assert(Mustache.compiler().nullValue("").compile(template).execute(ctx), "")
    }

    @TestCase
    func testMissingNonStrictSection(): Unit {
        let ctx = DataModelStruct()
        let template = "{{#foo}}{{bar}}{{/foo}}"
        @Assert(Mustache.compiler().compile(template).execute(ctx), "")
        @Assert(Mustache.compiler().nullValue("").compile(template).execute(ctx), "")
        @Assert(Mustache.compiler().defaultValue("").compile(template).execute(ctx), "")
    }

    @TestCase
    func testMissingStrictSection(): Unit {
        try {
            let actual = Mustache.compiler().strictSections(true).compile("{{#foo}}{{bar}}{{/foo}}").execute(DataModelStruct())
            @Assert(actual, "")
            @Fail("expected exception")
        } catch (e: MustacheException) {
            return
        }
    }

    @TestCase
    func testMissingStrictSectionNullValue(): Unit {
        try {
            let actual = Mustache.compiler().strictSections(true).nullValue("").compile("{{#foo}}{{bar}}{{/foo}}").execute(DataModelStruct())
            @Assert(actual, "")
            @Fail("expected exception")
        } catch (e: MustacheException) {
            return
        }
    }

    @TestCase
    func testMissingStrictSectionDefaultValue(): Unit {
        try {
            let actual = Mustache.compiler().strictSections(true).defaultValue("").compile("{{#foo}}{{bar}}{{/foo}}").execute(DataModelStruct())
            @Assert(actual, "")
            @Fail("expected exception")
        } catch (e: MustacheException) {
            return
        }
    }

    @TestCase
    func testSectionWithNonFalseyEmptyString(): Unit {
        let ctx = DataModelStruct().add(field<String>("foo", ""))
        @Assert(Mustache.compiler().compile("{{#foo}}test{{/foo}}").execute(ctx), "test")
    }

    @TestCase
    func testSectionWithFalseyEmptyString(): Unit {
        let ctx = DataModelStruct().add(field<String>("foo", "")).add(field<String>("bar", "nonempty"))
        let compiler = Mustache.compiler().emptyStringIsFalse(true)
        @Assert(compiler.compile("{{#foo}}test{{/foo}}").execute(ctx), "")
        @Assert(compiler.compile("{{#bar}}test{{/bar}}").execute(ctx), "test")
        @Assert(compiler.compile("{{^foo}}test{{/foo}}").execute(ctx), "test")
        @Assert(compiler.compile("{{^bar}}test{{/bar}}").execute(ctx), "")
    }

    @TestCase
    func testComment(): Unit {
        @Assert(Mustache.compiler().compile("foo{{! nothing to see here}}bar").execute(DataModelStruct()), "foobar")
    }

    @TestCase
    func testCommentWithFunnyChars(): Unit {
        @Assert(Mustache.compiler().compile("foo{{! {baz\n }}bar").execute(DataModelStruct()), "foobar")
    }

    // [ISOLATED C001_T060]: blocked or deferred

    // [ISOLATED C001_T061]: blocked or deferred

    // [ISOLATED C001_T062]: blocked or deferred

    // [ISOLATED C001_T063]: blocked or deferred

    // [ISOLATED C001_T064]: blocked or deferred

    // [ISOLATED C001_T065]: blocked or deferred

    // [ISOLATED C001_T066]: blocked or deferred

    // [ISOLATED C001_T067]: blocked or deferred

    // [ISOLATED C001_T068]: blocked or deferred

    // [ISOLATED C001_T069]: blocked or deferred

    // [ISOLATED C001_T070]: blocked or deferred

    // [ISOLATED C001_T071]: blocked or deferred

    // [ISOLATED C001_T072]: blocked or deferred

    // [ISOLATED C001_T073]: blocked or deferred

    @TestCase
    func testDelimiterChange(): Unit {
        let firstContext = DataModelStruct()
            .add(field<String>("one", "foo"))
            .add(field<String>("two", "bar"))
            .add(field<String>("three", "baz"))
        let firstResult = Mustache.compiler()
            .compile("{{one}} {{=<% %>=}}<%two%><%={{ }}=%> {{three}}")
            .execute(firstContext)
        @Assert(firstResult, "foo bar baz")

        let secondContext = DataModelStruct()
            .add(field<String>("one", "foo"))
            .add(field<String>("two", "bar"))
            .add(field<String>("three", "baz"))
        let secondResult = Mustache.compiler()
            .compile("{{three}} {{=% %=}}%two%%={{ }}=% {{one}}")
            .execute(secondContext)
        @Assert(secondResult, "baz bar foo")
    }

    @TestCase
    func testUnescapeHTML(): Unit {
        @Assert(Mustache.compiler().escapeHTML(true).compile("{{&a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
        @Assert(Mustache.compiler().escapeHTML(true).compile("{{{a}}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{&a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{{a}}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
    }

    @TestCase
    func testDanglingTag(): Unit {
        @Assert(Mustache.compiler().compile("foo{").execute(DataModelStruct().add(field<String>("a", "<b>"))), "foo{")
        @Assert(Mustache.compiler().compile("foo{{").execute(DataModelStruct().add(field<String>("a", "<b>"))), "foo{{")
        @Assert(Mustache.compiler().compile("foo{{a").execute(DataModelStruct().add(field<String>("a", "<b>"))), "foo{{a")
        @Assert(Mustache.compiler().compile("foo{{a}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "foo{{a}")
    }

    @TestCase
    func testStrayTagCharacters(): Unit {
        @Assert(Mustache.compiler().compile("funny {{a}} business {{").execute(DataModelStruct().add(field<String>("a", "[b]"))), "funny [b] business {{")
        @Assert(Mustache.compiler().compile("funny {{{a}}} business {{").execute(DataModelStruct().add(field<String>("a", "<b>"))), "funny <b> business {{")
        @Assert(Mustache.compiler().compile("{{ funny {{a}} business").execute(DataModelStruct().add(field<String>("a", "[b]"))), "{{ funny [b] business")
        @Assert(Mustache.compiler().compile("{{ funny {{{a}}} business").execute(DataModelStruct().add(field<String>("a", "<b>"))), "{{ funny <b> business")
        @Assert(Mustache.compiler().compile("funny {{a}} business }}").execute(DataModelStruct().add(field<String>("a", "[b]"))), "funny [b] business }}")
        @Assert(Mustache.compiler().compile("funny {{{a}}} business }}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "funny <b> business }}")
        @Assert(Mustache.compiler().compile("}} funny {{a}} business").execute(DataModelStruct().add(field<String>("a", "[b]"))), "}} funny [b] business")
        @Assert(Mustache.compiler().compile("}} funny {{{a}}} business").execute(DataModelStruct().add(field<String>("a", "<b>"))), "}} funny <b> business")
    }

    @TestCase
    func testInvalidUnescapeHTML(): Unit {
        try {
            Mustache.compiler().escapeHTML(true).compile("{{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>")))
            @Fail("expected MustacheParseException")
        } catch (e: MustacheParseException) {
            // Expected.
        }
    }

    @TestCase
    func testEscapeHTML(): Unit {
        @Assert(Mustache.compiler().compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "&lt;b&gt;")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
        @Assert(Mustache.compiler().compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "`="))), "&#x60;&#x3D;")
    }

    @TestCase
    func testUserDefinedEscaping(): Unit {
        let replacements: Array<Array<String>> = [["[", ":BEGIN:"], ["]", ":END:"]]
        let escaper = Escapers.simple(replacements)
        @Assert(Mustache.compiler().withEscaper(escaper).compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "[b]"))), ":BEGIN:b:END:")
    }

    @TestCase
    func testPartialDelimiterMatch(): Unit {
        @Assert(Mustache.compiler().compile("{bob}").execute(DataModelStruct()), "{bob}")
        @Assert(Mustache.compiler().compile("{{bob}bob}}").execute(DataModelStruct().add(field<String>("bob}bob", "bar"))), "bar")
    }

    @TestCase
    func testTopLevelThis(): Unit {
        @Assert(Mustache.compiler().compile("{{this}}").execute(DataModelString("bar")), "bar")
        @Assert(Mustache.compiler().compile("{{.}}").execute(DataModelString("bar")), "bar")
    }

    @TestCase
    func testNestedThis(): Unit {
        let items: Array<DataModel> = [DataModelString("bar"), DataModelString("baz"), DataModelString("bif")]
        let namedTemplate = Mustache.compiler().compile("{{#things}}{{this}}{{/things}}")
        let namedContext = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        @Assert(namedTemplate.execute(namedContext), "barbazbif")
        let dotTemplate = Mustache.compiler().compile("{{#things}}{{.}}{{/things}}")
        let dotContext = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        @Assert(dotTemplate.execute(dotContext), "barbazbif")
    }

    @TestCase
    func testNestedNullThis(): Unit {
        let template = Mustache.compiler().defaultValue("!").compile("{{#things}}{{.}}{{/things}}")
        let items: Array<DataModel> = [DataModelString("bar"), DataModelNull(), DataModelString("bif")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        @Assert(template.execute(context), "bar!bif")
    }

    @TestCase
    func testNewlineSkipping(): Unit {
        let sep = "\n"
        let showWhitespace = { value: String =>
            value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        let items: Array<DataModel> = [DataModelString("one"), DataModelString("two"), DataModelString("three")]
        let emptyItems: Array<DataModel> = []
        let template = "list:" + sep +
            "{{#items}}" + sep +
            "{{this}}" + sep +
            "{{/items}}" + sep +
            "{{^items}}" + sep +
            "no items" + sep +
            "{{/items}}" + sep +
            "endlist"
        let listActual = Mustache.compiler().compile(template).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(items))))
        )
        let listExpected = "list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist"
        @Assert(showWhitespace(listActual), showWhitespace(listExpected))
        let emptyListActual = Mustache.compiler().compile(template).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(emptyItems))))
        )
        let emptyListExpected = "list:" + sep + "no items" + sep + "endlist"
        @Assert(showWhitespace(emptyListActual), showWhitespace(emptyListExpected))

        let htmlTemplate = "<ul>" + sep +
            "  {{#items}}  " + sep +
            "  <li>{{this}}</li>" + sep +
            "  {{/items}}  " + sep +
            "  {{^items}}" + sep +
            "  <li>no items</li>" + sep +
            "  {{/items}}" + sep +
            "</ul>"
        let htmlActual = Mustache.compiler().compile(htmlTemplate).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(items))))
        )
        let htmlExpected = "<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>"
        @Assert(showWhitespace(htmlActual), showWhitespace(htmlExpected))
        let emptyHtmlActual = Mustache.compiler().compile(htmlTemplate).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(emptyItems))))
        )
        let emptyHtmlExpected = "<ul>" + sep + "  <li>no items</li>" + sep + "</ul>"
        @Assert(showWhitespace(emptyHtmlActual), showWhitespace(emptyHtmlExpected))
    }

    @TestCase
    func testNewlineSkippingCRLF(): Unit {
        let sep = "\r\n"
        let showWhitespace = { value: String =>
            value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        let items: Array<DataModel> = [DataModelString("one"), DataModelString("two"), DataModelString("three")]
        let emptyItems: Array<DataModel> = []
        let template = "list:" + sep +
            "{{#items}}" + sep +
            "{{this}}" + sep +
            "{{/items}}" + sep +
            "{{^items}}" + sep +
            "no items" + sep +
            "{{/items}}" + sep +
            "endlist"
        let listActual = Mustache.compiler().compile(template).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(items))))
        )
        let listExpected = "list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist"
        @Assert(showWhitespace(listActual), showWhitespace(listExpected))
        let emptyListActual = Mustache.compiler().compile(template).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(emptyItems))))
        )
        let emptyListExpected = "list:" + sep + "no items" + sep + "endlist"
        @Assert(showWhitespace(emptyListActual), showWhitespace(emptyListExpected))

        let htmlTemplate = "<ul>" + sep +
            "  {{#items}}  " + sep +
            "  <li>{{this}}</li>" + sep +
            "  {{/items}}  " + sep +
            "  {{^items}}" + sep +
            "  <li>no items</li>" + sep +
            "  {{/items}}" + sep +
            "</ul>"
        let htmlActual = Mustache.compiler().compile(htmlTemplate).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(items))))
        )
        let htmlExpected = "<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>"
        @Assert(showWhitespace(htmlActual), showWhitespace(htmlExpected))
        let emptyHtmlActual = Mustache.compiler().compile(htmlTemplate).execute(
            DataModelStruct().add(Field("items", DataModelSeq(ArrayList<DataModel>(emptyItems))))
        )
        let emptyHtmlExpected = "<ul>" + sep + "  <li>no items</li>" + sep + "</ul>"
        @Assert(showWhitespace(emptyHtmlActual), showWhitespace(emptyHtmlExpected))
    }

    @TestCase
    func testNewlineSkippingDelimsTag(): Unit {
        let actual = Mustache.compiler().compile("Begin.\n{{=@ @=}}\nEnd.\n").execute(DataModelStruct())
        let expected = "Begin.\nEnd.\n"
        let visibleExpected = expected.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        let visibleActual = actual.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        @Assert(visibleActual, visibleExpected)
    }

    @TestCase
    func testNoTrimNewlineFromNestedTagAt0(): Unit {
        let context = DataModelStruct().add(field<Bool>("boolean", false))
        let actual = Mustache.compiler().compile(" | {{^boolean}}{{! comment }}\n {{/boolean}} | \n").execute(context)
        let expected = " | \n  | \n"
        let visibleExpected = expected.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        let visibleActual = actual.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        @Assert(visibleActual, visibleExpected)
    }

    @TestCase
    func testTrimBlank(): Unit {
        let segment = StringSegment("  \r\n  ", false)
        @Assert(segment.trimLeadBlank().toString(), "Text(  )-1/0")
        @Assert(segment.trimTrailBlank().toString(), "Text(  \\r\\n)3/-1")
    }

    // [ISOLATED C001_T090]: blocked or deferred

    // [ISOLATED C001_T091]: blocked or deferred

    @TestCase
    func testNewlineNonSkipping(): Unit {
        let template = "thing?: {{#thing}}yes{{/thing}}{{^thing}}no{{/thing}}\n" + "that's nice"
        let showWhitespace = { text: String =>
            text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        let trueContext = DataModelStruct().add(field<Bool>("thing", true))
        let trueOutput = Mustache.compiler().compile(template).execute(trueContext)
        let trueExpected = showWhitespace("thing?: yes\n" + "that's nice")
        @Assert(showWhitespace(trueOutput), trueExpected)
        let falseContext = DataModelStruct().add(field<Bool>("thing", false))
        let falseOutput = Mustache.compiler().compile(template).execute(falseContext)
        let falseExpected = showWhitespace("thing?: no\n" + "that's nice")
        @Assert(showWhitespace(falseOutput), falseExpected)
    }

    @TestCase
    func testNestedContexts(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("thing_name", "bar")),
            DataModelStruct().add(field<String>("thing_name", "baz"))
        ]
        let context = DataModelStruct().add(field<String>("name", "foo"))
            .add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{name}}({{#things}}({{name}}{{thing_name}}){{/things}})"
        let actual = Mustache.compiler().compile(template).execute(context)
        @Assert(actual, "foo((foobar)(foobaz))")
    }

    @TestCase
    func testShadowedContext(): Unit {
        let items: Array<DataModel> = [
            DataModelStruct().add(field<String>("name", "bar")),
            DataModelStruct().add(field<String>("name", "baz"))
        ]
        let context = DataModelStruct().add(field<String>("name", "foo"))
            .add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{name}}({{#things}}({{name}}){{/things}})"
        let actual = Mustache.compiler().compile(template).execute(context)
        @Assert(actual, "foo((bar)(baz))")
    }

    @TestCase
    func testFirst(): Unit {
        let items: Array<DataModel> = [DataModelString("foo"), DataModelString("bar"), DataModelString("baz")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{^-first}}|{{/-first}}{{this}}{{/things}}"
        let actual = Mustache.compiler().compile(template).execute(context)
        @Assert(actual, "foo|bar|baz")
    }

    @TestCase
    func testLast(): Unit {
        let items: Array<DataModel> = [DataModelString("foo"), DataModelString("bar"), DataModelString("baz")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{this}}{{^-last}}|{{/-last}}{{/things}}"
        let actual = Mustache.compiler().compile(template).execute(context)
        @Assert(actual, "foo|bar|baz")
    }

    @TestCase
    func testFirstLast(): Unit {
        let bracketItems: Array<DataModel> = [DataModelString("foo")]
        let bracketContext = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(bracketItems))))
        let bracketTemplate = "{{#things}}{{#-first}}[{{/-first}}{{this}}{{#-last}}]{{/-last}}{{/things}}"
        let bracketOutput = Mustache.compiler().compile(bracketTemplate).execute(bracketContext)
        @Assert(bracketOutput, "[foo]")
        let separatorItems: Array<DataModel> = [DataModelString("foo")]
        let separatorContext = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(separatorItems))))
        let separatorTemplate = "{{#things}}{{this}}{{^-last}}|{{/-last}}{{/things}}"
        let separatorOutput = Mustache.compiler().compile(separatorTemplate).execute(separatorContext)
        @Assert(separatorOutput, "foo")
    }

    @TestCase
    func testFirstLastCombo(): Unit {
        let items: Array<DataModel> = [DataModelString("_and_")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{#-first}}FIRST{{/-first}}{{this}}{{#-last}}LAST{{/-last}}{{/things}}"
        let actual = Mustache.compiler().compile(template).execute(context)
        @Assert(actual, "FIRST_and_LAST")
    }

    @TestCase
    func testInverseFirstLastCombo(): Unit {
        let items: Array<DataModel> = [DataModelString("_and_")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{^-first}}NOT-FIRST{{/-first}}{{this}}{{^-last}}NOT-LAST{{/-last}}{{/things}}"
        @Assert(Mustache.compiler().compile(template).execute(context), "_and_")
    }

    @TestCase
    func testNotFirst(): Unit {
        let items: Array<DataModel> = [DataModelString("1"), DataModelString("2"), DataModelString("3")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{^-first}},{{/-first}}{{this}}{{/things}}"
        @Assert(Mustache.compiler().compile(template).execute(context), "1,2,3")
    }

    @TestCase
    func testNotLast(): Unit {
        let items: Array<DataModel> = [DataModelString("1"), DataModelString("2"), DataModelString("3")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{this}}{{^-last}},{{/-last}}{{/things}}"
        @Assert(Mustache.compiler().compile(template).execute(context), "1,2,3")
    }

    @TestCase
    func testIndex(): Unit {
        let items: Array<DataModel> = [DataModelString("foo"), DataModelString("bar"), DataModelString("baz")]
        let context = DataModelStruct().add(Field("things", DataModelSeq(ArrayList<DataModel>(items))))
        let template = "{{#things}}{{-index}}{{/things}}"
        @Assert(Mustache.compiler().compile(template).execute(context), "123")
    }

    @TestCase
    func testNestedIndex(): Unit {
        let template = "{{#fooList}}\n{{#quantity}}|q{{-index}}={{quantity}}{{/quantity}}|{{name}}\n{{/fooList}}"
        let first = DataModelStruct().add(field<String>("name", "a")).add(field<Int64>("quantity", 1))
        let second = DataModelStruct().add(field<String>("name", "b"))
        let items: Array<DataModel> = [first, second]
        let context = DataModelStruct().add(Field("fooList", DataModelSeq(ArrayList<DataModel>(items))))
        let actual = Mustache.compiler().compile(template).execute(context)
        let expected = "|q1=1|a\n|b\n"
        let actualVisible = actual.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        let expectedVisible = expected.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        @Assert(actualVisible, expectedVisible)
    }

    @TestCase
    func testLineReporting(): Unit {
        let template = "first line\n{{nonexistent}}\nsecond line"
        try {
            Mustache.compiler().compile(template).execute(DataModelStruct())
            @Fail("Referencing a nonexistent variable should throw MustacheException")
        } catch (e: MustacheException) {
            @Assert(e.message.contains("line 2"))
        }
    }

    @TestCase
    func testStandardsModeWithNullValuesInLoop(): Unit {
        let template = "first line\n{{#nullvalue}}foo\n{{/nullvalue}}\nsecond line"
        let context = DataModelStruct().add(Field("nullvalue", DataModelNull()))
        let actual = Mustache.compiler().compile(template).execute(context)
        let expected = "first line\nsecond line"
        let actualVisible = actual.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        let expectedVisible = expected.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        @Assert(actualVisible, expectedVisible)
    }

    @TestCase
    func testStandardsModeWithNullValuesInInverseLoop(): Unit {
        let template = "first line\n{{^nullvalue}}foo{{/nullvalue}} \nsecond line"
        let context = DataModelStruct().add(Field("nullvalue", DataModelNull()))
        let actual = Mustache.compiler().compile(template).execute(context)
        let expected = "first line\nfoo \nsecond line"
        let actualVisible = actual.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        let expectedVisible = expected.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        @Assert(actualVisible, expectedVisible)
    }

    @TestCase
    func testStandardsModeWithDotValue(): Unit {
        let template = "{{#foo}}:{{.}}:{{/foo}}"
        let context = DataModelStruct().add(field<String>("foo", "bar"))
        let actual = Mustache.compiler().standardsMode(true).compile(template).execute(context)
        @Assert(actual, ":bar:")
    }

    @TestCase
    func testStandardsModeWithNoParentContextSearching(): Unit {
        try {
            let template = "{{#parent}}foo{{parentProperty}}bar{{/parent}}"
            let context = DataModelStruct().add(Field("parent", DataModelStruct())).add(field<String>("parentProperty", "bar"))
            Mustache.compiler().standardsMode(true).compile(template).execute(context)
            @Fail("expected MustacheException")
        } catch (_: MustacheException) {
            ()
        }
    }

    @TestCase
    func testMissingValue(): Unit {
        try {
            let context = DataModelStruct().add(field<String>("notmissing", "bar"))
            let actual = Mustache.compiler().compile("{{missing}} {{notmissing}}").execute(context)
            @Assert(actual, "n/a")
            @Fail("expected MustacheException")
        } catch (_: MustacheException) {
            ()
        }
    }

    @TestCase
    func testMissingValueWithDefault(): Unit {
        let compiler = Mustache.compiler().defaultValue("")
        let context = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = compiler.compile("{{missing}}{{notmissing}}").execute(context)
        @Assert(actual, "bar")
    }

    @TestCase
    func testMissingValueWithDefaultNonEmptyString(): Unit {
        let compiler = Mustache.compiler().defaultValue("foo")
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
        @Assert(actual, "foobar")
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution(): Unit {
        let compiler = Mustache.compiler().defaultValue("?{{name}}?")
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
        @Assert(actual, "?missing?bar")
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution2(): Unit {
        let compiler = Mustache.compiler().defaultValue("{{{{name}}}}")
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
        @Assert(actual, "{{missing}}bar")
    }

    @TestCase
    func testMissingValueWithDefaultSubstitution3(): Unit {
        let compiler = Mustache.compiler().defaultValue("{{?{{name}}?}}")
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
        @Assert(actual, "{{?missing?}}bar")
    }

    @TestCase
    func testNullValueGetsDefault(): Unit {
        let compiler = Mustache.compiler().defaultValue("foo")
        let ctx = DataModelStruct()
            .add(field<String>("nonnullvar", "bar"))
            .add(Field("nullvar", DataModelNull()))
        let actual = compiler.compile("{{nullvar}}{{nonnullvar}}").execute(ctx)
        @Assert(actual, "foobar")
    }

    @TestCase
    func testMissingValueWithNullDefault(): Unit {
        try {
            let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
            let actual = Mustache.compiler().nullValue("").compile("{{missing}}{{notmissing}}").execute(ctx)
            @Assert(actual, "bar")
            @Fail("Expected MustacheException")
        } catch (_: MustacheException) {
            return
        }
    }

    @TestCase
    func testInvalidTripleMustache(): Unit {
        try {
            Mustache.compiler().compile("{{{foo}}")
            @Fail("Expected MustacheParseException")
        } catch (e: MustacheParseException) {
            @Assert(e.message, "Invalid triple-mustache tag: {{{foo}} @ line 1")
        }
        try {
            Mustache.compiler().compile("{{{foo}}]")
            @Fail("Expected MustacheParseException")
        } catch (e: MustacheParseException) {
            @Assert(e.message, "Invalid triple-mustache tag: {{{foo}}] @ line 1")
        }
    }

    @TestCase
    func testNullValueGetsNullDefault(): Unit {
        let compiler = Mustache.compiler().nullValue("foo")
        let ctx = DataModelStruct()
            .add(field<String>("nonnullvar", "bar"))
            .add(Field("nullvar", DataModelNull()))
        let actual = compiler.compile("{{nullvar}}{{nonnullvar}}").execute(ctx)
        @Assert(actual, "foobar")
    }

    @TestCase
    func testCompilingDoesntChangeCompilersDelimiters(): Unit {
        let compiler = Mustache.compiler()
        let ctx = DataModelStruct().add(field<String>("variable", "value"))
        let template = "{{=<% %>=}}<% variable %>"
        @Assert(compiler.compile(template).execute(ctx), "value")
        @Assert(compiler.compile(template).execute(ctx), "value")
    }

    // [ISOLATED C001_T120]: blocked or deferred

    // [ISOLATED C001_T121]: blocked or deferred

    // [ISOLATED C001_T122]: blocked or deferred

    // [ISOLATED C001_T123]: blocked or deferred

    // [ISOLATED C001_T124]: blocked or deferred

    // [ISOLATED C001_T125]: blocked or deferred

    @TestCase
    func testNonStandardDefaultDelims(): Unit {
        let compiler = Mustache.compiler().withDelims("<% %>")
        let context = DataModelStruct().add(field<String>("foo", "bar"))
        let actual = compiler.compile("<%foo%>").execute(context)
        @Assert(actual, "bar")
    }
}
