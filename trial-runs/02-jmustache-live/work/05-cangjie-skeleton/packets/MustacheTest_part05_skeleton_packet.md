## 分片硬约束 · MustacheTest Part 5/6
本片是增量，只输出同名 @Test 类外壳及本片成员，不复写基座的字段、辅助函数或其他顶层声明。
member_mapping 必须且只能包含列表中每个精确 source_member_id 一次。有槽位的成员使用本行预分配的完整 slot_id，开始和结束注释逐字使用同一完整编号。普通 Java @Test 方法对应独立 @TestCase；这里只生成声明与占位，方法体由后续阶段填写。只有确定目标缺少必要能力时才标 blocked，原因写进 adaptation，slot_id 填 null。不可因为索引摘录没有显示某个接口而推断它不存在。可将改写所需的测试夹具延后在测试中实现；只凭源码材料生成结果。
- package: `cjmustache`
- target_file: `MustacheTest_test.cj`
- 类外壳: `@Test class MustacheTest { ... }`
- 预分配区间: `C001_T101` 至 `C001_T125`
- source_members_file: `02-java-skeleton/members.json`

# 角色：Java → 仓颉（Cangjie 1.2.0）测试骨架与成员映射生成器

你是无状态骨架转换子智能体。所需材料均已在输入文本中给出，**严禁调用工具扫描其他目录或执行终端命令**，直接输出符合 Schema 的 JSON。

## 硬约束（兼容 `check_skeleton.py` 硬校验）
1. 顶部 `package` 必须严格使用给定的 `target_package`；默认导入 `std.unittest.*` 与 `std.unittest.testmacro.*`。
2. 测试类使用 `@Test` 标注，普通测试方法使用 `@TestCase` 标注。
3. 每个需要后续填充逻辑的成员（`status = "mapped"`）必须分配全局唯一 `slot_id`（格式 `T001`, `T002`...），并在仓颉骨架对应位置写入成对标记与非空占位：
   - 方法体（`fill_slot = "body"`）：`{ /* FRAGMENT_BEGIN:T001 */ @Fail("SKELETON_PLACEHOLDER") /* FRAGMENT_END:T001 */ }`
   - 字段初值（`fill_slot = "initializer"`）：`= /* FRAGMENT_BEGIN:T001 */ ... /* FRAGMENT_END:T001 */`
4. `member_mapping` 中每个映射项的 `target_signature` 必须与 `cangjie_skeleton` 中的声明 token 逐字完全一致（不含注解与方法体 `{`），`target_member` 为声明名（构造器填 `"init"`）。
5. 源成员清单中的每个成员都必须出现在 `member_mapping` 中；若目标仓颉业务公开签名（C03）明确缺少该测试依赖的核心接口，或依赖 JVM 专有反射/机制无法迁移，将该成员 `status` 设为 `"blocked"`（`target_file` 等填 `null`），并在 `adaptation` 中写明具体缺失原因。

## 本片独占的源成员与执行入口
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testNotLast()` | test | slot_id=`C001_T101` | @Test public void testNotLast () | execution selector=`com.samskivert.mustache.MustacheTest#testNotLast()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testIndex()` | test | slot_id=`C001_T102` | @Test public void testIndex () | execution selector=`com.samskivert.mustache.MustacheTest#testIndex()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testNestedIndex()` | test | slot_id=`C001_T103` | @Test public void testNestedIndex () | execution selector=`com.samskivert.mustache.MustacheTest#testNestedIndex()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLineReporting()` | test | slot_id=`C001_T104` | @Test public void testLineReporting () | execution selector=`com.samskivert.mustache.MustacheTest#testLineReporting()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testStandardsModeWithNullValuesInLoop()` | test | slot_id=`C001_T105` | @Test public void testStandardsModeWithNullValuesInLoop () | execution selector=`com.samskivert.mustache.MustacheTest#testStandardsModeWithNullValuesInLoop()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testStandardsModeWithNullValuesInInverseLoop()` | test | slot_id=`C001_T106` | @Test public void testStandardsModeWithNullValuesInInverseLoop () | execution selector=`com.samskivert.mustache.MustacheTest#testStandardsModeWithNullValuesInInverseLoop()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testStandardsModeWithDotValue()` | test | slot_id=`C001_T107` | @Test public void testStandardsModeWithDotValue () | execution selector=`com.samskivert.mustache.MustacheTest#testStandardsModeWithDotValue()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testStandardsModeWithNoParentContextSearching()` | test | slot_id=`C001_T108` | @Test public void testStandardsModeWithNoParentContextSearching () | execution selector=`com.samskivert.mustache.MustacheTest#testStandardsModeWithNoParentContextSearching()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValue()` | test | slot_id=`C001_T109` | @Test public void testMissingValue () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValue()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithDefault()` | test | slot_id=`C001_T110` | @Test public void testMissingValueWithDefault () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithDefault()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithDefaultNonEmptyString()` | test | slot_id=`C001_T111` | @Test public void testMissingValueWithDefaultNonEmptyString () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithDefaultNonEmptyString()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithDefaultSubstitution()` | test | slot_id=`C001_T112` | @Test public void testMissingValueWithDefaultSubstitution () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithDefaultSubstitution()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithDefaultSubstitution2()` | test | slot_id=`C001_T113` | @Test public void testMissingValueWithDefaultSubstitution2 () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithDefaultSubstitution2()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithDefaultSubstitution3()` | test | slot_id=`C001_T114` | @Test public void testMissingValueWithDefaultSubstitution3 () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithDefaultSubstitution3()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testNullValueGetsDefault()` | test | slot_id=`C001_T115` | @Test public void testNullValueGetsDefault () | execution selector=`com.samskivert.mustache.MustacheTest#testNullValueGetsDefault()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testMissingValueWithNullDefault()` | test | slot_id=`C001_T116` | @Test public void testMissingValueWithNullDefault () | execution selector=`com.samskivert.mustache.MustacheTest#testMissingValueWithNullDefault()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testInvalidTripleMustache()` | test | slot_id=`C001_T117` | @Test public void testInvalidTripleMustache () | execution selector=`com.samskivert.mustache.MustacheTest#testInvalidTripleMustache()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testNullValueGetsNullDefault()` | test | slot_id=`C001_T118` | @Test public void testNullValueGetsNullDefault () | execution selector=`com.samskivert.mustache.MustacheTest#testNullValueGetsNullDefault()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testCompilingDoesntChangeCompilersDelimiters()` | test | slot_id=`C001_T119` | @Test public void testCompilingDoesntChangeCompilersDelimiters() | execution selector=`com.samskivert.mustache.MustacheTest#testCompilingDoesntChangeCompilersDelimiters()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLambda1()` | test | slot_id=`C001_T120` | @Test public void testLambda1 () | execution selector=`com.samskivert.mustache.MustacheTest#testLambda1()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLambda2()` | test | slot_id=`C001_T121` | @Test public void testLambda2 () | execution selector=`com.samskivert.mustache.MustacheTest#testLambda2()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testInvertibleLambda()` | test | slot_id=`C001_T122` | @Test public void testInvertibleLambda () | execution selector=`com.samskivert.mustache.MustacheTest#testInvertibleLambda()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLambdaWithContext()` | test | slot_id=`C001_T123` | @Test public void testLambdaWithContext () | execution selector=`com.samskivert.mustache.MustacheTest#testLambdaWithContext()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLambdaDecompile()` | test | slot_id=`C001_T124` | @Test public void testLambdaDecompile () | execution selector=`com.samskivert.mustache.MustacheTest#testLambdaDecompile()`
- `src/test/java/com/samskivert/mustache/SharedTests.java::com.samskivert.mustache.SharedTests#testLambdaFragExecTemplate()` | test | slot_id=`C001_T125` | @Test public void testLambdaFragExecTemplate () | execution selector=`com.samskivert.mustache.MustacheTest#testLambdaFragExecTemplate()`

## 目标公开签名
- [constructor] cjmustache.Context.Context: Context(data: DataModel, parent: ? Context, index: Int64, onFirst: Bool, onLast: Bool)
- [constructor] cjmustache.DefaultCollector.DefaultCollector: DefaultCollector(_allowAccessCoercion!: Bool)
- [constructor] cjmustache.Key.Key: Key(dm: DataModel, name: String)
- [constructor] cjmustache.Mustache.Mustache: Mustache()
- [constructor] cjmustache.StringSegment.StringSegment: StringSegment(_text: String, _leadBlank: Int64, _trailBlank: Int64, _first: Bool)
- [constructor] cjmustache.Template.Template: Template(_segs: Array Segment, _compiler: Compiler)
- [method] cjmustache.Compiler.compile: compile(source: InputStream): Template
- [method] cjmustache.Compiler.compile: compile(template: String): Template
- [method] cjmustache.Compiler.defaultValue: defaultValue(_defaultValue: String): Compiler
- [method] cjmustache.Compiler.emptyStringIsFalse: emptyStringIsFalse(_emptyStringIsFalse: Bool): Compiler
- [method] cjmustache.Compiler.escapeHTML: escapeHTML(escapeHTML: Bool): Compiler
- [method] cjmustache.Compiler.nullValue: nullValue(_nullValue: String): Compiler
- [method] cjmustache.Compiler.standardsMode: standardsMode(_standardsMode: Bool): Compiler
- [method] cjmustache.Compiler.strictSections: strictSections(_strictSections: Bool): Compiler
- [method] cjmustache.Compiler.withCollector: withCollector(_collector: Collector): Compiler
- [method] cjmustache.Compiler.withDelims: withDelims(_delims: String): Compiler
- [method] cjmustache.Compiler.withEscaper: withEscaper(_escaper: Escaper): Compiler
- [method] cjmustache.Compiler.withFormatter: withFormatter(_formatter: Formatter): Compiler
- [method] cjmustache.Compiler.withLoader: withLoader(_loader: TemplateLoader): Compiler
- [method] cjmustache.Compiler.zeroIsFalse: zeroIsFalse(_zeroIsFalse: Bool): Compiler
- [method] cjmustache.Escaper.escape: escape(raw: String): String
- [method] cjmustache.Escaper.escape: escape(stringBuilder: ? StringBuilder, out: ? OutputStream, raw: String): Unit
- [method] cjmustache.Escaper.toString: toString(): String
- [method] cjmustache.Escapers.simple: simple(repls: Array Array String): Escaper
- [method] cjmustache.Formatter.format: format(value: DataModel): String
- [method] cjmustache.Fragment.context: context(): DataModel
- [method] cjmustache.Fragment.context: context(n: Int64): DataModel
- [method] cjmustache.Fragment.execute: execute(): String
- [method] cjmustache.Fragment.execute: execute(context: DataModel): String
- [method] cjmustache.Fragment.execute: execute(context: DataModel, out: OutputStream): Unit
- [method] cjmustache.Fragment.execute: execute(out: OutputStream): Unit
- [method] cjmustache.Fragment.executeTemplate: executeTemplate(tmpl: Template, out: OutputStream): Unit
- [method] cjmustache.Key.equals: equals(other: Key): Bool
- [method] cjmustache.Key.toString: toString(): String
- [method] cjmustache.Mustache.compile: compile(source: InputStream, compiler: Compiler): Template
- [method] cjmustache.Mustache.compiler: compiler()
- [method] cjmustache.StringSegment.decompile: decompile(_: Delims, into: StringBuilder): Unit
- [method] cjmustache.StringSegment.execute: execute(_: Template, _: Context, out: OutputStream): Unit
- [method] cjmustache.StringSegment.toString: toString()
- [method] cjmustache.StringSegment.trimLeadBlank: trimLeadBlank(): StringSegment
- [method] cjmustache.StringSegment.trimTrailBlank: trimTrailBlank(): StringSegment
- [method] cjmustache.StringSegment.visit: visit(visitor: Visitor): Unit
- [method] cjmustache.Template.execute: execute(context: DataModel): String
- [method] cjmustache.Template.execute: execute(context: DataModel, out: OutputStream): Unit
- [method] cjmustache.Template.execute: execute(context: DataModel, parentContext: DataModel, out: OutputStream)
- [method] cjmustache.Template.execute: execute(out: OutputStream, context: DataModel): Unit
- [method] cjmustache.Template.visit: visit(visitor: Visitor): Unit
- [method] cjmustache.TemplateLoader.getTemplate: getTemplate(name: String): InputStream
- [class] cjmustache.Compiler: class Compiler
- [class] cjmustache.Context: class Context
- [class] cjmustache.DefaultCollector: class DefaultCollector
- [class] cjmustache.Escapers: class Escapers
- [class] cjmustache.Fragment: class Fragment
- [class] cjmustache.Key: class Key
- [class] cjmustache.Mustache: class Mustache
- [class] cjmustache.MustacheException: class MustacheException
- [class] cjmustache.MustacheParseException: class MustacheParseException
- [class] cjmustache.StringSegment: class StringSegment
- [class] cjmustache.Template: class Template
- [constructor] cjmustache.Compiler.init: init(_standardsMode: Bool, _strictSections: Bool, _nullValue: ? String, _missingIsNull: Bool, _emptyStringIsFalse: Bool, _zeroIsFalse: Bool, _formatter: Formatter, _escaper: Escaper, _loader: TemplateLoader, _collector: Collector, _delims: Delims)
- [constructor] cjmustache.MustacheException.init: init(cause: Exception)
- [constructor] cjmustache.MustacheException.init: init(message: String)
- [constructor] cjmustache.MustacheException.init: init(message: String, cause: Exception)
- [constructor] cjmustache.MustacheParseException.init: init(message: String)
- [constructor] cjmustache.MustacheParseException.init: init(message: String, lineNo: Int64)
- [constructor] cjmustache.StringSegment.init: init(text: String, first: Bool)
- [interface] cjmustache.Escaper: interface Escaper
- [interface] cjmustache.Formatter: interface Formatter
- [interface] cjmustache.TemplateLoader: interface TemplateLoader
- [method] cjmustache.AbstractPartialSegment.execute: execute(_: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.AbstractPartialSegment.getTemplate: getTemplate(): Template
- [method] cjmustache.BlockSegment.decompile: decompile(delims: Delims, into: StringBuilder): Unit
- [method] cjmustache.BlockSegment.execute: execute(tmpl: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.BlockSegment.toString: toString()
- [method] cjmustache.BlockSegment.visit: visit(visitor: Visitor): Unit
- [method] cjmustache.Compiler.computerNullValue: computerNullValue(name: String): DataModel
- [method] cjmustache.Compiler.isEmptyCharSequence: isEmptyCharSequence(value: DataModel): Bool
- [method] cjmustache.Compiler.isFalsey: isFalsey(value: DataModel): Bool
- [method] cjmustache.Compiler.loadTemplate: loadTemplate(name: String): Template
- [method] cjmustache.Context.next: next(data: DataModel): Context
