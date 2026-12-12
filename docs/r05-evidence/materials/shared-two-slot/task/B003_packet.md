# Batch Translation Packet: B003

## 1. 角色与硬约束（Batch 片段翻译）

你是无状态 Java → 仓颉（Cangjie 1.2.0）测试片段翻译子智能体。**严禁扫描其他目录或执行编译命令**，仅依据本包材料为第 5 节的每个 `slot_id` 生成译文并按 Schema 返回单个 JSON。

1. **语义保真红线**：完整保留原测试输入、调用顺序、全部断言条件、浮点误差及异常预期。**严禁删减断言、严禁写空方法体、严禁保留 `FRAGMENT_` 或 `SKELETON_PLACEHOLDER`**。
2. **代码边界**：`fill="body"` 时，`code` 仅填写方法体内部语句（**不要包含外层 `func xxx() { ... }` 声明**）；`fill="initializer"` 时，`code` 仅填写 `=` 右侧初始化表达式。
3. **仓颉 1.2.0 测试断言规范**：
   - 使用 `std.unittest.*` 与 `std.unittest.testmacro.*`；
   - 相等检查：`@Assert(actual, expected)` 或 `@Assert(a == b)`；布尔检查：`@Assert(cond)` / `@Assert(!cond)`；
   - 异常检查：`@AssertThrows[ExceptionType](expr)`，若需进一步检查异常消息，用 `try { ...; @Fail("expected exception") } catch (e: ExceptionType) { @Assert(...) }`；
   - 注意不要用仓颉保留字（如 `type`、`in`、`init`、`prop`、`mut`、`let`、`var`、`func`）作局部变量名。
4. **受控补查与受阻声明**：
   - 若现有 C03 签名和上下文缺少某个必需的辅助方法/常量定义，将该槽位 `status` 设为 `"need_context"`，`code` 填空串，在 `queries` 中填写待查符号名，**绝不瞎猜不存在的接口**；
   - 若确认目标业务库未提供对应功能或机制无法在仓颉表达，将 `status` 设为 `"blocked"`，在 `note` 中写清具体原因。
5. **导入申报**：本槽位额外用到的标准库或业务包写入 `imports` 数组（仅写路径如 `"std.collection.ArrayList"` 或 `"org::pkg.*"`，不含 `"import "` 前缀和分号）。

阅读方式：下方 JSON 保留槽位及来源映射；content 中的数字按顺序引用同包 T 段。共享段只读一次，但每个成员身份和 required 路径仍分别保留。原生文件保持不变。

<!-- JTCC_ENVELOPE_BEGIN -->
```json
{"format":"jtcc-readable-batch-v2","profile":"task","payload":{"schemaVersion":"jtcc-inline-batch-v1","batch_id":"B003","kind":"test","bindingContentId":"dfb56fd0024859ddbcaecb40f331ee18505d3bf122b76e906ac124d64564470a","target_file":"LevenshteinDistanceTest_216d9338a4_test.cj","targetSkeleton":{"text":42},"targetSkeletonSha256":"153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08","c03Signatures":["[method] leven4cj.leven: leven(firstString: String, secondString: String): Int64"],"c03ContentId":"e8070f9129bd842499dd14a1eba8fde9626791d52e71181d09dbc63713545f93","rules":[{"id":"SYNTAX-01","name":"变量、常量与常用字面量","target":"需要再赋值用 var；只绑定一次可用 let；类型写作 name: T。普通 final 不直接改成 const，编译期常量另行判断。"},{"id":"ASSERT-01","name":"标量断言、参数角色与快速失败","target":"基础整数/布尔/普通字符串采用 @Assert(expected, actual)，保留源参数角色；真假断言用 @Assert(condition) 或 @Assert(!condition)。有副作用时先按源顺序求 expected、actual，再比较临时值。"},{"id":"TYPE-03","name":"缺失值与 Option","target":"以 Option<T>（或 ?T）显式表达；None 为无值、Some(value) 为有值；通过 match 处理，再使用内部值。"},{"id":"ASSERT-05","name":"Option 表示下的空值断言","target":"源 null 已按 TYPE-03 对应 None 时，分别使用 @Assert(value.isNone()) / @Assert(value.isSome())；表达式先保存一次，不通过 getOrThrow 检查。"},{"id":"FUNC-02","name":"简单 Lambda 与延迟操作","target":"需要函数值时可写 {=> operation()}，函数类型为 () -> Unit；调用时 action()。异常宏接受表达式/代码块时按 ASSERT-03 处理。"}],"rulesSha256":"a95f01111020f81cedef9fd5d8e895de9d0ba9c99ad069c671c9c08dd61c4e16","fixedHelpers":[],"slots":[{"slot_id":"PROTO_0004","source_member_id":"src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString()","target_file":"LevenshteinDistanceTest_216d9338a4_test.cj","target_signature":"func method_3(): Unit","fill_slot":"body","fileId":"4338138b7e80aec982d7a8e330c025c8","skeletonHash":"153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08","required":[{"fragmentId":"Fc82fa8ab7cd8b5f6b9ae","path":"expanded/fragments/Fc82fa8ab7cd8b5f6b9ae/source.java","sha256":"33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9","blockId":"M1"},{"fragmentId":"Fc82fa8ab7cd8b5f6b9ae","path":"delta/fragments/Fc82fa8ab7cd8b5f6b9ae.delta.md","sha256":"92d490d13fd18e185d99d487bdc8677d2470cb7cbe640210f83a095ce6717111","blockId":"M2"},{"fragmentId":"Fc82fa8ab7cd8b5f6b9ae","path":"delta/details/Fc82fa8ab7cd8b5f6b9ae.required.md","sha256":"c66371138b64d1d7e02ce80eccedff0b908a64128197d04451067e332752b9c4","blockId":"M3"},{"fragmentId":"Fc82fa8ab7cd8b5f6b9ae","path":"delta/details/Fc82fa8ab7cd8b5f6b9ae-f018b175627033ae8f1954e5d0f9b7d1.java","sha256":"024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996","blockId":"M4"},{"fragmentId":"Fc82fa8ab7cd8b5f6b9ae","path":"delta/details/Fc82fa8ab7cd8b5f6b9ae-8b890c9628ff27dda589896b2a36776f.java","sha256":"a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961","blockId":"M5"}],"extraContext":[]},{"slot_id":"PROTO_0005","source_member_id":"src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt()","target_file":"LevenshteinDistanceTest_216d9338a4_test.cj","target_signature":"func method_4(): Unit","fill_slot":"body","fileId":"4338138b7e80aec982d7a8e330c025c8","skeletonHash":"153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08","required":[{"fragmentId":"F007f9911b9ebd018c7fb","path":"expanded/fragments/F007f9911b9ebd018c7fb/source.java","sha256":"c6a3f29ee780ecb7ce880691fc1d81b921f42b658dea7baeffc0fc5edbb1ae00","blockId":"M6"},{"fragmentId":"F007f9911b9ebd018c7fb","path":"delta/fragments/F007f9911b9ebd018c7fb.delta.md","sha256":"158e2ed59fac6144fa10e057a9b621b3b009fbfd31455331307395b11b97e41a","blockId":"M7"},{"fragmentId":"F007f9911b9ebd018c7fb","path":"delta/details/F007f9911b9ebd018c7fb.required.md","sha256":"7ccc9e1c9b2f70af8cb87462df3d3515992284e6079961b2a7eec53e7a542178","blockId":"M8"},{"fragmentId":"F007f9911b9ebd018c7fb","path":"delta/details/F007f9911b9ebd018c7fb-f018b175627033ae8f1954e5d0f9b7d1.java","sha256":"024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996","blockId":"M4"},{"fragmentId":"F007f9911b9ebd018c7fb","path":"delta/details/F007f9911b9ebd018c7fb-8b890c9628ff27dda589896b2a36776f.java","sha256":"a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961","blockId":"M5"}],"extraContext":[]}],"materials":[{"blockId":"M1","type":"source-fragment","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9","bytes":109,"content":[0]},{"blockId":"M2","type":"semantic-delta","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"92d490d13fd18e185d99d487bdc8677d2470cb7cbe640210f83a095ce6717111","bytes":3202,"content":[1,2,3,4,5,6,7,8,9,10,11,12,13,14,15]},{"blockId":"M3","type":"required-detail","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"c66371138b64d1d7e02ce80eccedff0b908a64128197d04451067e332752b9c4","bytes":3293,"content":[16,17,18,19,20,21,22,23,24,25,26,27]},{"blockId":"M4","type":"business-source-fallback","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996","bytes":5889,"content":[28]},{"blockId":"M5","type":"business-source-fallback","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961","bytes":1703,"content":[29]},{"blockId":"M6","type":"source-fragment","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"c6a3f29ee780ecb7ce880691fc1d81b921f42b658dea7baeffc0fc5edbb1ae00","bytes":109,"content":[30]},{"blockId":"M7","type":"semantic-delta","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"158e2ed59fac6144fa10e057a9b621b3b009fbfd31455331307395b11b97e41a","bytes":3205,"content":[31,2,3,32,5,33,7,34,9,10,11,12,13,35,15]},{"blockId":"M8","type":"required-detail","nativeContentId":"ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423","sha256":"7ccc9e1c9b2f70af8cb87462df3d3515992284e6079961b2a7eec53e7a542178","bytes":3296,"content":[36,17,37,19,38,21,22,39,24,40,26,41]}],"executionStatus":"NOT_EXECUTED","mappingOrigin":"PROTOCOL_FIXTURE"},"textBytes":[109,344,165,209,25,345,95,248,37,188,231,165,163,295,355,201,24,209,212,400,1754,145,145,1,158,45,156,44,5889,1703,109,347,25,95,37,355,24,215,1754,1,45,44,1208],"policyProjections":[{"blockId":"M2","fragmentIds":["Fc82fa8ab7cd8b5f6b9ae"],"rule":"THROWS_ONLY_IRRELEVANT_INTEGER_NULL"},{"blockId":"M7","fragmentIds":["F007f9911b9ebd018c7fb"],"rule":"THROWS_ONLY_IRRELEVANT_INTEGER_NULL"}]}
```
<!-- JTCC_ENVELOPE_END -->
<!-- JTCC_TEXT T0 -->
{
        assertThatIllegalArgumentException().isThrownBy(() -> UNLIMITED_DISTANCE.apply("a", null));
    }
<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T1 -->
# LevenshteinDistanceTest.java semantic delta

Read expanded/fragments/Fc82fa8ab7cd8b5f6b9ae/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).

Context: `public class LevenshteinDistanceTest {`

Member: `@Test
    public void testGetLevenshteinDistance_NullString()`

## Bound declarations


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T2 -->
`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T3 -->
`org.apache.commons.text.similarity.LevenshteinDistanceTest.UNLIMITED_DISTANCE -> org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T4 -->
## Comparison semantics


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T5 -->
Business application proofs permit captured static declaration relations only, never runtime equivalence. A source call must be reached in its body; deferred calls additionally require their original assertion trigger. Initialization, implicit conversions, dispatch and global effects remain unclosed; required source fallback stays mandatory.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T6 -->
AssertJ 3.25.3 direct trusted factory chains only: No custom comparator chains are supported.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T7 -->
Exception java.lang.IllegalArgumentException matches INSTANCE_OF_INCLUDING_SUBTYPES. Callable body remains DEFERRED; conditional trigger: IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE. User code may write or throw; NOT_EXECUTED.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T8 -->
## Conditional implementation facts


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T9 -->
Declared implementations only; overrides not excluded. Implicit equals applies to normally constructed expected objects only if comparison is reached; it is not an extra execution event.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T10 -->
- `org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence) -> Integer`: `if((this.threshold!=null)){return this.limitedCompare(left,right,this.threshold);}return this.unlimitedCompare(left,right);`


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T11 -->
- `org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int) -> int`: unsupported body; required source/detail fallback.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T12 -->
- `org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence) -> int`: unsupported body; required source/detail fallback.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T13 -->
Unclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T14 -->
## Required fallback

PARTIAL_OR_DEFERRED_REGION: T3; NON_POLICY_TEST_GAP: T3; FIXTURE_OR_DISCOVERY_BOUNDARY: T3; UNSUPPORTED_BUSINESS_BODY

Read delta/details/Fc82fa8ab7cd8b5f6b9ae.required.md

Read delta/details/Fc82fa8ab7cd8b5f6b9ae-f018b175627033ae8f1954e5d0f9b7d1.java

Read delta/details/Fc82fa8ab7cd8b5f6b9ae-8b890c9628ff27dda589896b2a36776f.java


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T15 -->
Evidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.

<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T16 -->
# Required task detail


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T17 -->
Only this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T18 -->
## T3 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString

源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1643..1815 (UTF-16)


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T19 -->
R1: DEFERRED_INVOCATION_NOT_ESTABLISHED; 区域内潜在顺序，正常完成条件
```text
v1 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)
v2 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)
v3 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)
v4 = v1.apply(v2, v3) * [S3:条件] [CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE; IF_SOURCE_CALL_IS_REACHED_IN_BODY; DEFERRED_TRIGGER_REQUIRED]
```


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T20 -->

R2: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件
```text
v5 = org.assertj.core.api.Assertions.assertThatIllegalArgumentException() *
v6 = SYMBOLIC(DEFERRED_TARGET_NOT_INVOKED)
v7: assert ASSERTJ_THROWS(callable=v6); {"deferredInvocationLinks": [{"bodyNodeId": "ca2ae556cd912aac121bb7526be266dc", "callableExprId": "276034f7fd4f0bb246e27ec68af5cff6", "deferredRegionId": "18fee610d46c7eb5b43539de398b751f", "effects": "USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED", "executionStatus": "NOT_EXECUTED", "terminalEventId": "af2b302ead83fa92bf5b52af6223221d", "trigger": "IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE"}], "expectedExceptionType": "java.lang.IllegalArgumentException", "kind": "ASSERTJ_THROWS", "matching": "INSTANCE_OF_INCLUDING_SUBTYPES"} * [recv=U; args=-]
```

潜在修改（非实际执行/修改证明）：
- REGION_EFFECT_UNKNOWN / INVALIDATE_ALL_KNOWN_REFERENCES：v4
- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v5
- ASSERTION_USER_CALLBACK / INVALIDATE_ALL_KNOWN_REFERENCES：v7
- gap DEFERRED_ENTRY_UNKNOWN ×1; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1765..1806 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: REGION_EFFECT_UNKNOWN; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1771..1806 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1717..1753 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: ASSERTION_USER_CALLBACK; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1717..1807 (UTF-16)
- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED



<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T21 -->
S3 org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence); conditional declaration, global effects not closed.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T22 -->
```text
if (this.threshold != null) {
  return this.limitedCompare(left, right, this.threshold)
}
return this.unlimitedCompare(left, right)
```


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T23 -->


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T24 -->
S5 org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int); conditional declaration, global effects not closed.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T25 -->
```text
UNKNOWN(UNKNOWN); 原文回查
```



<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T26 -->
S6 org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence); conditional declaration, global effects not closed.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T27 -->
```text
UNKNOWN(UNKNOWN); 原文回查
```


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T28 -->
{ // NOPMD
        if (left == null || right == null) {
            throw new IllegalArgumentException("CharSequences must not be null");
        }
        if (threshold < 0) {
            throw new IllegalArgumentException("Threshold must not be negative");
        }

        /*
         * This implementation only computes the distance if it's less than or
         * equal to the threshold value, returning -1 if it's greater. The
         * advantage is performance: unbounded distance is O(nm), but a bound of
         * k allows us to reduce it to O(km) time by only computing a diagonal
         * stripe of width 2k + 1 of the cost table. It is also possible to use
         * this to compute the unbounded Levenshtein distance by starting the
         * threshold at 1 and doubling each time until the distance is found;
         * this is O(dm), where d is the distance.
         *
         * One subtlety comes from needing to ignore entries on the border of
         * our stripe eg. p[] = |#|#|#|* d[] = *|#|#|#| We must ignore the entry
         * to the left of the leftmost member We must ignore the entry above the
         * rightmost member
         *
         * Another subtlety comes from our stripe running off the matrix if the
         * strings aren't of the same size. Since string s is always swapped to
         * be the shorter of the two, the stripe will always run off to the
         * upper right instead of the lower left of the matrix.
         *
         * As a concrete example, suppose s is of length 5, t is of length 7,
         * and our threshold is 1. In this case we're going to walk a stripe of
         * length 3. The matrix would look like so:
         *
         * <pre>
         *    1 2 3 4 5
         * 1 |#|#| | | |
         * 2 |#|#|#| | |
         * 3 | |#|#|#| |
         * 4 | | |#|#|#|
         * 5 | | | |#|#|
         * 6 | | | | |#|
         * 7 | | | | | |
         * </pre>
         *
         * Note how the stripe leads off the table as there is no possible way
         * to turn a string of length 5 into one of length 7 in edit distance of
         * 1.
         *
         * Additionally, this implementation decreases memory usage by using two
         * single-dimensional arrays and swapping them back and forth instead of
         * allocating an entire n by m matrix. This requires a few minor
         * changes, such as immediately returning when it's detected that the
         * stripe has run off the matrix and initially filling the arrays with
         * large values so that entries we don't compute are ignored.
         *
         * See Algorithms on Strings, Trees and Sequences by Dan Gusfield for
         * some discussion.
         */

        int n = left.length(); // length of left
        int m = right.length(); // length of right

        // if one string is empty, the edit distance is necessarily the length
        // of the other
        if (n == 0) {
            return m <= threshold ? m : -1;
        }
        if (m == 0) {
            return n <= threshold ? n : -1;
        }

        if (n > m) {
            // swap the two strings to consume less memory
            final CharSequence tmp = left;
            left = right;
            right = tmp;
            n = m;
            m = right.length();
        }

        // the edit distance cannot be less than the length difference
        if (m - n > threshold) {
            return -1;
        }

        int[] p = new int[n + 1]; // 'previous' cost array, horizontally
        int[] d = new int[n + 1]; // cost array, horizontally
        int[] tempD; // placeholder to assist in swapping p and d

        // fill in starting table values
        final int boundary = Math.min(n, threshold) + 1;
        for (int i = 0; i < boundary; i++) {
            p[i] = i;
        }
        // these fills ensure that the value above the rightmost entry of our
        // stripe will be ignored in following loop iterations
        Arrays.fill(p, boundary, p.length, Integer.MAX_VALUE);
        Arrays.fill(d, Integer.MAX_VALUE);

        // iterates through t
        for (int j = 1; j <= m; j++) {
            final char rightJ = right.charAt(j - 1); // jth character of right
            d[0] = j;

            // compute stripe indices, constrain to array size
            final int min = Math.max(1, j - threshold);
            final int max = j > Integer.MAX_VALUE - threshold ? n : Math.min(
                    n, j + threshold);

            // ignore entry left of leftmost
            if (min > 1) {
                d[min - 1] = Integer.MAX_VALUE;
            }

            int lowerBound = Integer.MAX_VALUE;
            // iterates through [min, max] in s
            for (int i = min; i <= max; i++) {
                if (left.charAt(i - 1) == rightJ) {
                    // diagonally left and up
                    d[i] = p[i - 1];
                } else {
                    // 1 + minimum of cell to the left, to the top, diagonally
                    // left and up
                    d[i] = 1 + Math.min(Math.min(d[i - 1], p[i]), p[i - 1]);
                }
                lowerBound = Math.min(lowerBound, d[i]);
            }
            // if the lower bound is greater than the threshold, then exit early
            if (lowerBound > threshold) {
                return -1;
            }

            // copy current distance counts to 'previous row' distance counts
            tempD = p;
            p = d;
            d = tempD;
        }

        // if p[n] is greater than the threshold, there's no guarantee on it
        // being the correct
        // distance
        if (p[n] <= threshold) {
            return p[n];
        }
        return -1;
    }
<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T29 -->
{
        if (left == null || right == null) {
            throw new IllegalArgumentException("CharSequences must not be null");
        }

        /*
           This implementation use two variable to record the previous cost counts,
           So this implementation use less memory than previous impl.
         */

        int n = left.length(); // length of left
        int m = right.length(); // length of right

        if (n == 0) {
            return m;
        }
        if (m == 0) {
            return n;
        }

        if (n > m) {
            // swap the input strings to consume less memory
            final CharSequence tmp = left;
            left = right;
            right = tmp;
            n = m;
            m = right.length();
        }

        final int[] p = new int[n + 1];

        // indexes into strings left and right
        int i; // iterates through left
        int j; // iterates through right
        int upperLeft;
        int upper;

        char rightJ; // jth character of right
        int cost; // cost

        for (i = 0; i <= n; i++) {
            p[i] = i;
        }

        for (j = 1; j <= m; j++) {
            upperLeft = p[0];
            rightJ = right.charAt(j - 1);
            p[0] = j;

            for (i = 1; i <= n; i++) {
                upper = p[i];
                cost = left.charAt(i - 1) == rightJ ? 0 : 1;
                // minimum of cell to the left+1, to the top+1, diagonally left and up +cost
                p[i] = Math.min(Math.min(p[i - 1] + 1, p[i] + 1), upperLeft + cost);
                upperLeft = upper;
            }
        }

        return p[n];
    }
<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T30 -->
{
        assertThatIllegalArgumentException().isThrownBy(() -> UNLIMITED_DISTANCE.apply(null, "a"));
    }
<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T31 -->
# LevenshteinDistanceTest.java semantic delta

Read expanded/fragments/F007f9911b9ebd018c7fb/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).

Context: `public class LevenshteinDistanceTest {`

Member: `@Test
    public void testGetLevenshteinDistance_NullStringInt()`

## Bound declarations


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T32 -->
## Comparison semantics


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T33 -->
AssertJ 3.25.3 direct trusted factory chains only: No custom comparator chains are supported.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T34 -->
## Conditional implementation facts


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T35 -->
## Required fallback

PARTIAL_OR_DEFERRED_REGION: T4; NON_POLICY_TEST_GAP: T4; FIXTURE_OR_DISCOVERY_BOUNDARY: T4; UNSUPPORTED_BUSINESS_BODY

Read delta/details/F007f9911b9ebd018c7fb.required.md

Read delta/details/F007f9911b9ebd018c7fb-f018b175627033ae8f1954e5d0f9b7d1.java

Read delta/details/F007f9911b9ebd018c7fb-8b890c9628ff27dda589896b2a36776f.java


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T36 -->
# Required task detail


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T37 -->
## T4 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt

源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1823..1998 (UTF-16)


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T38 -->

R2: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件
```text
v5 = org.assertj.core.api.Assertions.assertThatIllegalArgumentException() *
v6 = SYMBOLIC(DEFERRED_TARGET_NOT_INVOKED)
v7: assert ASSERTJ_THROWS(callable=v6); {"deferredInvocationLinks": [{"bodyNodeId": "6b7160f2920c088f9d85bf7bf39dd355", "callableExprId": "8a983491e51239c08e7468ef927f4c8d", "deferredRegionId": "8d948b7d6726c625fdadae3c24d35f96", "effects": "USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED", "executionStatus": "NOT_EXECUTED", "terminalEventId": "6e341f572222ea8175562810ecfd0bd0", "trigger": "IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE"}], "expectedExceptionType": "java.lang.IllegalArgumentException", "kind": "ASSERTJ_THROWS", "matching": "INSTANCE_OF_INCLUDING_SUBTYPES"} * [recv=U; args=-]
```

潜在修改（非实际执行/修改证明）：
- REGION_EFFECT_UNKNOWN / INVALIDATE_ALL_KNOWN_REFERENCES：v4
- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v5
- ASSERTION_USER_CALLBACK / INVALIDATE_ALL_KNOWN_REFERENCES：v7
- gap DEFERRED_ENTRY_UNKNOWN ×1; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1948..1989 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: REGION_EFFECT_UNKNOWN; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1954..1989 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1900..1936 (UTF-16)
- gap MAY_WRITE_BARRIER ×1: ASSERTION_USER_CALLBACK; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1900..1990 (UTF-16)
- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED



<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T39 -->


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T40 -->
```text
UNKNOWN(UNKNOWN); 原文回查
```



<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T41 -->
```text
UNKNOWN(UNKNOWN); 原文回查
```


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T42 -->
package jtcc_fixture
@Test
class Protocol_5ff0eedfff {
    var field_0: Int64 = /* FRAGMENT_BEGIN:PROTO_0001 */ 0 /* FRAGMENT_END:PROTO_0001 */
    func method_1(): Unit { /* FRAGMENT_BEGIN:PROTO_0002 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0002 */ }
    func method_2(): Unit { /* FRAGMENT_BEGIN:PROTO_0003 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0003 */ }
    func method_3(): Unit { /* FRAGMENT_BEGIN:PROTO_0004 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0004 */ }
    func method_4(): Unit { /* FRAGMENT_BEGIN:PROTO_0005 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0005 */ }
    func method_5(): Unit { /* FRAGMENT_BEGIN:PROTO_0006 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0006 */ }
    func method_6(): Unit { /* FRAGMENT_BEGIN:PROTO_0007 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0007 */ }
    func method_7(): Unit { /* FRAGMENT_BEGIN:PROTO_0008 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0008 */ }
    func method_8(): Unit { /* FRAGMENT_BEGIN:PROTO_0009 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0009 */ }
    func method_9(): Unit { /* FRAGMENT_BEGIN:PROTO_0010 */ @Fail("PROTOCOL_FIXTURE") /* FRAGMENT_END:PROTO_0010 */ }
}

<!-- JTCC_TEXT_END -->
