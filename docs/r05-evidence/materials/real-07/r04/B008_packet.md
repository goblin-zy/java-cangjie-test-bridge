# Batch Translation Packet: B008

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
  "batch_id": "B008",
  "kind": "test",
  "bindingContentId": "4a45f764cd6c1f6e66d454bb0d76c02d3e9dd38c2a1f6b25a028f07293073064",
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
    }
  ],
  "rulesSha256": "a95f01111020f81cedef9fd5d8e895de9d0ba9c99ad069c671c9c08dd61c4e16",
  "fixedHelpers": [],
  "slots": [
    {
      "slot_id": "PROTO_0008",
      "source_member_id": "src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringString()",
      "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
      "target_signature": "func method_7(): Unit",
      "fill_slot": "body",
      "fileId": "4338138b7e80aec982d7a8e330c025c8",
      "skeletonHash": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
      "required": [
        {
          "fragmentId": "F5961bbf706716db0369a",
          "path": "expanded/fragments/F5961bbf706716db0369a/source.java",
          "sha256": "766b8e467e39f06843b868cc6d07f3f491cc4cbca628afdbf9a8ecdfd2723a03",
          "blockId": "M1"
        },
        {
          "fragmentId": "F5961bbf706716db0369a",
          "path": "delta/fragments/F5961bbf706716db0369a.delta.md",
          "sha256": "dda6ea4643a3c0a640d2504f338985d54298ce2e483789f090d85608317406d2",
          "blockId": "M2"
        },
        {
          "fragmentId": "F5961bbf706716db0369a",
          "path": "delta/details/F5961bbf706716db0369a.required.md",
          "sha256": "d805a7ffe331a44663870d41a5cd2b80782f7295019b43b2240bd30cb01fc847",
          "blockId": "M3"
        }
      ],
      "extraContext": []
    }
  ],
  "materials": [
    {
      "blockId": "M1",
      "type": "source-fragment",
      "nativeContentId": "e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181",
      "sha256": "766b8e467e39f06843b868cc6d07f3f491cc4cbca628afdbf9a8ecdfd2723a03",
      "bytes": 771,
      "content": "{\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"\", \"\")).isEqualTo(0);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"\", \"a\")).isEqualTo(1);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"aaapppp\", \"\")).isEqualTo(7);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"frog\", \"fog\")).isEqualTo(1);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"fly\", \"ant\")).isEqualTo(3);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"elephant\", \"hippo\")).isEqualTo(7);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"hippo\", \"elephant\")).isEqualTo(7);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"hippo\", \"zzzzzzzz\")).isEqualTo(8);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"zzzzzzzz\", \"hippo\")).isEqualTo(8);\r\n        assertThat(UNLIMITED_DISTANCE.apply(\"hello\", \"hallo\")).isEqualTo(1);\r\n    }"
    },
    {
      "blockId": "M2",
      "type": "semantic-delta",
      "nativeContentId": "e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181",
      "sha256": "dda6ea4643a3c0a640d2504f338985d54298ce2e483789f090d85608317406d2",
      "bytes": 2578,
      "content": "# LevenshteinDistanceTest.java semantic delta\n\nRead expanded/fragments/F5961bbf706716db0369a/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).\n\nContext: `public class LevenshteinDistanceTest {`\n\nMember: `@Test\r\n    public void testGetLevenshteinDistance_StringString()`\n\n## Bound declarations\n\n`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`\n\n`org.apache.commons.text.similarity.LevenshteinDistanceTest.UNLIMITED_DISTANCE -> org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`\n\n## Comparison semantics\n\nAssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.\n\nUnclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\n## Required fallback\n\nNON_POLICY_TEST_GAP: T7; FIXTURE_OR_DISCOVERY_BOUNDARY: T7\n\nRead delta/details/F5961bbf706716db0369a.required.md\n\nEvidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.\n"
    },
    {
      "blockId": "M3",
      "type": "required-detail",
      "nativeContentId": "e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181",
      "sha256": "d805a7ffe331a44663870d41a5cd2b80782f7295019b43b2240bd30cb01fc847",
      "bytes": 5048,
      "content": "# Required task detail\n\nOnly this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.\n\n## T7 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringString\n\n源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2369..3205 (UTF-16)\n\nR1: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件\n```text\nv1 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv2 = v1.apply(\"\", \"\") *\nv3 = org.assertj.core.api.Assertions.assertThat(v2) * [recv=-; args=U]\nv4: assert ASSERTJ_INTEGER_EQUALS(expected=0, actual=v2); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv5 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv6 = v5.apply(\"\", \"a\") *\nv7 = org.assertj.core.api.Assertions.assertThat(v6) * [recv=-; args=U]\nv8: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v6); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv9 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv10 = v9.apply(\"aaapppp\", \"\") *\nv11 = org.assertj.core.api.Assertions.assertThat(v10) * [recv=-; args=U]\nv12: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v10); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv13 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv14 = v13.apply(\"frog\", \"fog\") *\nv15 = org.assertj.core.api.Assertions.assertThat(v14) * [recv=-; args=U]\nv16: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v14); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv17 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv18 = v17.apply(\"fly\", \"ant\") *\nv19 = org.assertj.core.api.Assertions.assertThat(v18) * [recv=-; args=U]\nv20: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v18); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv21 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv22 = v21.apply(\"elephant\", \"hippo\") *\nv23 = org.assertj.core.api.Assertions.assertThat(v22) * [recv=-; args=U]\nv24: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v22); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv25 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv26 = v25.apply(\"hippo\", \"elephant\") *\nv27 = org.assertj.core.api.Assertions.assertThat(v26) * [recv=-; args=U]\nv28: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v26); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv29 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv30 = v29.apply(\"hippo\", \"zzzzzzzz\") *\nv31 = org.assertj.core.api.Assertions.assertThat(v30) * [recv=-; args=U]\nv32: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v30); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv33 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv34 = v33.apply(\"zzzzzzzz\", \"hippo\") *\nv35 = org.assertj.core.api.Assertions.assertThat(v34) * [recv=-; args=U]\nv36: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v34); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\nv37 = UNKNOWN(NO_REACHING_LOCAL_DEFINITION)\nv38 = v37.apply(\"hello\", \"hallo\") *\nv39 = org.assertj.core.api.Assertions.assertThat(v38) * [recv=-; args=U]\nv40: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v38); {\"actualNullPolicy\": \"FAIL_NOT_ZERO\", \"direction\": \"ACTUAL_TO_EXPECTED\", \"kind\": \"ASSERTJ_INTEGER_EQUALS\", \"strategy\": \"DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON\"} [recv=U; args=-]\n```\n\n潜在修改（非实际执行/修改证明）：\n- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v2, v3, v6, v7, v10, v11, v14, v15, v18, v19, v22, v23, v26, v27, v30, v31, v34, v35, v38, v39\n- gap UNKNOWN_LOCAL_FIELD_OR_ENTRY ×10; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2456..2474 (UTF-16)\n- gap MAY_WRITE_BARRIER ×20: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2456..2488 (UTF-16)\n- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED\n\n"
    }
  ],
  "executionStatus": "NOT_EXECUTED",
  "mappingOrigin": "PROTOCOL_FIXTURE"
}
```
<!-- JTCC_ENVELOPE_END -->
