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

<!-- JTCC_ENVELOPE_BEGIN -->
```json
{
  "schemaVersion": "jtcc-inline-batch-v1",
  "batch_id": "B003",
  "kind": "test",
  "bindingContentId": "dfb56fd0024859ddbcaecb40f331ee18505d3bf122b76e906ac124d64564470a",
  "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
  "targetSkeleton": "package jtcc_fixture\n@Test\nclass Protocol_5ff0eedfff {\n    var field_0: Int64 = /* FRAGMENT_BEGIN:PROTO_0001 */ 0 /* FRAGMENT_END:PROTO_0001 */\n    func method_1(): Unit { /* FRAGMENT_BEGIN:PROTO_0002 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0002 */ }\n    func method_2(): Unit { /* FRAGMENT_BEGIN:PROTO_0003 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0003 */ }\n    func method_3(): Unit { /* FRAGMENT_BEGIN:PROTO_0004 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0004 */ }\n    func method_4(): Unit { /* FRAGMENT_BEGIN:PROTO_0005 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0005 */ }\n    func method_5(): Unit { /* FRAGMENT_BEGIN:PROTO_0006 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0006 */ }\n    func method_6(): Unit { /* FRAGMENT_BEGIN:PROTO_0007 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0007 */ }\n    func method_7(): Unit { /* FRAGMENT_BEGIN:PROTO_0008 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0008 */ }\n    func method_8(): Unit { /* FRAGMENT_BEGIN:PROTO_0009 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0009 */ }\n    func method_9(): Unit { /* FRAGMENT_BEGIN:PROTO_0010 */ @Fail(\"PROTOCOL_FIXTURE\") /* FRAGMENT_END:PROTO_0010 */ }\n}\n",
  "targetSkeletonSha256": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
  "c03Signatures": [
    "[method] leven4cj.leven: leven(firstString: String, secondString: String): Int64"
  ],
  "c03ContentId": "e8070f9129bd842499dd14a1eba8fde9626791d52e71181d09dbc63713545f93",
  "rules": [
    {
      "id": "SYNTAX-01",
      "name": "变量、常量与常用字面量",
      "target": "需要再赋值用 var；只绑定一次可用 let；类型写作 name: T。普通 final 不直接改成 const，编译期常量另行判断。"
    },
    {
      "id": "ASSERT-01",
      "name": "标量断言、参数角色与快速失败",
      "target": "基础整数/布尔/普通字符串采用 @Assert(expected, actual)，保留源参数角色；真假断言用 @Assert(condition) 或 @Assert(!condition)。有副作用时先按源顺序求 expected、actual，再比较临时值。"
    },
    {
      "id": "TYPE-03",
      "name": "缺失值与 Option",
      "target": "以 Option<T>（或 ?T）显式表达；None 为无值、Some(value) 为有值；通过 match 处理，再使用内部值。"
    },
    {
      "id": "ASSERT-05",
      "name": "Option 表示下的空值断言",
      "target": "源 null 已按 TYPE-03 对应 None 时，分别使用 @Assert(value.isNone()) / @Assert(value.isSome())；表达式先保存一次，不通过 getOrThrow 检查。"
    },
    {
      "id": "FUNC-02",
      "name": "简单 Lambda 与延迟操作",
      "target": "需要函数值时可写 {=> operation()}，函数类型为 () -> Unit；调用时 action()。异常宏接受表达式/代码块时按 ASSERT-03 处理。"
    }
  ],
  "rulesSha256": "a95f01111020f81cedef9fd5d8e895de9d0ba9c99ad069c671c9c08dd61c4e16",
  "fixedHelpers": [],
  "slots": [
    {
      "slot_id": "PROTO_0004",
      "source_member_id": "src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString()",
      "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
      "target_signature": "func method_3(): Unit",
      "fill_slot": "body",
      "fileId": "4338138b7e80aec982d7a8e330c025c8",
      "skeletonHash": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
      "required": [
        {
          "fragmentId": "Fc82fa8ab7cd8b5f6b9ae",
          "path": "expanded/fragments/Fc82fa8ab7cd8b5f6b9ae/source.java",
          "sha256": "33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9",
          "blockId": "M1"
        },
        {
          "fragmentId": "Fc82fa8ab7cd8b5f6b9ae",
          "path": "delta/fragments/Fc82fa8ab7cd8b5f6b9ae.delta.md",
          "sha256": "92d490d13fd18e185d99d487bdc8677d2470cb7cbe640210f83a095ce6717111",
          "blockId": "M2"
        },
        {
          "fragmentId": "Fc82fa8ab7cd8b5f6b9ae",
          "path": "delta/details/Fc82fa8ab7cd8b5f6b9ae.required.md",
          "sha256": "c66371138b64d1d7e02ce80eccedff0b908a64128197d04451067e332752b9c4",
          "blockId": "M3"
        },
        {
          "fragmentId": "Fc82fa8ab7cd8b5f6b9ae",
          "path": "delta/details/Fc82fa8ab7cd8b5f6b9ae-f018b175627033ae8f1954e5d0f9b7d1.java",
          "sha256": "024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996",
          "blockId": "M4"
        },
        {
          "fragmentId": "Fc82fa8ab7cd8b5f6b9ae",
          "path": "delta/details/Fc82fa8ab7cd8b5f6b9ae-8b890c9628ff27dda589896b2a36776f.java",
          "sha256": "a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961",
          "blockId": "M5"
        }
      ],
      "extraContext": []
    },
    {
      "slot_id": "PROTO_0005",
      "source_member_id": "src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt()",
      "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
      "target_signature": "func method_4(): Unit",
      "fill_slot": "body",
      "fileId": "4338138b7e80aec982d7a8e330c025c8",
      "skeletonHash": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
      "required": [
        {
          "fragmentId": "F007f9911b9ebd018c7fb",
          "path": "expanded/fragments/F007f9911b9ebd018c7fb/source.java",
          "sha256": "c6a3f29ee780ecb7ce880691fc1d81b921f42b658dea7baeffc0fc5edbb1ae00",
          "blockId": "M6"
        },
        {
          "fragmentId": "F007f9911b9ebd018c7fb",
          "path": "delta/fragments/F007f9911b9ebd018c7fb.delta.md",
          "sha256": "158e2ed59fac6144fa10e057a9b621b3b009fbfd31455331307395b11b97e41a",
          "blockId": "M7"
        },
        {
          "fragmentId": "F007f9911b9ebd018c7fb",
          "path": "delta/details/F007f9911b9ebd018c7fb.required.md",
          "sha256": "7ccc9e1c9b2f70af8cb87462df3d3515992284e6079961b2a7eec53e7a542178",
          "blockId": "M8"
        },
        {
          "fragmentId": "F007f9911b9ebd018c7fb",
          "path": "delta/details/F007f9911b9ebd018c7fb-f018b175627033ae8f1954e5d0f9b7d1.java",
          "sha256": "024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996",
          "blockId": "M4"
        },
        {
          "fragmentId": "F007f9911b9ebd018c7fb",
          "path": "delta/details/F007f9911b9ebd018c7fb-8b890c9628ff27dda589896b2a36776f.java",
          "sha256": "a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961",
          "blockId": "M5"
        }
      ],
      "extraContext": []
    }
  ],
  "materials": [
    {
      "blockId": "M1",
      "type": "source-fragment",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9",
      "bytes": 109,
      "content": "{\r\n        assertThatIllegalArgumentException().isThrownBy(() -> UNLIMITED_DISTANCE.apply(\"a\", null));\r\n    }"
    },
    {
      "blockId": "M2",
      "type": "semantic-delta",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "92d490d13fd18e185d99d487bdc8677d2470cb7cbe640210f83a095ce6717111",
      "bytes": 3202,
      "content": "# LevenshteinDistanceTest.java semantic delta\n\nRead expanded/fragments/Fc82fa8ab7cd8b5f6b9ae/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).\n\nContext: `public class LevenshteinDistanceTest {`\n\nMember: `@Test\r\n    public void testGetLevenshteinDistance_NullString()`\n\n## Bound declarations\n\n`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`\n\n`org.apache.commons.text.similarity.LevenshteinDistanceTest.UNLIMITED_DISTANCE -> org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`\n\n## Comparison semantics\n\nBusiness application proofs permit captured static declaration relations only, never runtime equivalence. A source call must be reached in its body; deferred calls additionally require their original assertion trigger. Initialization, implicit conversions, dispatch and global effects remain unclosed; required source fallback stays mandatory.\n\nAssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.\n\nException java.lang.IllegalArgumentException matches INSTANCE_OF_INCLUDING_SUBTYPES. Callable body remains DEFERRED; conditional trigger: IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE. User code may write or throw; NOT_EXECUTED.\n\n## Conditional implementation facts\n\nDeclared implementations only; overrides not excluded. Implicit equals applies to normally constructed expected objects only if comparison is reached; it is not an extra execution event.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence) -> Integer`: `if((this.threshold!=null)){return this.limitedCompare(left,right,this.threshold);}return this.unlimitedCompare(left,right);`\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int) -> int`: unsupported body; required source/detail fallback.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence) -> int`: unsupported body; required source/detail fallback.\n\nUnclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.\n\n## Required fallback\n\nPARTIAL_OR_DEFERRED_REGION: T3; NON_POLICY_TEST_GAP: T3; FIXTURE_OR_DISCOVERY_BOUNDARY: T3; UNSUPPORTED_BUSINESS_BODY\n\nRead delta/details/Fc82fa8ab7cd8b5f6b9ae.required.md\n\nRead delta/details/Fc82fa8ab7cd8b5f6b9ae-f018b175627033ae8f1954e5d0f9b7d1.java\n\nRead delta/details/Fc82fa8ab7cd8b5f6b9ae-8b890c9628ff27dda589896b2a36776f.java\n\nEvidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.\n"
    },
    {
      "blockId": "M3",
      "type": "required-detail",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "c66371138b64d1d7e02ce80eccedff0b908a64128197d04451067e332752b9c4",
      "bytes": 3293,
      "content": "# Required task detail\n\nOnly this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.\n\n## T3 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString\n\n源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1643..1815 (UTF-16)\n\nR1: DEFERRED_INVOCATION_NOT_ESTABLISHED; 区域内潜在顺序，正常完成条件\n```text\nv1 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv2 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv3 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv4 = v1.apply(v2, v3) * [S3:条件] [CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE; IF_SOURCE_CALL_IS_REACHED_IN_BODY; DEFERRED_TRIGGER_REQUIRED]\n```\n\n\nR2: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件\n```text\nv5 = org.assertj.core.api.Assertions.assertThatIllegalArgumentException() *\nv6 = SYMBOLIC(DEFERRED_TARGET_NOT_INVOKED)\nv7: assert ASSERTJ_THROWS(callable=v6); {\"deferredInvocationLinks\": [{\"bodyNodeId\": \"ca2ae556cd912aac121bb7526be266dc\", \"callableExprId\": \"276034f7fd4f0bb246e27ec68af5cff6\", \"deferredRegionId\": \"18fee610d46c7eb5b43539de398b751f\", \"effects\": \"USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED\", \"executionStatus\": \"NOT_EXECUTED\", \"terminalEventId\": \"af2b302ead83fa92bf5b52af6223221d\", \"trigger\": \"IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE\"}], \"expectedExceptionType\": \"java.lang.IllegalArgumentException\", \"kind\": \"ASSERTJ_THROWS\", \"matching\": \"INSTANCE_OF_INCLUDING_SUBTYPES\"} * [recv=U; args=-]\n```\n\n潜在修改（非实际执行/修改证明）：\n- REGION_EFFECT_UNKNOWN / INVALIDATE_ALL_KNOWN_REFERENCES：v4\n- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v5\n- ASSERTION_USER_CALLBACK / INVALIDATE_ALL_KNOWN_REFERENCES：v7\n- gap DEFERRED_ENTRY_UNKNOWN ×1; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1765..1806 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: REGION_EFFECT_UNKNOWN; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1771..1806 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1717..1753 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: ASSERTION_USER_CALLBACK; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1717..1807 (UTF-16)\n- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED\n\n\nS3 org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence); conditional declaration, global effects not closed.\n\n```text\nif (this.threshold != null) {\n  return this.limitedCompare(left, right, this.threshold)\n}\nreturn this.unlimitedCompare(left, right)\n```\n\n\nS5 org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int); conditional declaration, global effects not closed.\n\n```text\nUNKNOWN(UNKNOWN); 原文回查\n```\n\n\nS6 org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence); conditional declaration, global effects not closed.\n\n```text\nUNKNOWN(UNKNOWN); 原文回查\n```\n\n"
    },
    {
      "blockId": "M4",
      "type": "business-source-fallback",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "024ef1a65d30cea2019c432a4ea723a210eda6ec69459a1886b5bffbc070c996",
      "bytes": 5889,
      "content": "{ // NOPMD\r\n        if (left == null || right == null) {\r\n            throw new IllegalArgumentException(\"CharSequences must not be null\");\r\n        }\r\n        if (threshold < 0) {\r\n            throw new IllegalArgumentException(\"Threshold must not be negative\");\r\n        }\r\n\r\n        /*\r\n         * This implementation only computes the distance if it's less than or\r\n         * equal to the threshold value, returning -1 if it's greater. The\r\n         * advantage is performance: unbounded distance is O(nm), but a bound of\r\n         * k allows us to reduce it to O(km) time by only computing a diagonal\r\n         * stripe of width 2k + 1 of the cost table. It is also possible to use\r\n         * this to compute the unbounded Levenshtein distance by starting the\r\n         * threshold at 1 and doubling each time until the distance is found;\r\n         * this is O(dm), where d is the distance.\r\n         *\r\n         * One subtlety comes from needing to ignore entries on the border of\r\n         * our stripe eg. p[] = |#|#|#|* d[] = *|#|#|#| We must ignore the entry\r\n         * to the left of the leftmost member We must ignore the entry above the\r\n         * rightmost member\r\n         *\r\n         * Another subtlety comes from our stripe running off the matrix if the\r\n         * strings aren't of the same size. Since string s is always swapped to\r\n         * be the shorter of the two, the stripe will always run off to the\r\n         * upper right instead of the lower left of the matrix.\r\n         *\r\n         * As a concrete example, suppose s is of length 5, t is of length 7,\r\n         * and our threshold is 1. In this case we're going to walk a stripe of\r\n         * length 3. The matrix would look like so:\r\n         *\r\n         * <pre>\r\n         *    1 2 3 4 5\r\n         * 1 |#|#| | | |\r\n         * 2 |#|#|#| | |\r\n         * 3 | |#|#|#| |\r\n         * 4 | | |#|#|#|\r\n         * 5 | | | |#|#|\r\n         * 6 | | | | |#|\r\n         * 7 | | | | | |\r\n         * </pre>\r\n         *\r\n         * Note how the stripe leads off the table as there is no possible way\r\n         * to turn a string of length 5 into one of length 7 in edit distance of\r\n         * 1.\r\n         *\r\n         * Additionally, this implementation decreases memory usage by using two\r\n         * single-dimensional arrays and swapping them back and forth instead of\r\n         * allocating an entire n by m matrix. This requires a few minor\r\n         * changes, such as immediately returning when it's detected that the\r\n         * stripe has run off the matrix and initially filling the arrays with\r\n         * large values so that entries we don't compute are ignored.\r\n         *\r\n         * See Algorithms on Strings, Trees and Sequences by Dan Gusfield for\r\n         * some discussion.\r\n         */\r\n\r\n        int n = left.length(); // length of left\r\n        int m = right.length(); // length of right\r\n\r\n        // if one string is empty, the edit distance is necessarily the length\r\n        // of the other\r\n        if (n == 0) {\r\n            return m <= threshold ? m : -1;\r\n        }\r\n        if (m == 0) {\r\n            return n <= threshold ? n : -1;\r\n        }\r\n\r\n        if (n > m) {\r\n            // swap the two strings to consume less memory\r\n            final CharSequence tmp = left;\r\n            left = right;\r\n            right = tmp;\r\n            n = m;\r\n            m = right.length();\r\n        }\r\n\r\n        // the edit distance cannot be less than the length difference\r\n        if (m - n > threshold) {\r\n            return -1;\r\n        }\r\n\r\n        int[] p = new int[n + 1]; // 'previous' cost array, horizontally\r\n        int[] d = new int[n + 1]; // cost array, horizontally\r\n        int[] tempD; // placeholder to assist in swapping p and d\r\n\r\n        // fill in starting table values\r\n        final int boundary = Math.min(n, threshold) + 1;\r\n        for (int i = 0; i < boundary; i++) {\r\n            p[i] = i;\r\n        }\r\n        // these fills ensure that the value above the rightmost entry of our\r\n        // stripe will be ignored in following loop iterations\r\n        Arrays.fill(p, boundary, p.length, Integer.MAX_VALUE);\r\n        Arrays.fill(d, Integer.MAX_VALUE);\r\n\r\n        // iterates through t\r\n        for (int j = 1; j <= m; j++) {\r\n            final char rightJ = right.charAt(j - 1); // jth character of right\r\n            d[0] = j;\r\n\r\n            // compute stripe indices, constrain to array size\r\n            final int min = Math.max(1, j - threshold);\r\n            final int max = j > Integer.MAX_VALUE - threshold ? n : Math.min(\r\n                    n, j + threshold);\r\n\r\n            // ignore entry left of leftmost\r\n            if (min > 1) {\r\n                d[min - 1] = Integer.MAX_VALUE;\r\n            }\r\n\r\n            int lowerBound = Integer.MAX_VALUE;\r\n            // iterates through [min, max] in s\r\n            for (int i = min; i <= max; i++) {\r\n                if (left.charAt(i - 1) == rightJ) {\r\n                    // diagonally left and up\r\n                    d[i] = p[i - 1];\r\n                } else {\r\n                    // 1 + minimum of cell to the left, to the top, diagonally\r\n                    // left and up\r\n                    d[i] = 1 + Math.min(Math.min(d[i - 1], p[i]), p[i - 1]);\r\n                }\r\n                lowerBound = Math.min(lowerBound, d[i]);\r\n            }\r\n            // if the lower bound is greater than the threshold, then exit early\r\n            if (lowerBound > threshold) {\r\n                return -1;\r\n            }\r\n\r\n            // copy current distance counts to 'previous row' distance counts\r\n            tempD = p;\r\n            p = d;\r\n            d = tempD;\r\n        }\r\n\r\n        // if p[n] is greater than the threshold, there's no guarantee on it\r\n        // being the correct\r\n        // distance\r\n        if (p[n] <= threshold) {\r\n            return p[n];\r\n        }\r\n        return -1;\r\n    }"
    },
    {
      "blockId": "M5",
      "type": "business-source-fallback",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "a932d5dcc7a088fd0e1a6b633d934a76dae386455a5e81479a3a508a9a8a9961",
      "bytes": 1703,
      "content": "{\r\n        if (left == null || right == null) {\r\n            throw new IllegalArgumentException(\"CharSequences must not be null\");\r\n        }\r\n\r\n        /*\r\n           This implementation use two variable to record the previous cost counts,\r\n           So this implementation use less memory than previous impl.\r\n         */\r\n\r\n        int n = left.length(); // length of left\r\n        int m = right.length(); // length of right\r\n\r\n        if (n == 0) {\r\n            return m;\r\n        }\r\n        if (m == 0) {\r\n            return n;\r\n        }\r\n\r\n        if (n > m) {\r\n            // swap the input strings to consume less memory\r\n            final CharSequence tmp = left;\r\n            left = right;\r\n            right = tmp;\r\n            n = m;\r\n            m = right.length();\r\n        }\r\n\r\n        final int[] p = new int[n + 1];\r\n\r\n        // indexes into strings left and right\r\n        int i; // iterates through left\r\n        int j; // iterates through right\r\n        int upperLeft;\r\n        int upper;\r\n\r\n        char rightJ; // jth character of right\r\n        int cost; // cost\r\n\r\n        for (i = 0; i <= n; i++) {\r\n            p[i] = i;\r\n        }\r\n\r\n        for (j = 1; j <= m; j++) {\r\n            upperLeft = p[0];\r\n            rightJ = right.charAt(j - 1);\r\n            p[0] = j;\r\n\r\n            for (i = 1; i <= n; i++) {\r\n                upper = p[i];\r\n                cost = left.charAt(i - 1) == rightJ ? 0 : 1;\r\n                // minimum of cell to the left+1, to the top+1, diagonally left and up +cost\r\n                p[i] = Math.min(Math.min(p[i - 1] + 1, p[i] + 1), upperLeft + cost);\r\n                upperLeft = upper;\r\n            }\r\n        }\r\n\r\n        return p[n];\r\n    }"
    },
    {
      "blockId": "M6",
      "type": "source-fragment",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "c6a3f29ee780ecb7ce880691fc1d81b921f42b658dea7baeffc0fc5edbb1ae00",
      "bytes": 109,
      "content": "{\r\n        assertThatIllegalArgumentException().isThrownBy(() -> UNLIMITED_DISTANCE.apply(null, \"a\"));\r\n    }"
    },
    {
      "blockId": "M7",
      "type": "semantic-delta",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "158e2ed59fac6144fa10e057a9b621b3b009fbfd31455331307395b11b97e41a",
      "bytes": 3205,
      "content": "# LevenshteinDistanceTest.java semantic delta\n\nRead expanded/fragments/F007f9911b9ebd018c7fb/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).\n\nContext: `public class LevenshteinDistanceTest {`\n\nMember: `@Test\r\n    public void testGetLevenshteinDistance_NullStringInt()`\n\n## Bound declarations\n\n`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`\n\n`org.apache.commons.text.similarity.LevenshteinDistanceTest.UNLIMITED_DISTANCE -> org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`\n\n## Comparison semantics\n\nBusiness application proofs permit captured static declaration relations only, never runtime equivalence. A source call must be reached in its body; deferred calls additionally require their original assertion trigger. Initialization, implicit conversions, dispatch and global effects remain unclosed; required source fallback stays mandatory.\n\nAssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.\n\nException java.lang.IllegalArgumentException matches INSTANCE_OF_INCLUDING_SUBTYPES. Callable body remains DEFERRED; conditional trigger: IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE. User code may write or throw; NOT_EXECUTED.\n\n## Conditional implementation facts\n\nDeclared implementations only; overrides not excluded. Implicit equals applies to normally constructed expected objects only if comparison is reached; it is not an extra execution event.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence) -> Integer`: `if((this.threshold!=null)){return this.limitedCompare(left,right,this.threshold);}return this.unlimitedCompare(left,right);`\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int) -> int`: unsupported body; required source/detail fallback.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence) -> int`: unsupported body; required source/detail fallback.\n\nUnclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.\n\n## Required fallback\n\nPARTIAL_OR_DEFERRED_REGION: T4; NON_POLICY_TEST_GAP: T4; FIXTURE_OR_DISCOVERY_BOUNDARY: T4; UNSUPPORTED_BUSINESS_BODY\n\nRead delta/details/F007f9911b9ebd018c7fb.required.md\n\nRead delta/details/F007f9911b9ebd018c7fb-f018b175627033ae8f1954e5d0f9b7d1.java\n\nRead delta/details/F007f9911b9ebd018c7fb-8b890c9628ff27dda589896b2a36776f.java\n\nEvidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.\n"
    },
    {
      "blockId": "M8",
      "type": "required-detail",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "7ccc9e1c9b2f70af8cb87462df3d3515992284e6079961b2a7eec53e7a542178",
      "bytes": 3296,
      "content": "# Required task detail\n\nOnly this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.\n\n## T4 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt\n\n源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1823..1998 (UTF-16)\n\nR1: DEFERRED_INVOCATION_NOT_ESTABLISHED; 区域内潜在顺序，正常完成条件\n```text\nv1 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv2 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv3 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv4 = v1.apply(v2, v3) * [S3:条件] [CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE; IF_SOURCE_CALL_IS_REACHED_IN_BODY; DEFERRED_TRIGGER_REQUIRED]\n```\n\n\nR2: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件\n```text\nv5 = org.assertj.core.api.Assertions.assertThatIllegalArgumentException() *\nv6 = SYMBOLIC(DEFERRED_TARGET_NOT_INVOKED)\nv7: assert ASSERTJ_THROWS(callable=v6); {\"deferredInvocationLinks\": [{\"bodyNodeId\": \"6b7160f2920c088f9d85bf7bf39dd355\", \"callableExprId\": \"8a983491e51239c08e7468ef927f4c8d\", \"deferredRegionId\": \"8d948b7d6726c625fdadae3c24d35f96\", \"effects\": \"USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED\", \"executionStatus\": \"NOT_EXECUTED\", \"terminalEventId\": \"6e341f572222ea8175562810ecfd0bd0\", \"trigger\": \"IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE\"}], \"expectedExceptionType\": \"java.lang.IllegalArgumentException\", \"kind\": \"ASSERTJ_THROWS\", \"matching\": \"INSTANCE_OF_INCLUDING_SUBTYPES\"} * [recv=U; args=-]\n```\n\n潜在修改（非实际执行/修改证明）：\n- REGION_EFFECT_UNKNOWN / INVALIDATE_ALL_KNOWN_REFERENCES：v4\n- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v5\n- ASSERTION_USER_CALLBACK / INVALIDATE_ALL_KNOWN_REFERENCES：v7\n- gap DEFERRED_ENTRY_UNKNOWN ×1; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1948..1989 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: REGION_EFFECT_UNKNOWN; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1954..1989 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1900..1936 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: ASSERTION_USER_CALLBACK; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:1900..1990 (UTF-16)\n- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED\n\n\nS3 org.apache.commons.text.similarity.LevenshteinDistance#apply(CharSequence,CharSequence); conditional declaration, global effects not closed.\n\n```text\nif (this.threshold != null) {\n  return this.limitedCompare(left, right, this.threshold)\n}\nreturn this.unlimitedCompare(left, right)\n```\n\n\nS5 org.apache.commons.text.similarity.LevenshteinDistance#limitedCompare(CharSequence,CharSequence,int); conditional declaration, global effects not closed.\n\n```text\nUNKNOWN(UNKNOWN); 原文回查\n```\n\n\nS6 org.apache.commons.text.similarity.LevenshteinDistance#unlimitedCompare(CharSequence,CharSequence); conditional declaration, global effects not closed.\n\n```text\nUNKNOWN(UNKNOWN); 原文回查\n```\n\n"
    }
  ],
  "executionStatus": "NOT_EXECUTED",
  "mappingOrigin": "PROTOCOL_FIXTURE"
}
```
<!-- JTCC_ENVELOPE_END -->
