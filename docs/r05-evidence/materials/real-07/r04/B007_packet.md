# Batch Translation Packet: B007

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
  "batch_id": "B007",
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
      "slot_id": "PROTO_0007",
      "source_member_id": "src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNullInt()",
      "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
      "target_signature": "func method_6(): Unit",
      "fill_slot": "body",
      "fileId": "4338138b7e80aec982d7a8e330c025c8",
      "skeletonHash": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
      "required": [
        {
          "fragmentId": "Fa3f5843e7451263e594a",
          "path": "expanded/fragments/Fa3f5843e7451263e594a/source.java",
          "sha256": "33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9",
          "blockId": "M1"
        },
        {
          "fragmentId": "Fa3f5843e7451263e594a",
          "path": "delta/fragments/Fa3f5843e7451263e594a.delta.md",
          "sha256": "fdfba3b9597e65ab70850c30848a5d27580e19467027f15b736ccb24255ed3c2",
          "blockId": "M2"
        },
        {
          "fragmentId": "Fa3f5843e7451263e594a",
          "path": "delta/details/Fa3f5843e7451263e594a.required.md",
          "sha256": "807a4e303f0c0df710ac34c82d23d5b1dcb492c59af5e76fafce6c57f8853f5c",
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
      "sha256": "33624a84cdb0cf62d83cf30f9738f10e3cafb7bec089da96dceb2533e7453ea9",
      "bytes": 109,
      "content": "{\r\n        assertThatIllegalArgumentException().isThrownBy(() -> UNLIMITED_DISTANCE.apply(\"a\", null));\r\n    }"
    },
    {
      "blockId": "M2",
      "type": "semantic-delta",
      "nativeContentId": "e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181",
      "sha256": "fdfba3b9597e65ab70850c30848a5d27580e19467027f15b736ccb24255ed3c2",
      "bytes": 1986,
      "content": "# LevenshteinDistanceTest.java semantic delta\n\nRead expanded/fragments/Fa3f5843e7451263e594a/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).\n\nContext: `public class LevenshteinDistanceTest {`\n\nMember: `@Test\r\n    public void testGetLevenshteinDistance_StringNullInt()`\n\n## Bound declarations\n\n`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`\n\n`org.apache.commons.text.similarity.LevenshteinDistanceTest.UNLIMITED_DISTANCE -> org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`\n\n## Comparison semantics\n\nAssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.\n\nException java.lang.IllegalArgumentException matches INSTANCE_OF_INCLUDING_SUBTYPES. Callable body remains DEFERRED; conditional trigger: IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE. User code may write or throw; NOT_EXECUTED.\n\nUnclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.\n\nGap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.\n\n## Required fallback\n\nPARTIAL_OR_DEFERRED_REGION: T6; NON_POLICY_TEST_GAP: T6; FIXTURE_OR_DISCOVERY_BOUNDARY: T6\n\nRead delta/details/Fa3f5843e7451263e594a.required.md\n\nEvidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.\n"
    },
    {
      "blockId": "M3",
      "type": "required-detail",
      "nativeContentId": "e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181",
      "sha256": "807a4e303f0c0df710ac34c82d23d5b1dcb492c59af5e76fafce6c57f8853f5c",
      "bytes": 2457,
      "content": "# Required task detail\n\nOnly this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.\n\n## T6 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNullInt\n\n源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2186..2361 (UTF-16)\n\nR1: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件\n```text\nv1 = org.assertj.core.api.Assertions.assertThatIllegalArgumentException() *\nv2 = SYMBOLIC(DEFERRED_TARGET_NOT_INVOKED)\nv3: assert ASSERTJ_THROWS(callable=v2); {\"deferredInvocationLinks\": [{\"bodyNodeId\": \"ac65666cf049b6e9dcabe541980b387e\", \"callableExprId\": \"446d2114645faaa6a94b64164e3ac158\", \"deferredRegionId\": \"af8a5bc65d8bf1a0dc6cffdd45168d74\", \"effects\": \"USER_CODE_MAY_WRITE_OR_THROW; NOT_CLOSED\", \"executionStatus\": \"NOT_EXECUTED\", \"terminalEventId\": \"a2e28bb5e82f183f9a51fa8d8820616b\", \"trigger\": \"IF_ASSERTION_TERMINAL_IS_REACHED_AND_FRAMEWORK_INVOKES_CALLABLE\"}], \"expectedExceptionType\": \"java.lang.IllegalArgumentException\", \"kind\": \"ASSERTJ_THROWS\", \"matching\": \"INSTANCE_OF_INCLUDING_SUBTYPES\"} * [recv=U; args=-]\n```\n\n\nR2: DEFERRED_INVOCATION_NOT_ESTABLISHED; 区域内潜在顺序，正常完成条件\n```text\nv4 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv5 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv6 = UNKNOWN(DEFERRED_OR_UNSUPPORTED_REGION)\nv7 = v4.apply(v5, v6) *\n```\n\n潜在修改（非实际执行/修改证明）：\n- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v1\n- ASSERTION_USER_CALLBACK / INVALIDATE_ALL_KNOWN_REFERENCES：v3\n- REGION_EFFECT_UNKNOWN / INVALIDATE_ALL_KNOWN_REFERENCES：v7\n- gap MAY_WRITE_BARRIER ×1: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2263..2299 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: ASSERTION_USER_CALLBACK; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2263..2353 (UTF-16)\n- gap DEFERRED_ENTRY_UNKNOWN ×1; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2311..2352 (UTF-16)\n- gap MAY_WRITE_BARRIER ×1: REGION_EFFECT_UNKNOWN; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:2317..2352 (UTF-16)\n- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED\n\n"
    }
  ],
  "executionStatus": "NOT_EXECUTED",
  "mappingOrigin": "PROTOCOL_FIXTURE"
}
```
<!-- JTCC_ENVELOPE_END -->
