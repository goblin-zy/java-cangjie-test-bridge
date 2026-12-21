package cjmustache
import std.collection.HashMap
import std.collection.HashSet
import std.io.*
import stdx.serialization.serialization.*
import std.unittest.*
import std.unittest.testmacro.*


interface HasDefault {
    func getFoo(): String { return "bar" }
}

interface Interloper {
    func getFoo(): String { return "bang" }
}

@Test
class MustacheTest {
    @TestCase
    func testFieldVariable(): Unit { let ctx = DataModelStruct().add(field<String>("foo", "bar"))
    let actual = Mustache.compiler().compile("{{foo}}").execute(ctx)
    @Assert(actual, "bar") }

    // [ISOLATED C001_T004]: blocked or deferred

    // [ISOLATED C001_T005]: blocked or deferred

    // [ISOLATED C001_T006]: blocked or deferred

    @TestCase
    func testCharSequenceVariable(): Unit { let stringBuffer = StringBuilder()
    stringBuffer.append("bar")
    let ctx = DataModelStruct().add(Field("foo", DataModelString(stringBuffer.toString())))
    @Assert(Mustache.compiler().compile("{{foo}}").execute(ctx), "bar") }

    // [ISOLATED C001_T008]: blocked or deferred

    // [ISOLATED C001_T009]: blocked or deferred

    // [ISOLATED C001_T010]: blocked or deferred

    // [ISOLATED C001_T011]: blocked or deferred

    @TestCase
    func testCallSiteReuse(): Unit { let tmpl = Mustache.compiler().compile("{{foo}}")
    let ctx = DataModelStruct().add(field<String>("foo", "bar"))
    for (ii in 0..50) {
        @Assert(tmpl.execute(ctx), "bar")
    } }

    // [ISOLATED C001_T013]: blocked or deferred

    @TestCase
    func testSectionWithNonFalseyZero(): Unit { let compiler = Mustache.compiler()
    let ctx = DataModelStruct().add(field<Int64>("foo", 0))
    let actual = compiler.compile("{{#foo}}test{{/foo}}").execute(ctx)
    @Assert(actual, "test") }

    @TestCase
    func testSectionWithFalseyZero(): Unit { let compiler = Mustache.compiler().zeroIsFalse(true)
    let template = "{{#intv}}intv{{/intv}}" +
        "{{#longv}}longv{{/longv}}" +
        "{{#floatv}}floatv{{/floatv}}" +
        "{{#doublev}}doublev{{/doublev}}" +
        "{{#longm}}longm{{/longm}}" +
        "{{#intm}}intm{{/intm}}" +
        "{{#floatm}}floatm{{/floatm}}" +
        "{{#doublem}}doublem{{/doublem}}"
    let ctx = DataModelStruct()
        .add(Field("intv", DataModelInt(Int64(Int32(0)))))
        .add(Field("longv", DataModelInt(0)))
        .add(Field("floatv", DataModelFloat(Float64(Float32(0.0)))))
        .add(Field("doublev", DataModelFloat(0.0)))
        .add(Field("intm", DataModelInt(Int64(Int32(0)))))
        .add(Field("longm", DataModelInt(0)))
        .add(Field("floatm", DataModelFloat(Float64(Float32(0.0)))))
        .add(Field("doublem", DataModelFloat(0.0)))
    @Assert(compiler.compile(template).execute(ctx), "") }

    // [ISOLATED C001_T016]: blocked or deferred

    @TestCase
    func testCompoundVariable(): Unit { let bar = DataModelStruct().add(field<String>("baz", "hello"))
    let foo = DataModelStruct().add(Field("bar", bar))
    let ctx = DataModelStruct().add(Field("foo", foo))
    @Assert(Mustache.compiler().compile("{{foo.bar.baz}}").execute(ctx), "hello") }

    @TestCase
    func testNullComponentInCompoundVariable(): Unit { try {
        let compiler = Mustache.compiler()
        let foo = DataModelStruct().add(Field("bar", DataModelNull()))
        let ctx = DataModelStruct().add(Field("foo", foo))
        let actual = compiler.compile("{{foo.bar.baz}}").execute(ctx)
        @Assert(actual, "unused")
        @Fail("expected exception")
    } catch (e: MustacheException) {
        ()
    } }

    @TestCase
    func testMissingComponentInCompoundVariable(): Unit { try {
        let compiler = Mustache.compiler()
        let ctx = DataModelStruct().add(Field("foo", DataModelStruct()))
        let actual = compiler.compile("{{foo.bar.baz}}").execute(ctx)
        @Assert(actual, "unused")
        @Fail("expected exception")
    } catch (e: MustacheException) {
        ()
    } }

    @TestCase
    func testNullComponentInCompoundVariableWithDefault(): Unit { let firstCompiler = Mustache.compiler().nullValue("null")
    let firstContext = DataModelStruct().add(Field("foo", DataModelNull()))
    @Assert(firstCompiler.compile("{{foo.bar.baz}}").execute(firstContext), "null")

    let secondCompiler = Mustache.compiler().nullValue("null")
    let foo = DataModelStruct().add(Field("bar", DataModelNull()))
    let secondContext = DataModelStruct().add(Field("foo", foo))
    @Assert(secondCompiler.compile("{{foo.bar.baz}}").execute(secondContext), "null") }

    @TestCase
    func testMissingComponentInCompoundVariableWithDefault(): Unit { let firstCompiler = Mustache.compiler().defaultValue("?")
    let firstContext = DataModelStruct()
    @Assert(firstCompiler.compile("{{foo.bar.baz}}").execute(firstContext), "?")

    let secondCompiler = Mustache.compiler().defaultValue("?")
    let secondContext = DataModelStruct().add(Field("foo", DataModelStruct()))
    @Assert(secondCompiler.compile("{{foo.bar.baz}}").execute(secondContext), "?") }

    @TestCase
    func testCompoundVariableAsPlain(): Unit { let foo = DataModelStruct().add(field<String>("bar", "hello"))
    let ctx = DataModelStruct()
        .add(field<String>("foo.bar", "wholekey"))
        .add(Field("foo", foo))
    @Assert(Mustache.compiler().compile("{{foo.bar}}").execute(ctx), "wholekey") }

    @TestCase
    func testShadowedContextWithNull(): Unit { let compiler = Mustache.compiler().nullValue("(null)")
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
    @Assert(compiler.compile(template).execute(mapContext), expected) }

    // [ISOLATED C001_T024]: blocked or deferred

    // [ISOLATED C001_T025]: blocked or deferred

    // [ISOLATED C001_T026]: blocked or deferred
    // [ISOLATED C001_T027]: blocked or deferred
    @TestCase
    func testSimpleVariable(): Unit { let ctx = DataModelStruct().add(field<String>("foo", "bar"))
    let actual = Mustache.compiler().compile("{{foo}}").execute(ctx)
    @Assert(actual, "bar") }
    @TestCase
    func testPrimitiveArrayVariable(): Unit { let values = DataModelSeq()
    values.add(DataModelInt(1))
    values.add(DataModelInt(2))
    values.add(DataModelInt(3))
    values.add(DataModelInt(4))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{#foo}}{{this}}{{/foo}}").execute(ctx)
    @Assert(actual, "1234") }
    @TestCase
    func testPrimitiveArrayIndexVariable(): Unit { let values = DataModelSeq()
    values.add(DataModelInt(1))
    values.add(DataModelInt(2))
    values.add(DataModelInt(3))
    values.add(DataModelInt(4))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{foo.0}}").execute(ctx)
    @Assert(actual, "1") }
    @TestCase
    func testPrimitiveArrayIndexOutOfBoundsVariable(): Unit { let comp = Mustache.compiler().defaultValue("?")
    let values = DataModelSeq()
    values.add(DataModelInt(1))
    values.add(DataModelInt(2))
    values.add(DataModelInt(3))
    values.add(DataModelInt(4))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = comp.compile("{{foo.4}}").execute(ctx)
    @Assert(actual, "?") }
    @TestCase
    func testOneShotSection(): Unit { let child = DataModelStruct().add(field<String>("bar", "baz"))
    let ctx = DataModelStruct().add(Field("foo", child))
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
    @Assert(actual, "baz") }
    @TestCase
    func testListSection(): Unit { let values = DataModelSeq()
    values.add(DataModelStruct().add(field<String>("bar", "baz")))
    values.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
    @Assert(actual, "bazbif") }
    @TestCase
    func testListIndexSection(): Unit { let values = DataModelSeq()
    values.add(DataModelStruct().add(field<String>("bar", "baz")))
    values.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx)
    @Assert(actual, "baz") }
    @TestCase
    func testListIndexOutOfBoundsSection(): Unit { let values = DataModelSeq()
    values.add(DataModelStruct().add(field<String>("bar", "baz")))
    values.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx)
    @Assert(actual, "") }
    @TestCase
    func testListItemSection(): Unit { let values = DataModelSeq()
    values.add(DataModelStruct().add(field<String>("bar", "baz")))
    values.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", values))
    let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx)
    @Assert(actual, "baz") }
    // [ISOLATED C001_T037]: blocked or deferred
    @TestCase
    func testArraySection(): Unit { let items = DataModelSeq()
    items.add(DataModelStruct().add(field<String>("bar", "baz")))
    items.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", items))
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
    @Assert(actual, "bazbif") }
    @TestCase
    func testArrayIndexSection(): Unit { let items = DataModelSeq()
    items.add(DataModelStruct().add(field<String>("bar", "baz")))
    items.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", items))
    let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx)
    @Assert(actual, "baz") }
    @TestCase
    func testArrayIndexOutOfBoundsSection(): Unit { let items = DataModelSeq()
    items.add(DataModelStruct().add(field<String>("bar", "baz")))
    items.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", items))
    let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx)
    @Assert(actual, "") }
    @TestCase
    func testArrayItemSection(): Unit { let items = DataModelSeq()
    items.add(DataModelStruct().add(field<String>("bar", "baz")))
    items.add(DataModelStruct().add(field<String>("bar", "bif")))
    let ctx = DataModelStruct().add(Field("foo", items))
    let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx)
    @Assert(actual, "baz") }
    // [ISOLATED C001_T042]: blocked or deferred
    // [ISOLATED C001_T043]: blocked or deferred
    // [ISOLATED C001_T044]: blocked or deferred
    // [ISOLATED C001_T045]: blocked or deferred
    @TestCase
    func testEmptyListSection(): Unit { let ctx = DataModelStruct().add(Field("foo", DataModelSeq()))
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
    @Assert(actual, "") }
    @TestCase
    func testEmptyArraySection(): Unit { let ctx = DataModelStruct().add(Field("foo", DataModelSeq()))
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
    @Assert(actual, "") }
    // [ISOLATED C001_T048]: blocked or deferred
    @TestCase
    func testFalseSection(): Unit { let ctx = DataModelStruct().add(field<Bool>("foo", false))
    @Assert(Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx), "") }
    @TestCase
    func testNestedListSection(): Unit { let bItems = DataModelSeq()
    bItems.add(DataModelStruct().add(field<String>("c", "1")))
    bItems.add(DataModelStruct().add(field<String>("c", "2")))
    let dItems = DataModelSeq()
    dItems.add(DataModelStruct().add(field<String>("e", "3")))
    dItems.add(DataModelStruct().add(field<String>("e", "4")))
    let nested = DataModelStruct().add(Field("b", bItems)).add(Field("d", dItems))
    let ctx = DataModelStruct().add(Field("a", nested))
    let templateText = "{{#a}}{{#b}}{{c}}{{/b}}{{#d}}{{e}}{{/d}}{{/a}}"
    @Assert(Mustache.compiler().compile(templateText).execute(ctx), "1234") }

    @TestCase
    func testNullSection(): Unit { let ctx = DataModelStruct().add(Field("foo", DataModelNull()))
    let templateText = "{{#foo}}{{bar}}{{/foo}}"
    @Assert(Mustache.compiler().compile(templateText).execute(ctx), "")
    @Assert(Mustache.compiler().defaultValue("").compile(templateText).execute(ctx), "")
    @Assert(Mustache.compiler().nullValue("").compile(templateText).execute(ctx), "") }
    @TestCase
    func testMissingNonStrictSection(): Unit { let ctx = DataModelStruct()
    let templateText = "{{#foo}}{{bar}}{{/foo}}"
    @Assert(Mustache.compiler().compile(templateText).execute(ctx), "")
    @Assert(Mustache.compiler().nullValue("").compile(templateText).execute(ctx), "")
    @Assert(Mustache.compiler().defaultValue("").compile(templateText).execute(ctx), "") }
    @TestCase
    func testMissingStrictSection(): Unit { let ctx = DataModelStruct()
    try {
        let actual = Mustache.compiler().strictSections(true).compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
        @Fail("expected exception")
    } catch (e: MustacheException) {} }
    @TestCase
    func testMissingStrictSectionNullValue(): Unit { let ctx = DataModelStruct()
    try {
        let actual = Mustache.compiler().strictSections(true).nullValue("").compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
        @Fail("expected exception")
    } catch (e: MustacheException) {} }
    @TestCase
    func testMissingStrictSectionDefaultValue(): Unit { let ctx = DataModelStruct()
    try {
        let actual = Mustache.compiler().strictSections(true).defaultValue("").compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx)
        @Assert(actual, "")
        @Fail("expected exception")
    } catch (e: MustacheException) {} }
    @TestCase
    func testSectionWithNonFalseyEmptyString(): Unit { let ctx = DataModelStruct().add(field<String>("foo", ""))
    @Assert(Mustache.compiler().compile("{{#foo}}test{{/foo}}").execute(ctx), "test") }
    @TestCase
    func testSectionWithFalseyEmptyString(): Unit { let ctx = DataModelStruct().add(field<String>("foo", "")).add(field<String>("bar", "nonempty"))
    let compiler = Mustache.compiler().emptyStringIsFalse(true)
    @Assert(compiler.compile("{{#foo}}test{{/foo}}").execute(ctx), "")
    @Assert(compiler.compile("{{#bar}}test{{/bar}}").execute(ctx), "test")
    @Assert(compiler.compile("{{^foo}}test{{/foo}}").execute(ctx), "test")
    @Assert(compiler.compile("{{^bar}}test{{/bar}}").execute(ctx), "") }
    @TestCase
    func testComment(): Unit { @Assert(Mustache.compiler().compile("foo{{! nothing to see here}}bar").execute(DataModelStruct()), "foobar") }
    @TestCase
    func testCommentWithFunnyChars(): Unit { @Assert(Mustache.compiler().compile("foo{{! {baz\n }}bar").execute(DataModelStruct()), "foobar") }
    // [ISOLATED C001_T060]: blocked or deferred
    @TestCase
    func testPartial(): Unit { let loader = TestAdapterTemplateLoader({ name: String =>
        let source = if (name == "foo") {
            "inside:{{bar}}"
        } else if (name == "baz") {
            "nonfoo"
        } else {
            throw Exception("Unknown partial: ${name}")
        }
        let stream = ByteBuffer()
        stream.write(source.toArray())
        stream
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let ctx = DataModelStruct().add(field<String>("bar", "foo"))
    let actual = compiler.compile("{{bar}} {{>foo}} {{>baz}} {{bar}}").execute(ctx)
    @Assert(actual, "foo inside:foo nonfoo foo") }
    @TestCase
    func testPartialIndent(): Unit { let loader = TestAdapterTemplateLoader({ _: String =>
        let stream = ByteBuffer()
        stream.write("|\n{{{content}}}\n|\n".toArray())
        stream
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let ctx = DataModelStruct().add(field<String>("content", "<\n->"))
    let actual = compiler.compile("\\\n {{>partial}}\n/\n").execute(ctx)
    @Assert(actual, "\\\n |\n <\n->\n |\n/\n") }
    @TestCase
    func testPartialBlankLines(): Unit { let loader = TestAdapterTemplateLoader({ _: String =>
        let stream = ByteBuffer()
        stream.write("|\na\n\nb\n|\n".toArray())
        stream
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let actual = compiler.compile("\\\n\t{{>partial}}\n/\n").execute(DataModelStruct())
    @Assert(actual, "\\\n\t|\n\ta\n\t\n\tb\n\t|\n/\n") }
    @TestCase
    func testNestedPartialBlankLines(): Unit { let loader = TestAdapterTemplateLoader({ name: String =>
        let source = if (name == "partial") {
            "1\n\t{{>nest}}\n1\n"
        } else {
            "2\na\n\nb\n2\n"
        }
        let stream = ByteBuffer()
        stream.write(source.toArray())
        stream
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let actual = compiler.compile("\\\n\t{{>partial}}\n/\n").execute(DataModelStruct())
    @Assert(actual, "\\\n\t1\n\t\t2\n\t\ta\n\t\t\n\t\tb\n\t\t2\n\t1\n/\n") }
    @TestCase
    func testNestedPartialBlankLinesCRLF(): Unit { let loader = TestAdapterTemplateLoader({ name: String =>
        let source = if (name == "partial") {
            "1\r\n\t{{>nest}}\r\n1\r\n"
        } else {
            "2\r\na\r\n\r\nb\r\n2\r\n"
        }
        let stream = ByteBuffer()
        stream.write(source.toArray())
        stream
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let actual = compiler.compile("\\\r\n\t{{>partial}}\r\n/\r\n").execute(DataModelStruct())
    @Assert(actual, "\\\r\n\t1\r\n\t\t2\r\n\t\ta\r\n\t\t\r\n\t\tb\r\n\t\t2\r\n\t1\r\n/\r\n") }
    @TestCase
    func testNestedPartialIndent(): Unit { let partials = HashMap<String, String>()
    partials["partial"] = "1\n {{>nest}}\n1\n"
    partials["nest"] = "2\n{{{content}}}\n2\n"
    let loader = TestAdapterTemplateLoader({ name: String =>
        let source = ByteBuffer()
        source.write(partials[name].toArray())
        source
    })
    let compiler = Mustache.compiler().withLoader(loader)
    let context = DataModelStruct().add(field<String>("content", "<\n->"))
    let actual = compiler.compile("|\n {{>partial}}\n|\n").execute(context)
    @Assert(actual, "|\n 1\n  2\n  <\n->\n  2\n 1\n|\n") }
    @TestCase
    func testPartialIndentWithVariableAtTheStart(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write("{{{content}}}\n|\n".toArray())
        source
    }))
    let context = DataModelStruct().add(field<String>("content", "<\n->"))
    let actual = compiler.compile("\\\n {{>partial}}\n/\n").execute(context)
    @Assert(actual, "\\\n <\n->\n |\n/\n") }
    @TestCase
    func testPartialIndentWithBlock(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write("|\n{{#show}}\n{{{content}}}{{/show}}\n|\n".toArray())
        source
    }))
    let context = DataModelStruct().add(field<Bool>("show", true)).add(field<String>("content", "<\n->"))
    let actual = compiler.compile("\\\n {{>partial}}\n/\n").execute(context)
    @Assert(actual, "\\\n |\n <\n->\n |\n/\n") }
    @TestCase
    func testPartialIndentInBlock(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write("content".toArray())
        source
    }))
    let context = DataModelStruct().add(field<Bool>("show", true))
    let actual = compiler.compile("{{#show}}\n {{>partial}}\n{{/show}}\n").execute(context)
    @Assert(actual, " content") }
    @TestCase
    func testPartialIndentWithBlockAtStart(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write("{{#show}}\n{{{content}}}{{/show}}\n|\n".toArray())
        source
    }))
    let context = DataModelStruct().add(field<Bool>("show", true)).add(field<String>("content", "<\n->"))
    let actual = compiler.compile("\\\n {{>partial}}\n/\n").execute(context)
    @Assert(actual, "\\\n <\n->\n |\n/\n") }
    @TestCase
    func testPartialIndentWithInlineBlock(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write("line {{#show}}content{{/show}}\n".toArray())
        source
    }))
    let context = DataModelStruct().add(field<Bool>("show", true))
    let actual = compiler.compile("\\\n {{>partial}}\n/\n").execute(context)
    @Assert(actual, "\\\n line content\n/\n") }
    @TestCase
    func testPartialPlusNestedContext(): Unit { let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ name: String =>
        let templateText = if (name == "nested") { "{{name}}{{thing_name}}" } else { "nonfoo" }
        let source = ByteBuffer()
        source.write(templateText.toArray())
        source
    }))
    let things = DataModelSeq()
    things.add(DataModelStruct().add(field<String>("thing_name", "bar")))
    things.add(DataModelStruct().add(field<String>("thing_name", "baz")))
    let context = DataModelStruct().add(field<String>("name", "foo")).add(Field("things", things))
    let actual = compiler.compile("{{name}}({{#things}}({{>nested}}){{/things}})").execute(context)
    @Assert(actual, "foo((foobar)(foobaz))") }
    @TestCase
    func testRecursivePartial(): Unit { let template = "[{{name}}{{#properties}}, {{> schema.mustache}}{{/properties}}]"
    let compiler = Mustache.compiler().withLoader(TestAdapterTemplateLoader({ _: String =>
        let source = ByteBuffer()
        source.write(template.toArray())
        source
    }))
    let level2a = DataModelStruct().add(field<String>("name", "level2a")).add(Field("properties", DataModelSeq()))
    let level1a = DataModelStruct().add(field<String>("name", "level1a")).add(Field("properties", level2a))
    let level2b = DataModelStruct().add(field<String>("name", "level2b")).add(Field("properties", DataModelNull()))
    let level1b = DataModelStruct().add(field<String>("name", "level1b")).add(Field("properties", level2b))
    let properties = DataModelSeq()
    properties.add(level1a)
    properties.add(level1b)
    let context = DataModelStruct().add(field<String>("name", "level0")).add(Field("properties", properties))
    let actual = compiler.compile(template).execute(context)
    @Assert(actual, "[level0, [level1a, [level2a]], [level1b, [level2b]]]") }
    @TestCase
    func testDelimiterChange(): Unit { func makeContext(): DataModel {
        return DataModelStruct().add(field<String>("one", "foo")).add(field<String>("two", "bar")).add(field<String>("three", "baz"))
    }
    @Assert(Mustache.compiler().compile("{{one}} {{=<% %>=}}<%two%><%={{ }}=%> {{three}}").execute(makeContext()), "foo bar baz")
    @Assert(Mustache.compiler().compile("{{three}} {{=% %=}}%two%%={{ }}=% {{one}}").execute(makeContext()), "baz bar foo") }
    @TestCase
    func testUnescapeHTML(): Unit { func makeContext(): DataModel {
        return DataModelStruct().add(field<String>("a", "<b>"))
    }
    @Assert(Mustache.compiler().escapeHTML(true).compile("{{&a}}").execute(makeContext()), "<b>")
    @Assert(Mustache.compiler().escapeHTML(true).compile("{{{a}}}").execute(makeContext()), "<b>")
    @Assert(Mustache.compiler().escapeHTML(false).compile("{{&a}}").execute(makeContext()), "<b>")
    @Assert(Mustache.compiler().escapeHTML(false).compile("{{{a}}}").execute(makeContext()), "<b>") }

    @TestCase
    func testDanglingTag(): Unit { func render(template: String): String {
        let ctx = DataModelStruct().add(field<String>("a", "<b>"))
        return Mustache.compiler().compile(template).execute(ctx)
    }
    @Assert(render("foo{"), "foo{")
    @Assert(render("foo{{"), "foo{{")
    @Assert(render("foo{{a"), "foo{{a")
    @Assert(render("foo{{a}"), "foo{{a}") }
    @TestCase
    func testStrayTagCharacters(): Unit { func render(template: String, value: String): String {
        let ctx = DataModelStruct().add(field<String>("a", value))
        return Mustache.compiler().compile(template).execute(ctx)
    }
    @Assert(render("funny {{a}} business {{", "[b]"), "funny [b] business {{")
    @Assert(render("funny {{{a}}} business {{", "<b>"), "funny <b> business {{")
    @Assert(render("{{ funny {{a}} business", "[b]"), "{{ funny [b] business")
    @Assert(render("{{ funny {{{a}}} business", "<b>"), "{{ funny <b> business")
    @Assert(render("funny {{a}} business }}", "[b]"), "funny [b] business }}")
    @Assert(render("funny {{{a}}} business }}", "<b>"), "funny <b> business }}")
    @Assert(render("}} funny {{a}} business", "[b]"), "}} funny [b] business")
    @Assert(render("}} funny {{{a}}} business", "<b>"), "}} funny <b> business") }
    @TestCase
    func testInvalidUnescapeHTML(): Unit { try {
        Mustache.compiler().escapeHTML(true).compile("{{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>")))
        @Fail("expected MustacheParseException")
    } catch (_: MustacheParseException) {
        ()
    } }
    @TestCase
    func testEscapeHTML(): Unit { @Assert(Mustache.compiler().compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "&lt;b&gt;")
    @Assert(Mustache.compiler().escapeHTML(false).compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "<b>"))), "<b>")
    @Assert(Mustache.compiler().compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "`="))), "&#x60;&#x3D;") }
    @TestCase
    func testUserDefinedEscaping(): Unit { let escaper = Escapers.simple([["[", ":BEGIN:"], ["]", ":END:"]])
    let actual = Mustache.compiler().withEscaper(escaper).compile("{{a}}").execute(DataModelStruct().add(field<String>("a", "[b]")))
    @Assert(actual, ":BEGIN:b:END:") }
    @TestCase
    func testPartialDelimiterMatch(): Unit { @Assert(Mustache.compiler().compile("{bob}").execute(DataModelStruct()), "{bob}")
    @Assert(Mustache.compiler().compile("{{bob}bob}}").execute(DataModelStruct().add(field<String>("bob}bob", "bar"))), "bar") }
    @TestCase
    func testTopLevelThis(): Unit { @Assert(Mustache.compiler().compile("{{this}}").execute(DataModelString("bar")), "bar")
    @Assert(Mustache.compiler().compile("{{.}}").execute(DataModelString("bar")), "bar") }
    @TestCase
    func testNestedThis(): Unit { func makeContext(): DataModelStruct {
        let things = DataModelSeq()
        things.add(DataModelString("bar"))
        things.add(DataModelString("baz"))
        things.add(DataModelString("bif"))
        return DataModelStruct().add(Field("things", things))
    }
    @Assert(Mustache.compiler().compile("{{#things}}{{this}}{{/things}}").execute(makeContext()), "barbazbif")
    @Assert(Mustache.compiler().compile("{{#things}}{{.}}{{/things}}").execute(makeContext()), "barbazbif") }
    @TestCase
    func testNestedNullThis(): Unit { let template = Mustache.compiler().defaultValue("!").compile("{{#things}}{{.}}{{/things}}")
    let things = DataModelSeq()
    things.add(DataModelString("bar"))
    things.add(DataModelNull())
    things.add(DataModelString("bif"))
    @Assert(template.execute(DataModelStruct().add(Field("things", things))), "bar!bif") }
    @TestCase
    func testNewlineSkipping(): Unit { let sep = "\n"
    func showWhitespace(value: String): String {
        return value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    func makeContext(populated: Bool): DataModelStruct {
        let items = DataModelSeq()
        if (populated) {
            items.add(DataModelString("one"))
            items.add(DataModelString("two"))
            items.add(DataModelString("three"))
        }
        return DataModelStruct().add(Field("items", items))
    }
    func checkRender(expected: String, source: String, context: DataModelStruct): Unit {
        let actual = Mustache.compiler().compile(source).execute(context)
        @Assert(showWhitespace(actual), showWhitespace(expected))
    }
    let tmpl = "list:" + sep +
        "{{#items}}" + sep +
        "{{this}}" + sep +
        "{{/items}}" + sep +
        "{{^items}}" + sep +
        "no items" + sep +
        "{{/items}}" + sep +
        "endlist"
    checkRender("list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist", tmpl, makeContext(true))
    checkRender("list:" + sep + "no items" + sep + "endlist", tmpl, makeContext(false))
    let htmlTmpl = "<ul>" + sep +
        "  {{#items}}  " + sep +
        "  <li>{{this}}</li>" + sep +
        "  {{/items}}  " + sep +
        "  {{^items}}" + sep +
        "  <li>no items</li>" + sep +
        "  {{/items}}" + sep +
        "</ul>"
    checkRender("<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>", htmlTmpl, makeContext(true))
    checkRender("<ul>" + sep + "  <li>no items</li>" + sep + "</ul>", htmlTmpl, makeContext(false)) }
    @TestCase
    func testNewlineSkippingCRLF(): Unit { let sep = "\r\n"
    func showWhitespace(value: String): String {
        return value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    func makeContext(populated: Bool): DataModelStruct {
        let items = DataModelSeq()
        if (populated) {
            items.add(DataModelString("one"))
            items.add(DataModelString("two"))
            items.add(DataModelString("three"))
        }
        return DataModelStruct().add(Field("items", items))
    }
    func checkRender(expected: String, source: String, context: DataModelStruct): Unit {
        let actual = Mustache.compiler().compile(source).execute(context)
        @Assert(showWhitespace(actual), showWhitespace(expected))
    }
    let tmpl = "list:" + sep +
        "{{#items}}" + sep +
        "{{this}}" + sep +
        "{{/items}}" + sep +
        "{{^items}}" + sep +
        "no items" + sep +
        "{{/items}}" + sep +
        "endlist"
    checkRender("list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist", tmpl, makeContext(true))
    checkRender("list:" + sep + "no items" + sep + "endlist", tmpl, makeContext(false))
    let htmlTmpl = "<ul>" + sep +
        "  {{#items}}  " + sep +
        "  <li>{{this}}</li>" + sep +
        "  {{/items}}  " + sep +
        "  {{^items}}" + sep +
        "  <li>no items</li>" + sep +
        "  {{/items}}" + sep +
        "</ul>"
    checkRender("<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>", htmlTmpl, makeContext(true))
    checkRender("<ul>" + sep + "  <li>no items</li>" + sep + "</ul>", htmlTmpl, makeContext(false)) }
    @TestCase
    func testNewlineSkippingDelimsTag(): Unit { func showWhitespace(value: String): String {
        return value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    let actual = Mustache.compiler().compile("Begin.\n{{=@ @=}}\nEnd.\n").execute(DataModelStruct())
    @Assert(showWhitespace(actual), showWhitespace("Begin.\nEnd.\n")) }
    @TestCase
    func testNoTrimNewlineFromNestedTagAt0(): Unit { func showWhitespace(value: String): String {
        return value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    let context = DataModelStruct().add(field<Bool>("boolean", false))
    let actual = Mustache.compiler().compile(" | {{^boolean}}{{! comment }}\n {{/boolean}} | \n").execute(context)
    @Assert(showWhitespace(actual), showWhitespace(" | \n  | \n")) }
    @TestCase
    func testTrimBlank(): Unit { let segment = StringSegment("  \r\n  ", false)
    @Assert(segment.trimLeadBlank().toString(), "Text(  )-1/0")
    @Assert(segment.trimTrailBlank().toString(), "Text(  \\r\\n)3/-1") }
    @TestCase
    func testVisit(): Unit { let template = "{{#one}}1{{/one}} {{^two}}2{{three}}{{/two}}{{four}}"
    let keys = HashSet<String>()
    let visitor = TestAdapterVisitor(
        { text: String => () },
        { name: String =>
            keys.add(name)
            ()
        },
        { name: String =>
            keys.add(name)
            true
        },
        { name: String =>
            keys.add(name)
            true
        },
        { name: String =>
            keys.add(name)
            true
        }
    )
    Mustache.compiler().compile(template).visit(visitor)
    let expected = ["one", "two", "three", "four"]
    @Assert(keys.size, expected.size)
    for (name in expected) {
        @Assert(keys.contains(name))
    } }
    @TestCase
    func testVisitNested(): Unit { let template = "{{#one}}1{{/one}} {{^two}}2{{two_and_half}}{{#five}}{{three}}{{/five}}{{/two}} {{#one}}{{three}}{{/one}} {{four}}{{! ignore me }}"
    let keys = HashSet<String>()
    let visitor = TestAdapterVisitor(
        { text: String => () },
        { name: String =>
            keys.add(name)
            ()
        },
        { name: String =>
            keys.add(name)
            true
        },
        { name: String =>
            keys.add(name)
            true
        },
        { name: String =>
            keys.add(name)
            true
        }
    )
    Mustache.compiler().compile(template).visit(visitor)
    let expected = ["one", "two", "three", "four", "two_and_half", "five"]
    @Assert(keys.size, expected.size)
    for (name in expected) {
        @Assert(keys.contains(name))
    } }
    @TestCase
    func testNewlineNonSkipping(): Unit { let tmpl = "thing?: {{#thing}}yes{{/thing}}{{^thing}}no{{/thing}}\n" +
        "that's nice"
    let trueContext = DataModelStruct().add(field<Bool>("thing", true))
    @Assert(Mustache.compiler().compile(tmpl).execute(trueContext), "thing?: yes\nthat's nice")
    let falseContext = DataModelStruct().add(field<Bool>("thing", false))
    @Assert(Mustache.compiler().compile(tmpl).execute(falseContext), "thing?: no\nthat's nice") }
    @TestCase
    func testNestedContexts(): Unit { let things = DataModelSeq()
    things.add(DataModelStruct().add(field<String>("thing_name", "bar")))
    things.add(DataModelStruct().add(field<String>("thing_name", "baz")))
    let ctx = DataModelStruct().add(field<String>("name", "foo")).add(Field("things", things))
    let tmpl = "{{name}}({{#things}}({{name}}{{thing_name}}){{/things}})"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "foo((foobar)(foobaz))") }
    @TestCase
    func testShadowedContext(): Unit { let things = DataModelSeq()
    things.add(DataModelStruct().add(field<String>("name", "bar")))
    things.add(DataModelStruct().add(field<String>("name", "baz")))
    let ctx = DataModelStruct().add(field<String>("name", "foo")).add(Field("things", things))
    let tmpl = "{{name}}({{#things}}({{name}}){{/things}})"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "foo((bar)(baz))") }
    @TestCase
    func testFirst(): Unit { let things = DataModelSeq()
    things.add(DataModelString("foo"))
    things.add(DataModelString("bar"))
    things.add(DataModelString("baz"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{^-first}}|{{/-first}}{{this}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "foo|bar|baz") }
    @TestCase
    func testLast(): Unit { let things = DataModelSeq()
    things.add(DataModelString("foo"))
    things.add(DataModelString("bar"))
    things.add(DataModelString("baz"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{this}}{{^-last}}|{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "foo|bar|baz") }
    @TestCase
    func testFirstLast(): Unit { let firstThings = DataModelSeq()
    firstThings.add(DataModelString("foo"))
    let firstContext = DataModelStruct().add(Field("things", firstThings))
    let bracketed = "{{#things}}{{#-first}}[{{/-first}}{{this}}{{#-last}}]{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(bracketed).execute(firstContext), "[foo]")
    let secondThings = DataModelSeq()
    secondThings.add(DataModelString("foo"))
    let secondContext = DataModelStruct().add(Field("things", secondThings))
    let separated = "{{#things}}{{this}}{{^-last}}|{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(separated).execute(secondContext), "foo") }
    @TestCase
    func testFirstLastCombo(): Unit { let things = DataModelSeq()
    things.add(DataModelString("_and_"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{#-first}}FIRST{{/-first}}{{this}}{{#-last}}LAST{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "FIRST_and_LAST") }
    @TestCase
    func testInverseFirstLastCombo(): Unit { let things = DataModelSeq()
    things.add(DataModelString("_and_"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{^-first}}NOT-FIRST{{/-first}}{{this}}{{^-last}}NOT-LAST{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "_and_") }
    @TestCase
    func testNotFirst(): Unit { let things = DataModelSeq()
    things.add(DataModelString("1"))
    things.add(DataModelString("2"))
    things.add(DataModelString("3"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{^-first}},{{/-first}}{{this}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "1,2,3") }

    @TestCase
    func testNotLast(): Unit { let things = DataModelSeq()
    things.add(DataModelString("1"))
    things.add(DataModelString("2"))
    things.add(DataModelString("3"))
    let ctx = DataModelStruct().add(Field("things", things))
    let tmpl = "{{#things}}{{this}}{{^-last}},{{/-last}}{{/things}}"
    @Assert(Mustache.compiler().compile(tmpl).execute(ctx), "1,2,3") }
    @TestCase
    func testIndex(): Unit { let compiler = Mustache.compiler()
    let things = DataModelSeq()
    things.add(DataModelString("foo"))
    things.add(DataModelString("bar"))
    things.add(DataModelString("baz"))
    let context = DataModelStruct().add(Field("things", things))
    let actual = compiler.compile("{{#things}}{{-index}}{{/things}}").execute(context)
    @Assert(actual, "123") }
    @TestCase
    func testNestedIndex(): Unit { let template = "{{#fooList}}\n" +
        "{{#quantity}}|q{{-index}}={{quantity}}{{/quantity}}|{{name}}\n" +
        "{{/fooList}}"
    let compiler = Mustache.compiler()
    let fooList = DataModelSeq()
    fooList.add(DataModelStruct().add(field<String>("name", "a")).add(field<Int64>("quantity", 1)))
    fooList.add(DataModelStruct().add(field<String>("name", "b")))
    let context = DataModelStruct().add(Field("fooList", fooList))
    let actual = compiler.compile(template).execute(context)
    @Assert(actual, "|q1=1|a\n|b\n") }
    @TestCase
    func testLineReporting(): Unit { let tmpl = "first line\n{{nonexistent}}\nsecond line"
    try {
        Mustache.compiler().compile(tmpl).execute(DataModelStruct())
        @Fail("Referencing a nonexistent variable should throw MustacheException")
    } catch (e: MustacheException) {
        @Assert(e.message.contains("line 2"))
    } }
    @TestCase
    func testStandardsModeWithNullValuesInLoop(): Unit { let ctx = DataModelStruct().add(Field("nullvalue", DataModelNull()))
    let tmpl = "first line\n{{#nullvalue}}foo\n{{/nullvalue}}\nsecond line"
    let actual = Mustache.compiler().compile(tmpl).execute(ctx)
    @Assert(actual, "first line\nsecond line") }
    @TestCase
    func testStandardsModeWithNullValuesInInverseLoop(): Unit { let ctx = DataModelStruct().add(Field("nullvalue", DataModelNull()))
    let tmpl = "first line\n{{^nullvalue}}foo{{/nullvalue}} \nsecond line"
    let actual = Mustache.compiler().compile(tmpl).execute(ctx)
    @Assert(actual, "first line\nfoo \nsecond line") }
    @TestCase
    func testStandardsModeWithDotValue(): Unit { let tmpl = "{{#foo}}:{{.}}:{{/foo}}"
    let compiled = Mustache.compiler().standardsMode(true).compile(tmpl)
    let ctx = DataModelStruct().add(field<String>("foo", "bar"))
    let actual = compiled.execute(ctx)
    @Assert(actual, ":bar:") }
    @TestCase
    func testStandardsModeWithNoParentContextSearching(): Unit { try {
        let tmpl = "{{#parent}}foo{{parentProperty}}bar{{/parent}}"
        let compiled = Mustache.compiler().standardsMode(true).compile(tmpl)
        let ctx = DataModelStruct().add(Field("parent", DataModelStruct())).add(field<String>("parentProperty", "bar"))
        compiled.execute(ctx)
        @Fail("expected exception")
    } catch (e: MustacheException) {
    } }
    @TestCase
    func testMissingValue(): Unit { try {
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = Mustache.compiler().compile("{{missing}} {{notmissing}}").execute(ctx)
        @Assert(actual, "n/a")
        @Fail("expected exception")
    } catch (e: MustacheException) {
    } }
    @TestCase
    func testMissingValueWithDefault(): Unit { let compiler = Mustache.compiler().defaultValue("")
    let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
    let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
    @Assert(actual, "bar") }
    @TestCase
    func testMissingValueWithDefaultNonEmptyString(): Unit { let compiler = Mustache.compiler().defaultValue("foo")
    let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
    let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
    @Assert(actual, "foobar") }
    @TestCase
    func testMissingValueWithDefaultSubstitution(): Unit { let compiler = Mustache.compiler().defaultValue("?{{name}}?")
    let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
    let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
    @Assert(actual, "?missing?bar") }
    @TestCase
    func testMissingValueWithDefaultSubstitution2(): Unit { let compiler = Mustache.compiler().defaultValue("{{{{name}}}}")
    let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
    let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
    @Assert(actual, "{{missing}}bar") }
    @TestCase
    func testMissingValueWithDefaultSubstitution3(): Unit { let compiler = Mustache.compiler().defaultValue("{{?{{name}}?}}")
    let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
    let actual = compiler.compile("{{missing}}{{notmissing}}").execute(ctx)
    @Assert(actual, "{{?missing?}}bar") }
    @TestCase
    func testNullValueGetsDefault(): Unit { let compiler = Mustache.compiler().defaultValue("foo")
    let ctx = DataModelStruct().add(field<String>("nonnullvar", "bar")).add(Field("nullvar", DataModelNull()))
    let actual = compiler.compile("{{nullvar}}{{nonnullvar}}").execute(ctx)
    @Assert(actual, "foobar") }
    @TestCase
    func testMissingValueWithNullDefault(): Unit { try {
        let ctx = DataModelStruct().add(field<String>("notmissing", "bar"))
        let actual = Mustache.compiler().nullValue("").compile("{{missing}}{{notmissing}}").execute(ctx)
        @Assert(actual, "bar")
        @Fail("Expected MustacheException")
    } catch (e: MustacheException) {
        return
    } }
    @TestCase
    func testInvalidTripleMustache(): Unit { try {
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
    } }
    @TestCase
    func testNullValueGetsNullDefault(): Unit { let compiler = Mustache.compiler().nullValue("foo")
    let ctx = DataModelStruct().add(field<String>("nonnullvar", "bar")).add(Field("nullvar", DataModelNull()))
    let actual = compiler.compile("{{nullvar}}{{nonnullvar}}").execute(ctx)
    @Assert(actual, "foobar") }
    @TestCase
    func testCompilingDoesntChangeCompilersDelimiters(): Unit { let compiler = Mustache.compiler()
    let ctx = DataModelStruct().add(field<String>("variable", "value"))
    let first = compiler.compile("{{=<% %>=}}<% variable %>").execute(ctx)
    @Assert(first, "value")
    let second = compiler.compile("{{=<% %>=}}<% variable %>").execute(ctx)
    @Assert(second, "value") }
    // [ISOLATED C001_T120]: blocked or deferred
    // [ISOLATED C001_T121]: blocked or deferred
    // [ISOLATED C001_T122]: blocked or deferred
    // [ISOLATED C001_T123]: blocked or deferred
    // [ISOLATED C001_T124]: blocked or deferred
    // [ISOLATED C001_T125]: blocked or deferred

    @TestCase
    func testNonStandardDefaultDelims(): Unit { let compiler = Mustache.compiler().withDelims("<% %>")
    let ctx = DataModelStruct().add(field<String>("foo", "bar"))
    let actual = compiler.compile("<%foo%>").execute(ctx)
    @Assert(actual, "bar") }
}

class TestAdapterTemplateLoader <: TemplateLoader {
    public TestAdapterTemplateLoader(private let on_getTemplate: (String) -> InputStream) {}
    public func getTemplate(name: String): InputStream { return this.on_getTemplate(name) }
}

class TestAdapterVisitor <: Visitor {
    public TestAdapterVisitor(private let on_visitText: (String) -> Unit, private let on_visitVariable: (String) -> Unit, private let on_visitInclude: (String) -> Bool, private let on_visitSection: (String) -> Bool, private let on_visitInvertedSection: (String) -> Bool) {}
    public func visitText(text: String): Unit { return this.on_visitText(text) }
    public func visitVariable(name: String): Unit { return this.on_visitVariable(name) }
    public func visitInclude(name: String): Bool { return this.on_visitInclude(name) }
    public func visitSection(name: String): Bool { return this.on_visitSection(name) }
    public func visitInvertedSection(name: String): Bool { return this.on_visitInvertedSection(name) }
}
