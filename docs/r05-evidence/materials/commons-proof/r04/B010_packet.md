# Batch Translation Packet: B010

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
  "batch_id": "B010",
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
    }
  ],
  "rulesSha256": "a95f01111020f81cedef9fd5d8e895de9d0ba9c99ad069c671c9c08dd61c4e16",
  "fixedHelpers": [],
  "slots": [
    {
      "slot_id": "PROTO_0010",
      "source_member_id": "src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetThresholdDirectlyAfterObjectInstantiation()",
      "target_file": "LevenshteinDistanceTest_216d9338a4_test.cj",
      "target_signature": "func method_9(): Unit",
      "fill_slot": "body",
      "fileId": "4338138b7e80aec982d7a8e330c025c8",
      "skeletonHash": "153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08",
      "required": [
        {
          "fragmentId": "F50e054e5878fd0ae8fda",
          "path": "expanded/fragments/F50e054e5878fd0ae8fda/source.java",
          "sha256": "db8de29eda7b2cf9d08f3a9f28d63092e85f6dc57b19435ab2a6daedc824eaeb",
          "blockId": "M1"
        },
        {
          "fragmentId": "F50e054e5878fd0ae8fda",
          "path": "delta/fragments/F50e054e5878fd0ae8fda.delta.md",
          "sha256": "6c98b5d226fc74e7ae9bb4f8917c1f6bada145f4b171ec40b061fe7b9918c0b2",
          "blockId": "M2"
        },
        {
          "fragmentId": "F50e054e5878fd0ae8fda",
          "path": "delta/details/F50e054e5878fd0ae8fda.required.md",
          "sha256": "ea52194508a2fd322653a12345159cc153469b9c80d74ff362df7bd213f7c068",
          "blockId": "M3"
        },
        {
          "fragmentId": "F50e054e5878fd0ae8fda",
          "path": "delta/details/F50e054e5878fd0ae8fda-9de4a15beaf3df54b583b0a4bb6e44b4.java",
          "sha256": "2bdb36270395c465305ee2a65539ea590b691db84520750d9a7aef29fc77ebb8",
          "blockId": "M4"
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
      "sha256": "db8de29eda7b2cf9d08f3a9f28d63092e85f6dc57b19435ab2a6daedc824eaeb",
      "bytes": 80,
      "content": "{\r\n        assertThat(new LevenshteinDistance().getThreshold()).isNull();\r\n    }"
    },
    {
      "blockId": "M2",
      "type": "semantic-delta",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "6c98b5d226fc74e7ae9bb4f8917c1f6bada145f4b171ec40b061fe7b9918c0b2",
      "bytes": 2477,
      "content": "# LevenshteinDistanceTest.java semantic delta\n\nRead expanded/fragments/F50e054e5878fd0ae8fda/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).\n\nContext: `public class LevenshteinDistanceTest {`\n\nMember: `@Test\r\n    public void testGetThresholdDirectlyAfterObjectInstantiation()`\n\n## Bound declarations\n\n`org.apache.commons.text.similarity.LevenshteinDistance.<init>() -> constructed org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`\n\n`org.apache.commons.text.similarity.LevenshteinDistance.getThreshold() -> java.lang.Integer` Site result: `java.lang.Integer`\n\n## Comparison semantics\n\nBusiness application proofs permit captured static declaration relations only, never runtime equivalence. A source call must be reached in its body; deferred calls additionally require their original assertion trigger. Initialization, implicit conversions, dispatch and global effects remain unclosed; required source fallback stays mandatory.\n\nAssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.\n\n## Conditional implementation facts\n\nDeclared implementations only; overrides not excluded. Implicit equals applies to normally constructed expected objects only if comparison is reached; it is not an extra execution event.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#<init>() -> constructor`: unsupported body; required source/detail fallback.\n\n- `org.apache.commons.text.similarity.LevenshteinDistance#getThreshold() -> Integer`: `return this.threshold;`\n\nUnclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.\n\n## Required fallback\n\nFIXTURE_OR_DISCOVERY_BOUNDARY: T9; UNSUPPORTED_BUSINESS_BODY\n\nRead delta/details/F50e054e5878fd0ae8fda.required.md\n\nRead delta/details/F50e054e5878fd0ae8fda-9de4a15beaf3df54b583b0a4bb6e44b4.java\n\nEvidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.\n"
    },
    {
      "blockId": "M3",
      "type": "required-detail",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "ea52194508a2fd322653a12345159cc153469b9c80d74ff362df7bd213f7c068",
      "bytes": 1788,
      "content": "# Required task detail\n\nOnly this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.\n\n## T9 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetThresholdDirectlyAfterObjectInstantiation\n\n源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:7144..7298 (UTF-16)\n\nR1: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件\n```text\nv1 = new org.apache.commons.text.similarity.LevenshteinDistance() * [S1:条件] [CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE; IF_SOURCE_CALL_IS_REACHED_IN_BODY]\nv2 = v1.getThreshold() * [recv=U; args=] [S4:条件] [CAPTURED_STATIC_DECLARATION_RELATIONS_ONLY; NOT_RUNTIME_EQUIVALENCE; IF_SOURCE_CALL_IS_REACHED_IN_BODY]\nv3 = org.assertj.core.api.Assertions.assertThat(v2) * [recv=-; args=U]\nv4: assert ASSERTJ_IS_NULL(actual=v2); {\"actualNullPolicy\": \"MUST_BE_NULL\", \"kind\": \"ASSERTJ_IS_NULL\"} [recv=U; args=]\n```\n\n潜在修改（非实际执行/修改证明）：\n- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v1, v2, v3\n- gap MAY_WRITE_BARRIER ×3: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:7240..7265 (UTF-16)\n- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED\n\n\nS1 org.apache.commons.text.similarity.LevenshteinDistance#<init>(); conditional declaration, global effects not closed.\n\n```text\nUNKNOWN(UNKNOWN); 原文回查\n```\n\n\nS4 org.apache.commons.text.similarity.LevenshteinDistance#getThreshold(); conditional declaration, global effects not closed.\n\n```text\nreturn this.threshold\n```\n\n"
    },
    {
      "blockId": "M4",
      "type": "business-source-fallback",
      "nativeContentId": "ce0c8205caf74e366aafdfbf592be846f43f6a259ba5eca62b7fa3b746e84423",
      "sha256": "2bdb36270395c465305ee2a65539ea590b691db84520750d9a7aef29fc77ebb8",
      "bytes": 29,
      "content": "{\r\n        this(null);\r\n    }"
    }
  ],
  "executionStatus": "NOT_EXECUTED",
  "mappingOrigin": "PROTOCOL_FIXTURE"
}
```
<!-- JTCC_ENVELOPE_END -->
