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

## 目标包名与输出文件名
- target_package: `cjmustache`
- target_file: `ThreadSafetyTest_test.cj`
- slot_prefix: `C002_`（本文件全部 slot_id 从此前缀开始）
- source_members_file: `02-java-skeleton/members.json`

## 目标仓颉业务公开签名（C03）
- [constructor] cjmustache.Mustache.Mustache: Mustache()
- [constructor] cjmustache.Template.Template: Template(_segs: Array Segment, _compiler: Compiler)
- [method] cjmustache.Compiler.compile: compile(source: InputStream): Template
- [method] cjmustache.Compiler.compile: compile(template: String): Template
- [method] cjmustache.Compiler.withLoader: withLoader(_loader: TemplateLoader): Compiler
- [method] cjmustache.Mustache.compile: compile(source: InputStream, compiler: Compiler): Template
- [method] cjmustache.Mustache.compiler: compiler()
- [method] cjmustache.Template.execute: execute(context: DataModel): String
- [method] cjmustache.Template.execute: execute(context: DataModel, out: OutputStream): Unit
- [method] cjmustache.Template.execute: execute(context: DataModel, parentContext: DataModel, out: OutputStream)
- [method] cjmustache.Template.execute: execute(out: OutputStream, context: DataModel): Unit
- [method] cjmustache.TemplateLoader.getTemplate: getTemplate(name: String): InputStream
- [class] cjmustache.Compiler: class Compiler
- [class] cjmustache.Mustache: class Mustache
- [class] cjmustache.RuntimeException: class RuntimeException
- [class] cjmustache.Template: class Template
- [constructor] cjmustache.Compiler.init: init(_standardsMode: Bool, _strictSections: Bool, _nullValue: ? String, _missingIsNull: Bool, _emptyStringIsFalse: Bool, _zeroIsFalse: Bool, _formatter: Formatter, _escaper: Escaper, _loader: TemplateLoader, _collector: Collector, _delims: Delims)
- [constructor] cjmustache.RuntimeException.init: init(e: Exception)
- [interface] cjmustache.TemplateLoader: interface TemplateLoader
- [method] cjmustache.AbstractPartialSegment.execute: execute(_: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.AbstractPartialSegment.getTemplate: getTemplate(): Template
- [method] cjmustache.BlockSegment.execute: execute(tmpl: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.Compiler.computerNullValue: computerNullValue(name: String): DataModel
- [method] cjmustache.Compiler.defaultValue: defaultValue(_defaultValue: String): Compiler
- [method] cjmustache.Compiler.emptyStringIsFalse: emptyStringIsFalse(_emptyStringIsFalse: Bool): Compiler
- [method] cjmustache.Compiler.escapeHTML: escapeHTML(escapeHTML: Bool): Compiler
- [method] cjmustache.Compiler.isEmptyCharSequence: isEmptyCharSequence(value: DataModel): Bool
- [method] cjmustache.Compiler.isFalsey: isFalsey(value: DataModel): Bool
- [method] cjmustache.Compiler.loadTemplate: loadTemplate(name: String): Template
- [method] cjmustache.Compiler.nullValue: nullValue(_nullValue: String): Compiler
- [method] cjmustache.Compiler.standardsMode: standardsMode(_standardsMode: Bool): Compiler
- [method] cjmustache.Compiler.strictSections: strictSections(_strictSections: Bool): Compiler
- [method] cjmustache.Compiler.withCollector: withCollector(_collector: Collector): Compiler
- [method] cjmustache.Compiler.withDelims: withDelims(_delims: String): Compiler
- [method] cjmustache.Compiler.withEscaper: withEscaper(_escaper: Escaper): Compiler
- [method] cjmustache.Compiler.withFormatter: withFormatter(_formatter: Formatter): Compiler
- [method] cjmustache.Compiler.zeroIsFalse: zeroIsFalse(_zeroIsFalse: Bool): Compiler
- [method] cjmustache.DefenseTemplateLoader.getTemplate: getTemplate(_: String): InputStream
- [method] cjmustache.FauxSegment.execute: execute(_: Template, _: Context, _: OutputStream): Unit
- [method] cjmustache.Fragment.execute: execute(): String
- [method] cjmustache.Fragment.execute: execute(context: DataModel): String
- [method] cjmustache.Fragment.execute: execute(context: DataModel, out: OutputStream): Unit
- [method] cjmustache.Fragment.execute: execute(out: OutputStream): Unit
- [method] cjmustache.InvertedSegment.execute: execute(tmpl: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.IterVariableFetcher.get: get(ctx: DataModel, name: String): DataModel
- [method] cjmustache.Key.equals: equals(other: Key): Bool
- [method] cjmustache.ListVariableFetcher.get: get(ctx: DataModel, name: String): DataModel
- [method] cjmustache.MapVariableFetcher.get: get(ctx: DataModel, name: String): DataModel
- [method] cjmustache.Mustache.allowsWhitespace: allowsWhitespace(typeRune: Rune): Bool
- [method] cjmustache.Mustache.indentSegs: indentSegs(_segs: Array Segment, indent: String, _first: Bool, _last: Bool): Array Segment
- [method] cjmustache.Mustache.replaceBlockSegs: replaceBlockSegs(_segs: Array Segment, blocks: HashMap String BlockSegment): Array Segment
- [method] cjmustache.Mustache.restoreStartTag: restoreStartTag(text: StringBuilder, starts: Delims): Unit
- [method] cjmustache.Mustache.trim: trim(segs: Array Segment, top: Bool): Array Segment
- [method] cjmustache.NoneVariableFetcher.get: get(_: DataModel, _: String): DataModel
- [method] cjmustache.RuntimeException.getClassName: getClassName(): String
- [method] cjmustache.SectionSegment.execute: execute(tmpl: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.Segment.execute: execute(tpml: Template, ctx: Context, out: OutputStream): Unit
- [method] cjmustache.StringSegment.execute: execute(_: Template, _: Context, out: OutputStream): Unit
- [method] cjmustache.Template.checkForMissing: checkForMissing(name: String, line: Int64, missingIsNull: Bool, value: DataModel): DataModel
- [method] cjmustache.Template.createFragment: createFragment(segs: Array Segment, currentCtx: Context): Fragment
- [method] cjmustache.Template.executeSegs: executeSegs(ctx: Context, out: OutputStream): Unit
- [method] cjmustache.Template.getCompoundValue: getCompoundValue(ctx: Context, name: String, line: Int64, missingIsNull: Bool): DataModel
- [method] cjmustache.Template.getSectionValue: getSectionValue(ctx: Context, name: String, line: Int64): DataModel
- [method] cjmustache.Template.getValue: getValue(ctx: Context, name: String, line: Int64, missingIsNull: Bool): DataModel
- [method] cjmustache.Template.getValueIn: getValueIn(data: DataModel, name: String, line: Int64): DataModel
- [method] cjmustache.Template.getValueOrDefault: getValueOrDefault(ctx: Context, name: String, line: Int64): DataModel
- [method] cjmustache.Template.indent: indent(indent: String): Template
- [method] cjmustache.Template.isThisName: isThisName(name: String): Bool
- [method] cjmustache.Template.replaceBlocks: replaceBlocks(blocks: HashMap String BlockSegment): Template
- [method] cjmustache.Template.visit: visit(visitor: Visitor): Unit
- [method] cjmustache.TemplateFragment.execute: execute(context: DataModel, out: OutputStream): Unit
- [method] cjmustache.TemplateFragment.execute: execute(ctx: Context, out: OutputStream): Unit
- [method] cjmustache.TemplateFragment.execute: execute(out: OutputStream): Unit
- [method] cjmustache.VariableFetcher.get: get(ctx: DataModel, name: String): DataModel
- [method] cjmustache.VariableSegment.execute: execute(tmpl: Template, ctx: Context, out: OutputStream): Unit

## 本文件源成员清单（必须全部出现在 member_mapping 中）
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest#field:templateA` | kind=field | role=field | has_body=False | has_init=True
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest#field:templateB` | kind=field | role=field | has_body=False | has_init=True
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest$CountingLoader#field:counter` | kind=field | role=field | has_body=False | has_init=True
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest$CountingLoader#getTemplate(String)` | kind=method | role=helper | has_body=True | has_init=False
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest$CountingLoader#counter()` | kind=method | role=helper | has_body=True | has_init=False
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest#testTemplateLoading()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest#templateLoadingIsThreadSafe(int)` | kind=method | role=helper | has_body=True | has_init=False
- `src/test/java/com/samskivert/mustache/ThreadSafetyTest.java::com.samskivert.mustache.ThreadSafetyTest#testPartialThreadSafe()` | kind=method | role=test | has_body=True | has_init=False

## Java 测试骨架源码（src/test/java/com/samskivert/mustache/ThreadSafetyTest.java）
```java
//
// JMustache - A Java implementation of the Mustache templating language
// http://github.com/samskivert/jmustache/blob/master/LICENSE

package com.samskivert.mustache;

import java.io.IOException;
import java.io.Reader;
import java.io.StringReader;
import java.util.HashMap;
import java.util.LinkedList;
import java.util.List;
import java.util.Map;

import java.util.concurrent.ConcurrentLinkedDeque;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import com.samskivert.mustache.Mustache;
import com.samskivert.mustache.Template;

import org.junit.Test;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.junit.Assert.fail;

public class ThreadSafetyTest {

    private static final String templateA = "Template A content\n{{> templateB}}";
    private static final String templateB = "Template B content";

    private static class CountingLoader implements Mustache.TemplateLoader {
        private final AtomicInteger counter = new AtomicInteger(0);

        @Override public Reader getTemplate (String name) throws Exception {
            throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
        }

        public int counter () {
            throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
        }
    }

    @Test
    public void testTemplateLoading () throws InterruptedException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    void templateLoadingIsThreadSafe (int nThreads) throws InterruptedException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testPartialThreadSafe () throws Exception {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }
}
```
