package cjmustache
import std.collection.ArrayList
import std.collection.HashMap
import std.unittest.*
import std.unittest.testmacro.*
import stdx.serialization.serialization.*
import std.io.*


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
        let compiler = Mustache.compiler()
        let ctx = HashMap<String, Int64>()
        ctx["foo"] = 0i64
        let actual = compiler.compile("{{#foo}}test{{/foo}}").execute(ctx.serialize())
        func showWhitespace(value: String): String {
            return value.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        @Assert(showWhitespace(actual), showWhitespace("test"))
    }

    // [ISOLATED C001_T015]: blocked or deferred

    // [ISOLATED C001_T016]: blocked or deferred

    // [ISOLATED C001_T017]: blocked or deferred

    // [ISOLATED C001_T018]: blocked or deferred

    // [ISOLATED C001_T019]: blocked or deferred

    // [ISOLATED C001_T020]: blocked or deferred

    // [ISOLATED C001_T021]: blocked or deferred

    // [ISOLATED C001_T022]: blocked or deferred

    // [ISOLATED C001_T023]: blocked or deferred

    // [ISOLATED C001_T024]: blocked or deferred

    // [ISOLATED C001_T025]: blocked or deferred

    // [ISOLATED C001_T026]: blocked or deferred

    // [ISOLATED C001_T027]: blocked or deferred

    @TestCase
    func testSimpleVariable(): Unit { let ctx = HashMap<String, String>()
    ctx.add("foo", "bar")
    let actual = Mustache.compiler().compile("{{foo}}").execute(ctx.serialize())
    @Assert(actual, "bar") }

    @TestCase
    func testPrimitiveArrayVariable(): Unit { let ctx = HashMap<String, Array<Int32>>()
    ctx.add("foo", [1, 2, 3, 4])
    let actual = Mustache.compiler().compile("{{#foo}}{{this}}{{/foo}}").execute(ctx.serialize())
    @Assert(actual, "1234") }

    @TestCase
    func testPrimitiveArrayIndexVariable(): Unit { let ctx = HashMap<String, Array<Int32>>()
    ctx.add("foo", [1, 2, 3, 4])
    let actual = Mustache.compiler().compile("{{foo.0}}").execute(ctx.serialize())
    @Assert(actual, "1") }

    @TestCase
    func testPrimitiveArrayIndexOutOfBoundsVariable(): Unit { let comp = Mustache.compiler().defaultValue("?")
    let ctx = HashMap<String, Array<Int32>>()
    ctx.add("foo", [1, 2, 3, 4])
    let actual = comp.compile("{{foo.4}}").execute(ctx.serialize())
    @Assert(actual, "?") }

    @TestCase
    func testOneShotSection(): Unit { let inner = HashMap<String, String>()
    inner.add("bar", "baz")
    let ctx = HashMap<String, HashMap<String, String>>()
    ctx.add("foo", inner)
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx.serialize())
    @Assert(actual, "baz") }

    @TestCase
    func testListSection(): Unit { let first = HashMap<String, String>()
    first.add("bar", "baz")
    let second = HashMap<String, String>()
    second.add("bar", "bif")
    let items = ArrayList<HashMap<String, String>>()
    items.add(first)
    items.add(second)
    let ctx = HashMap<String, ArrayList<HashMap<String, String>>>()
    ctx.add("foo", items)
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx.serialize())
    @Assert(actual, "bazbif") }

    @TestCase
    func testListIndexSection(): Unit { let first = HashMap<String, String>()
    first.add("bar", "baz")
    let second = HashMap<String, String>()
    second.add("bar", "bif")
    let items = ArrayList<HashMap<String, String>>()
    items.add(first)
    items.add(second)
    let ctx = HashMap<String, ArrayList<HashMap<String, String>>>()
    ctx.add("foo", items)
    let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx.serialize())
    @Assert(actual, "baz") }

    @TestCase
    func testListIndexOutOfBoundsSection(): Unit { let first = HashMap<String, String>()
    first.add("bar", "baz")
    let second = HashMap<String, String>()
    second.add("bar", "bif")
    let items = ArrayList<HashMap<String, String>>()
    items.add(first)
    items.add(second)
    let ctx = HashMap<String, ArrayList<HashMap<String, String>>>()
    ctx.add("foo", items)
    let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx.serialize())
    @Assert(actual, "") }

    @TestCase
    func testListItemSection(): Unit { let first = HashMap<String, String>()
    first.add("bar", "baz")
    let second = HashMap<String, String>()
    second.add("bar", "bif")
    let items = ArrayList<HashMap<String, String>>()
    items.add(first)
    items.add(second)
    let ctx = HashMap<String, ArrayList<HashMap<String, String>>>()
    ctx.add("foo", items)
    let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx.serialize())
    @Assert(actual, "baz") }

    @TestCase
    func testMapEntriesSection(): Unit { let data = HashMap<String, String>()
    data["k1"] = "v1"
    data["k2"] = "v2"
    let ctx = HashMap<String, HashMap<String, String>>()
    ctx["map"] = data
    let actual = Mustache.compiler().escapeHTML(false).compile("{{#map.entrySet}}{{.}}{{/map.entrySet}}").execute(ctx.serialize())
    func showWhitespace(text: String): String {
        return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    @Assert(showWhitespace(actual), showWhitespace("k1=v1k2=v2")) }

    @TestCase
    func testArraySection(): Unit { let first = HashMap<String, String>()
    first.add("bar", "baz")
    let second = HashMap<String, String>()
    second.add("bar", "bif")
    let ctx = HashMap<String, Array<HashMap<String, String>>>()
    ctx.add("foo", [first, second])
    let actual = Mustache.compiler().compile("{{#foo}}{{bar}}{{/foo}}").execute(ctx.serialize())
    @Assert(actual, "bazbif") }

    @TestCase
    func testArrayIndexSection(): Unit { let first = HashMap<String, String>()
    first["bar"] = "baz"
    let second = HashMap<String, String>()
    second["bar"] = "bif"
    let ctx = HashMap<String, Array<HashMap<String, String>>>()
    ctx["foo"] = [first, second]
    let actual = Mustache.compiler().compile("{{#foo.0}}{{bar}}{{/foo.0}}").execute(ctx.serialize())
    func showWhitespace(text: String): String {
        return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    @Assert(showWhitespace(actual), showWhitespace("baz")) }

    @TestCase
    func testArrayIndexOutOfBoundsSection(): Unit { let first = HashMap<String, String>()
    first["bar"] = "baz"
    let second = HashMap<String, String>()
    second["bar"] = "bif"
    let ctx = HashMap<String, Array<HashMap<String, String>>>()
    ctx["foo"] = [first, second]
    let actual = Mustache.compiler().compile("{{#foo.2}}{{bar}}{{/foo.2}}").execute(ctx.serialize())
    func showWhitespace(text: String): String {
        return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    @Assert(showWhitespace(actual), showWhitespace("")) }

    @TestCase
    func testArrayItemSection(): Unit { let first = HashMap<String, String>()
    first["bar"] = "baz"
    let second = HashMap<String, String>()
    second["bar"] = "bif"
    let ctx = HashMap<String, Array<HashMap<String, String>>>()
    ctx["foo"] = [first, second]
    let actual = Mustache.compiler().compile("{{foo.0.bar}}").execute(ctx.serialize())
    func showWhitespace(text: String): String {
        return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
    }
    @Assert(showWhitespace(actual), showWhitespace("baz")) }

    // [ISOLATED C001_T042]: blocked or deferred

    // [ISOLATED C001_T043]: blocked or deferred

    // [ISOLATED C001_T044]: blocked or deferred

    // [ISOLATED C001_T045]: blocked or deferred

    // [ISOLATED C001_T046]: blocked or deferred

    // [ISOLATED C001_T047]: blocked or deferred

    // [ISOLATED C001_T048]: blocked or deferred

    // [ISOLATED C001_T049]: blocked or deferred

    // [ISOLATED C001_T050]: blocked or deferred

    // [ISOLATED C001_T051]: blocked or deferred

    // [ISOLATED C001_T052]: blocked or deferred

    // [ISOLATED C001_T053]: blocked or deferred

    // [ISOLATED C001_T054]: blocked or deferred

    // [ISOLATED C001_T055]: blocked or deferred

    // [ISOLATED C001_T056]: blocked or deferred

    // [ISOLATED C001_T057]: blocked or deferred

    // [ISOLATED C001_T058]: blocked or deferred

    // [ISOLATED C001_T059]: blocked or deferred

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

    // [ISOLATED C001_T074]: blocked or deferred

    @TestCase
    func testUnescapeHTML(): Unit {
        func context(): DataModel {
            return HashMap<String, String>([("a", "<b>")]).serialize()
        }
        @Assert(Mustache.compiler().escapeHTML(true).compile("{{&a}}").execute(context()), "<b>")
        @Assert(Mustache.compiler().escapeHTML(true).compile("{{{a}}}").execute(context()), "<b>")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{&a}}").execute(context()), "<b>")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{{a}}}").execute(context()), "<b>")
    }

    @TestCase
    func testDanglingTag(): Unit {
        func checkDangling(template: String): Unit {
            let ctx = HashMap<String, String>([("a", "<b>")]).serialize()
            let actual = Mustache.compiler().compile(template).execute(ctx)
            @Assert(actual, template)
        }
        checkDangling("foo{")
        checkDangling("foo{{")
        checkDangling("foo{{a")
        checkDangling("foo{{a}")
    }

    @TestCase
    func testStrayTagCharacters(): Unit {
        func checkStray(expected: String, template: String, value: String): Unit {
            let ctx = HashMap<String, String>([("a", value)]).serialize()
            let actual = Mustache.compiler().compile(template).execute(ctx)
            @Assert(actual, expected)
        }
        checkStray("funny [b] business {{", "funny {{a}} business {{", "[b]")
        checkStray("funny <b> business {{", "funny {{{a}}} business {{", "<b>")
        checkStray("{{ funny [b] business", "{{ funny {{a}} business", "[b]")
        checkStray("{{ funny <b> business", "{{ funny {{{a}}} business", "<b>")
        checkStray("funny [b] business }}", "funny {{a}} business }}", "[b]")
        checkStray("funny <b> business }}", "funny {{{a}}} business }}", "<b>")
        checkStray("}} funny [b] business", "}} funny {{a}} business", "[b]")
        checkStray("}} funny <b> business", "}} funny {{{a}}} business", "<b>")
    }

    @TestCase
    func testInvalidUnescapeHTML(): Unit {
        @AssertThrows[MustacheParseException](Mustache.compiler().escapeHTML(true).compile("{{{a}}").execute(HashMap<String, String>([("a", "<b>")]).serialize()))
    }

    @TestCase
    func testEscapeHTML(): Unit {
        func context(value: String): DataModel {
            return HashMap<String, String>([("a", value)]).serialize()
        }
        @Assert(Mustache.compiler().compile("{{a}}").execute(context("<b>")), "&lt;b&gt;")
        @Assert(Mustache.compiler().escapeHTML(false).compile("{{a}}").execute(context("<b>")), "<b>")
        @Assert(Mustache.compiler().compile("{{a}}").execute(context("`=")), "&#x60;&#x3D;")
    }

    @TestCase
    func testUserDefinedEscaping(): Unit {
        let escaper: Escaper = Escapers.simple([["[", ":BEGIN:"], ["]", ":END:"]])
        let actual = Mustache.compiler().withEscaper(escaper).compile("{{a}}").execute(HashMap<String, String>([("a", "[b]")]).serialize())
        @Assert(actual, ":BEGIN:b:END:")
    }

    @TestCase
    func testPartialDelimiterMatch(): Unit {
        let empty = HashMap<String, String>().serialize()
        @Assert(Mustache.compiler().compile("{bob}").execute(empty), "{bob}")
        @Assert(Mustache.compiler().compile("{{bob}bob}}").execute(HashMap<String, String>([("bob}bob", "bar")]).serialize()), "bar")
    }

    @TestCase
    func testTopLevelThis(): Unit {
        @Assert(Mustache.compiler().compile("{{this}}").execute("bar".serialize()), "bar")
        @Assert(Mustache.compiler().compile("{{.}}").execute("bar".serialize()), "bar")
    }

    @TestCase
    func testNestedThis(): Unit {
        func context(): DataModel {
            return HashMap<String, Array<String>>([("things", ["bar", "baz", "bif"])]).serialize()
        }
        @Assert(Mustache.compiler().compile("{{#things}}{{this}}{{/things}}").execute(context()), "barbazbif")
        @Assert(Mustache.compiler().compile("{{#things}}{{.}}{{/things}}").execute(context()), "barbazbif")
    }

    // [ISOLATED C001_T084]: blocked or deferred

    @TestCase
    func testNewlineSkipping(): Unit {
        let sep = "\n"
        func showWhitespace(text: String): String {
            return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        func checkItems(expected: String, template: String, items: Array<String>): Unit {
            let ctx = HashMap<String, Array<String>>([("items", items)]).serialize()
            let actual = Mustache.compiler().compile(template).execute(ctx)
            @Assert(showWhitespace(actual), showWhitespace(expected))
        }
        let tmpl = "list:" + sep + "{{#items}}" + sep + "{{this}}" + sep + "{{/items}}" + sep + "{{^items}}" + sep + "no items" + sep + "{{/items}}" + sep + "endlist"
        checkItems("list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist", tmpl, ["one", "two", "three"])
        checkItems("list:" + sep + "no items" + sep + "endlist", tmpl, [])
        let htmlTmpl = "<ul>" + sep + "  {{#items}}  " + sep + "  <li>{{this}}</li>" + sep + "  {{/items}}  " + sep + "  {{^items}}" + sep + "  <li>no items</li>" + sep + "  {{/items}}" + sep + "</ul>"
        checkItems("<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>", htmlTmpl, ["one", "two", "three"])
        checkItems("<ul>" + sep + "  <li>no items</li>" + sep + "</ul>", htmlTmpl, [])
    }

    @TestCase
    func testNewlineSkippingCRLF(): Unit {
        let sep = "\r\n"
        func showWhitespace(text: String): String {
            return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        func checkItems(expected: String, template: String, items: Array<String>): Unit {
            let ctx = HashMap<String, Array<String>>([("items", items)]).serialize()
            let actual = Mustache.compiler().compile(template).execute(ctx)
            @Assert(showWhitespace(actual), showWhitespace(expected))
        }
        let tmpl = "list:" + sep + "{{#items}}" + sep + "{{this}}" + sep + "{{/items}}" + sep + "{{^items}}" + sep + "no items" + sep + "{{/items}}" + sep + "endlist"
        checkItems("list:" + sep + "one" + sep + "two" + sep + "three" + sep + "endlist", tmpl, ["one", "two", "three"])
        checkItems("list:" + sep + "no items" + sep + "endlist", tmpl, [])
        let htmlTmpl = "<ul>" + sep + "  {{#items}}  " + sep + "  <li>{{this}}</li>" + sep + "  {{/items}}  " + sep + "  {{^items}}" + sep + "  <li>no items</li>" + sep + "  {{/items}}" + sep + "</ul>"
        checkItems("<ul>" + sep + "  <li>one</li>" + sep + "  <li>two</li>" + sep + "  <li>three</li>" + sep + "</ul>", htmlTmpl, ["one", "two", "three"])
        checkItems("<ul>" + sep + "  <li>no items</li>" + sep + "</ul>", htmlTmpl, [])
    }

    // [ISOLATED C001_T087]: blocked or deferred

    // [ISOLATED C001_T088]: blocked or deferred

    @TestCase
    func testTrimBlank(): Unit {
        let str = StringSegment("  \r\n  ", 3, 4, false)
        func showWhitespace(text: String): String {
            return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        @Assert(showWhitespace(str.trimLeadBlank().toString()), showWhitespace("Text(  )-1/0"))
        @Assert(showWhitespace(str.trimTrailBlank().toString()), showWhitespace("Text(  \\r\\n)3/-1"))
    }

    // [ISOLATED C001_T090]: blocked or deferred

    // [ISOLATED C001_T091]: blocked or deferred

    // [ISOLATED C001_T092]: blocked or deferred

    // [ISOLATED C001_T093]: blocked or deferred

    // [ISOLATED C001_T094]: blocked or deferred

    // [ISOLATED C001_T095]: blocked or deferred

    // [ISOLATED C001_T096]: blocked or deferred

    // [ISOLATED C001_T097]: blocked or deferred

    // [ISOLATED C001_T098]: blocked or deferred

    // [ISOLATED C001_T099]: blocked or deferred

    // [ISOLATED C001_T100]: blocked or deferred

    // [ISOLATED C001_T101]: blocked or deferred

    // [ISOLATED C001_T102]: blocked or deferred

    // [ISOLATED C001_T103]: blocked or deferred

    // [ISOLATED C001_T104]: blocked or deferred

    // [ISOLATED C001_T105]: blocked or deferred

    // [ISOLATED C001_T106]: blocked or deferred

    // [ISOLATED C001_T107]: blocked or deferred

    // [ISOLATED C001_T108]: blocked or deferred

    // [ISOLATED C001_T109]: blocked or deferred

    // [ISOLATED C001_T110]: blocked or deferred

    // [ISOLATED C001_T111]: blocked or deferred

    // [ISOLATED C001_T112]: blocked or deferred

    // [ISOLATED C001_T113]: blocked or deferred

    // [ISOLATED C001_T114]: blocked or deferred

    // [ISOLATED C001_T115]: blocked or deferred

    // [ISOLATED C001_T116]: blocked or deferred

    @TestCase
    func testInvalidTripleMustache(): Unit {
        return text.replace("\r\n", "␍").replace("\t", "⇥").replace("\n", "↵\n").replace("␍", "␍\n")
        }
        try {
            Mustache.compiler().compile("{{{foo}}")
            @Fail("Expected MustacheParseException")
        } catch (e: MustacheParseException) {
            @Assert(showWhitespace(e.message), showWhitespace("Invalid triple-mustache tag: {{{foo}} @ line 1"))
        }
        try {
            Mustache.compiler().compile("{{{foo}}]")
            @Fail("Expected MustacheParseException")
        } catch (e: MustacheParseException) {
            @Assert(showWhitespace(e.message), showWhitespace("Invalid triple-mustache tag: {{{foo}}] @ line 1"))
    }

    // [ISOLATED C001_T118]: blocked or deferred

    // [ISOLATED C001_T119]: blocked or deferred

    // [ISOLATED C001_T120]: blocked or deferred

    // [ISOLATED C001_T121]: blocked or deferred

    // [ISOLATED C001_T122]: blocked or deferred

    // [ISOLATED C001_T123]: blocked or deferred

    // [ISOLATED C001_T124]: blocked or deferred

    // [ISOLATED C001_T125]: blocked or deferred

    @TestCase
    func testNonStandardDefaultDelims(): Unit {
        let ctx = HashMap<String, String>()
        ctx.add("foo", "bar")
        let actual = Mustache.compiler().withDelims("<% %>").compile("<%foo%>").execute(ctx.serialize())
        @Assert(actual, "bar")
    }
}
