# Batch Translation Packet: B009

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
{"format":"jtcc-readable-batch-v2","profile":"exact","payload":{"schemaVersion":"jtcc-inline-batch-v1","batch_id":"B009","kind":"test","bindingContentId":"4a45f764cd6c1f6e66d454bb0d76c02d3e9dd38c2a1f6b25a028f07293073064","target_file":"LevenshteinDistanceTest_216d9338a4_test.cj","targetSkeleton":{"text":5},"targetSkeletonSha256":"153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08","c03Signatures":["[method] leven4cj.leven: leven(firstString: String, secondString: String): Int64"],"c03ContentId":"e8070f9129bd842499dd14a1eba8fde9626791d52e71181d09dbc63713545f93","rules":[{"id":"SYNTAX-01","name":"变量、常量与常用字面量","target":"需要再赋值用 var；只绑定一次可用 let；类型写作 name: T。普通 final 不直接改成 const，编译期常量另行判断。"},{"id":"ASSERT-01","name":"标量断言、参数角色与快速失败","target":"基础整数/布尔/普通字符串采用 @Assert(expected, actual)，保留源参数角色；真假断言用 @Assert(condition) 或 @Assert(!condition)。有副作用时先按源顺序求 expected、actual，再比较临时值。"}],"rulesSha256":"a95f01111020f81cedef9fd5d8e895de9d0ba9c99ad069c671c9c08dd61c4e16","fixedHelpers":[],"slots":[{"slot_id":"PROTO_0009","source_member_id":"src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringStringInt()","target_file":"LevenshteinDistanceTest_216d9338a4_test.cj","target_signature":"func method_8(): Unit","fill_slot":"body","fileId":"4338138b7e80aec982d7a8e330c025c8","skeletonHash":"153c505816d23c26cf4cd103c42d553bc810eb1712256f4af1314611851d4f08","required":[{"fragmentId":"Fab2ee28a358dce3c8991","path":"expanded/fragments/Fab2ee28a358dce3c8991/source.java","sha256":"3582399f9a87d984618c256a5f303058c6280fcf0cdb5c2bbcc0509767491056","blockId":"M1"},{"fragmentId":"Fab2ee28a358dce3c8991","path":"delta/fragments/Fab2ee28a358dce3c8991.delta.md","sha256":"a77a0b3653ba2cf21a565f8c757a06d94a8b0b59ad8d51791802ab912c32905c","blockId":"M2"},{"fragmentId":"Fab2ee28a358dce3c8991","path":"delta/details/Fab2ee28a358dce3c8991.required.md","sha256":"193ef60d56c87e6632f3201ebdac9f24776d9af5335de9fada31fe4dcacde1d2","blockId":"M3"}],"extraContext":[]}],"materials":[{"blockId":"M1","type":"source-fragment","nativeContentId":"e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181","sha256":"3582399f9a87d984618c256a5f303058c6280fcf0cdb5c2bbcc0509767491056","bytes":3855,"content":[0]},{"blockId":"M2","type":"semantic-delta","nativeContentId":"e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181","sha256":"a77a0b3653ba2cf21a565f8c757a06d94a8b0b59ad8d51791802ab912c32905c","bytes":9167,"content":[1,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,3]},{"blockId":"M3","type":"required-detail","nativeContentId":"e79ec885595290a8dae1304bc1b910d075a073fd8a37fa70530dde0bf4ac2181","sha256":"193ef60d56c87e6632f3201ebdac9f24776d9af5335de9fada31fe4dcacde1d2","bytes":19603,"content":[4]}],"executionStatus":"NOT_EXECUTED","mappingOrigin":"PROTOCOL_FIXTURE"},"textBytes":[3855,1289,97,312,19603,1208],"policyProjections":[]}
```
<!-- JTCC_ENVELOPE_END -->
<!-- JTCC_TEXT T0 -->
{
        // empty strings
        assertThat(new LevenshteinDistance(0).apply("", "")).isEqualTo(0);
        assertThat(new LevenshteinDistance(8).apply("aaapppp", "")).isEqualTo(7);
        assertThat(new LevenshteinDistance(7).apply("aaapppp", "")).isEqualTo(7);
        assertThat(new LevenshteinDistance(6).apply("aaapppp", "")).isEqualTo(-1);

        // unequal strings, zero threshold
        assertThat(new LevenshteinDistance(0).apply("b", "a")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(0).apply("a", "b")).isEqualTo(-1);

        // equal strings
        assertThat(new LevenshteinDistance(0).apply("aa", "aa")).isEqualTo(0);
        assertThat(new LevenshteinDistance(2).apply("aa", "aa")).isEqualTo(0);

        // same length
        assertThat(new LevenshteinDistance(2).apply("aaa", "bbb")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(3).apply("aaa", "bbb")).isEqualTo(3);

        // big stripe
        assertThat(new LevenshteinDistance(10).apply("aaaaaa", "b")).isEqualTo(6);

        // distance less than threshold
        assertThat(new LevenshteinDistance(8).apply("aaapppp", "b")).isEqualTo(7);
        assertThat(new LevenshteinDistance(4).apply("a", "bbb")).isEqualTo(3);

        // distance equal to threshold
        assertThat(new LevenshteinDistance(7).apply("aaapppp", "b")).isEqualTo(7);
        assertThat(new LevenshteinDistance(3).apply("a", "bbb")).isEqualTo(3);

        // distance greater than threshold
        assertThat(new LevenshteinDistance(2).apply("a", "bbb")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(2).apply("bbb", "a")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(6).apply("aaapppp", "b")).isEqualTo(-1);

        // stripe runs off array, strings not similar
        assertThat(new LevenshteinDistance(1).apply("a", "bbb")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(1).apply("bbb", "a")).isEqualTo(-1);

        // stripe runs off array, strings are similar
        assertThat(new LevenshteinDistance(1).apply("12345", "1234567")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(1).apply("1234567", "12345")).isEqualTo(-1);

        // old getLevenshteinDistance test cases
        assertThat(new LevenshteinDistance(1).apply("frog", "fog")).isEqualTo(1);
        assertThat(new LevenshteinDistance(3).apply("fly", "ant")).isEqualTo(3);
        assertThat(new LevenshteinDistance(7).apply("elephant", "hippo")).isEqualTo(7);
        assertThat(new LevenshteinDistance(6).apply("elephant", "hippo")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(7).apply("hippo", "elephant")).isEqualTo(7);
        assertThat(new LevenshteinDistance(6).apply("hippo", "elephant")).isEqualTo(-1);
        assertThat(new LevenshteinDistance(8).apply("hippo", "zzzzzzzz")).isEqualTo(8);
        assertThat(new LevenshteinDistance(8).apply("zzzzzzzz", "hippo")).isEqualTo(8);
        assertThat(new LevenshteinDistance(1).apply("hello", "hallo")).isEqualTo(1);

        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("frog", "fog")).isEqualTo(1);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("fly", "ant")).isEqualTo(3);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("elephant", "hippo")).isEqualTo(7);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("hippo", "elephant")).isEqualTo(7);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("hippo", "zzzzzzzz")).isEqualTo(8);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("zzzzzzzz", "hippo")).isEqualTo(8);
        assertThat(new LevenshteinDistance(Integer.MAX_VALUE).apply("hello", "hallo")).isEqualTo(1);
        assertThat(new LevenshteinDistance(1).apply("abc", "acb")).isEqualTo(-1);
    }
<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T1 -->
# LevenshteinDistanceTest.java semantic delta

Read expanded/fragments/Fab2ee28a358dce3c8991/source.java first. Static only; JUnit5/5.10.2; release 8 BUILD_MODEL (original build not reproduced).

Context: `public class LevenshteinDistanceTest {`

Member: `@Test
    public void testGetLevenshteinDistance_StringStringInt()`

## Bound declarations

`org.apache.commons.text.similarity.LevenshteinDistance.<init>(java.lang.Integer) -> constructed org.apache.commons.text.similarity.LevenshteinDistance` Site result: `org.apache.commons.text.similarity.LevenshteinDistance`

`org.apache.commons.text.similarity.LevenshteinDistance.apply(java.lang.CharSequence,java.lang.CharSequence) -> java.lang.Integer` Site result: `java.lang.Integer`

## Comparison semantics

AssertJ 3.25.3 direct trusted factory chains only: Integer actual is producer arg0, expected is terminal arg0; null actual fails integer equality and is never zero. isNull requires null. No custom comparator chains are supported.

Unclosed call/constructor/object-equality callbacks may invalidate all currently known reference contents; keep original may-write barriers. No purity, actual outputs, or distinct runtime objects are implied by different call results. Source syntax/order is not an unconditional runtime trace.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T2 -->
Gap: SOURCE_TARGET_NOT_UNIQUELY_RESOLVED unresolved source target. Effects/body remain unknown.


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T3 -->
## Required fallback

FIXTURE_OR_DISCOVERY_BOUNDARY: T8

Read delta/details/Fab2ee28a358dce3c8991.required.md

Evidence, exact per-event states and occurrence mappings: coverage-map.json; Expanded is optional unless listed above. All assertions stay in source; no business result prediction or added assertions.

<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T4 -->
# Required task detail

Only this task is included. Labels name occurrences, not runtime object uniqueness. K=known initial content at invocation; U=unknown; -=not applicable. Statement order is conditional on the indicated region.

## T8 org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringStringInt

源码：src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:3213..7136 (UTF-16)

R1: NORMAL_COMPLETION_ONLY; 区域内潜在顺序，正常完成条件
```text
v1 = new org.apache.commons.text.similarity.LevenshteinDistance(0) *
v2 = v1.apply("", "") * [recv=U; args=-,-]
v3 = org.assertj.core.api.Assertions.assertThat(v2) * [recv=-; args=U]
v4: assert ASSERTJ_INTEGER_EQUALS(expected=0, actual=v2); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v5 = new org.apache.commons.text.similarity.LevenshteinDistance(8) *
v6 = v5.apply("aaapppp", "") * [recv=U; args=-,-]
v7 = org.assertj.core.api.Assertions.assertThat(v6) * [recv=-; args=U]
v8: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v6); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v9 = new org.apache.commons.text.similarity.LevenshteinDistance(7) *
v10 = v9.apply("aaapppp", "") * [recv=U; args=-,-]
v11 = org.assertj.core.api.Assertions.assertThat(v10) * [recv=-; args=U]
v12: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v10); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v13 = new org.apache.commons.text.similarity.LevenshteinDistance(6) *
v14 = v13.apply("aaapppp", "") * [recv=U; args=-,-]
v15 = org.assertj.core.api.Assertions.assertThat(v14) * [recv=-; args=U]
v16 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v17: assert ASSERTJ_INTEGER_EQUALS(expected=v16, actual=v14); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v18 = new org.apache.commons.text.similarity.LevenshteinDistance(0) *
v19 = v18.apply("b", "a") * [recv=U; args=-,-]
v20 = org.assertj.core.api.Assertions.assertThat(v19) * [recv=-; args=U]
v21 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v22: assert ASSERTJ_INTEGER_EQUALS(expected=v21, actual=v19); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v23 = new org.apache.commons.text.similarity.LevenshteinDistance(0) *
v24 = v23.apply("a", "b") * [recv=U; args=-,-]
v25 = org.assertj.core.api.Assertions.assertThat(v24) * [recv=-; args=U]
v26 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v27: assert ASSERTJ_INTEGER_EQUALS(expected=v26, actual=v24); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v28 = new org.apache.commons.text.similarity.LevenshteinDistance(0) *
v29 = v28.apply("aa", "aa") * [recv=U; args=-,-]
v30 = org.assertj.core.api.Assertions.assertThat(v29) * [recv=-; args=U]
v31: assert ASSERTJ_INTEGER_EQUALS(expected=0, actual=v29); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v32 = new org.apache.commons.text.similarity.LevenshteinDistance(2) *
v33 = v32.apply("aa", "aa") * [recv=U; args=-,-]
v34 = org.assertj.core.api.Assertions.assertThat(v33) * [recv=-; args=U]
v35: assert ASSERTJ_INTEGER_EQUALS(expected=0, actual=v33); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v36 = new org.apache.commons.text.similarity.LevenshteinDistance(2) *
v37 = v36.apply("aaa", "bbb") * [recv=U; args=-,-]
v38 = org.assertj.core.api.Assertions.assertThat(v37) * [recv=-; args=U]
v39 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v40: assert ASSERTJ_INTEGER_EQUALS(expected=v39, actual=v37); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v41 = new org.apache.commons.text.similarity.LevenshteinDistance(3) *
v42 = v41.apply("aaa", "bbb") * [recv=U; args=-,-]
v43 = org.assertj.core.api.Assertions.assertThat(v42) * [recv=-; args=U]
v44: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v42); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v45 = new org.apache.commons.text.similarity.LevenshteinDistance(10) *
v46 = v45.apply("aaaaaa", "b") * [recv=U; args=-,-]
v47 = org.assertj.core.api.Assertions.assertThat(v46) * [recv=-; args=U]
v48: assert ASSERTJ_INTEGER_EQUALS(expected=6, actual=v46); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v49 = new org.apache.commons.text.similarity.LevenshteinDistance(8) *
v50 = v49.apply("aaapppp", "b") * [recv=U; args=-,-]
v51 = org.assertj.core.api.Assertions.assertThat(v50) * [recv=-; args=U]
v52: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v50); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v53 = new org.apache.commons.text.similarity.LevenshteinDistance(4) *
v54 = v53.apply("a", "bbb") * [recv=U; args=-,-]
v55 = org.assertj.core.api.Assertions.assertThat(v54) * [recv=-; args=U]
v56: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v54); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v57 = new org.apache.commons.text.similarity.LevenshteinDistance(7) *
v58 = v57.apply("aaapppp", "b") * [recv=U; args=-,-]
v59 = org.assertj.core.api.Assertions.assertThat(v58) * [recv=-; args=U]
v60: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v58); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v61 = new org.apache.commons.text.similarity.LevenshteinDistance(3) *
v62 = v61.apply("a", "bbb") * [recv=U; args=-,-]
v63 = org.assertj.core.api.Assertions.assertThat(v62) * [recv=-; args=U]
v64: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v62); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v65 = new org.apache.commons.text.similarity.LevenshteinDistance(2) *
v66 = v65.apply("a", "bbb") * [recv=U; args=-,-]
v67 = org.assertj.core.api.Assertions.assertThat(v66) * [recv=-; args=U]
v68 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v69: assert ASSERTJ_INTEGER_EQUALS(expected=v68, actual=v66); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v70 = new org.apache.commons.text.similarity.LevenshteinDistance(2) *
v71 = v70.apply("bbb", "a") * [recv=U; args=-,-]
v72 = org.assertj.core.api.Assertions.assertThat(v71) * [recv=-; args=U]
v73 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v74: assert ASSERTJ_INTEGER_EQUALS(expected=v73, actual=v71); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v75 = new org.apache.commons.text.similarity.LevenshteinDistance(6) *
v76 = v75.apply("aaapppp", "b") * [recv=U; args=-,-]
v77 = org.assertj.core.api.Assertions.assertThat(v76) * [recv=-; args=U]
v78 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v79: assert ASSERTJ_INTEGER_EQUALS(expected=v78, actual=v76); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v80 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v81 = v80.apply("a", "bbb") * [recv=U; args=-,-]
v82 = org.assertj.core.api.Assertions.assertThat(v81) * [recv=-; args=U]
v83 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v84: assert ASSERTJ_INTEGER_EQUALS(expected=v83, actual=v81); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v85 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v86 = v85.apply("bbb", "a") * [recv=U; args=-,-]
v87 = org.assertj.core.api.Assertions.assertThat(v86) * [recv=-; args=U]
v88 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v89: assert ASSERTJ_INTEGER_EQUALS(expected=v88, actual=v86); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v90 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v91 = v90.apply("12345", "1234567") * [recv=U; args=-,-]
v92 = org.assertj.core.api.Assertions.assertThat(v91) * [recv=-; args=U]
v93 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v94: assert ASSERTJ_INTEGER_EQUALS(expected=v93, actual=v91); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v95 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v96 = v95.apply("1234567", "12345") * [recv=U; args=-,-]
v97 = org.assertj.core.api.Assertions.assertThat(v96) * [recv=-; args=U]
v98 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v99: assert ASSERTJ_INTEGER_EQUALS(expected=v98, actual=v96); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v100 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v101 = v100.apply("frog", "fog") * [recv=U; args=-,-]
v102 = org.assertj.core.api.Assertions.assertThat(v101) * [recv=-; args=U]
v103: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v101); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v104 = new org.apache.commons.text.similarity.LevenshteinDistance(3) *
v105 = v104.apply("fly", "ant") * [recv=U; args=-,-]
v106 = org.assertj.core.api.Assertions.assertThat(v105) * [recv=-; args=U]
v107: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v105); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v108 = new org.apache.commons.text.similarity.LevenshteinDistance(7) *
v109 = v108.apply("elephant", "hippo") * [recv=U; args=-,-]
v110 = org.assertj.core.api.Assertions.assertThat(v109) * [recv=-; args=U]
v111: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v109); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v112 = new org.apache.commons.text.similarity.LevenshteinDistance(6) *
v113 = v112.apply("elephant", "hippo") * [recv=U; args=-,-]
v114 = org.assertj.core.api.Assertions.assertThat(v113) * [recv=-; args=U]
v115 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v116: assert ASSERTJ_INTEGER_EQUALS(expected=v115, actual=v113); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v117 = new org.apache.commons.text.similarity.LevenshteinDistance(7) *
v118 = v117.apply("hippo", "elephant") * [recv=U; args=-,-]
v119 = org.assertj.core.api.Assertions.assertThat(v118) * [recv=-; args=U]
v120: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v118); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v121 = new org.apache.commons.text.similarity.LevenshteinDistance(6) *
v122 = v121.apply("hippo", "elephant") * [recv=U; args=-,-]
v123 = org.assertj.core.api.Assertions.assertThat(v122) * [recv=-; args=U]
v124 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v125: assert ASSERTJ_INTEGER_EQUALS(expected=v124, actual=v122); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v126 = new org.apache.commons.text.similarity.LevenshteinDistance(8) *
v127 = v126.apply("hippo", "zzzzzzzz") * [recv=U; args=-,-]
v128 = org.assertj.core.api.Assertions.assertThat(v127) * [recv=-; args=U]
v129: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v127); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v130 = new org.apache.commons.text.similarity.LevenshteinDistance(8) *
v131 = v130.apply("zzzzzzzz", "hippo") * [recv=U; args=-,-]
v132 = org.assertj.core.api.Assertions.assertThat(v131) * [recv=-; args=U]
v133: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v131); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v134 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v135 = v134.apply("hello", "hallo") * [recv=U; args=-,-]
v136 = org.assertj.core.api.Assertions.assertThat(v135) * [recv=-; args=U]
v137: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v135); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v138 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v139 = new org.apache.commons.text.similarity.LevenshteinDistance(v138) *
v140 = v139.apply("frog", "fog") * [recv=U; args=-,-]
v141 = org.assertj.core.api.Assertions.assertThat(v140) * [recv=-; args=U]
v142: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v140); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v143 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v144 = new org.apache.commons.text.similarity.LevenshteinDistance(v143) *
v145 = v144.apply("fly", "ant") * [recv=U; args=-,-]
v146 = org.assertj.core.api.Assertions.assertThat(v145) * [recv=-; args=U]
v147: assert ASSERTJ_INTEGER_EQUALS(expected=3, actual=v145); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v148 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v149 = new org.apache.commons.text.similarity.LevenshteinDistance(v148) *
v150 = v149.apply("elephant", "hippo") * [recv=U; args=-,-]
v151 = org.assertj.core.api.Assertions.assertThat(v150) * [recv=-; args=U]
v152: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v150); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v153 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v154 = new org.apache.commons.text.similarity.LevenshteinDistance(v153) *
v155 = v154.apply("hippo", "elephant") * [recv=U; args=-,-]
v156 = org.assertj.core.api.Assertions.assertThat(v155) * [recv=-; args=U]
v157: assert ASSERTJ_INTEGER_EQUALS(expected=7, actual=v155); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v158 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v159 = new org.apache.commons.text.similarity.LevenshteinDistance(v158) *
v160 = v159.apply("hippo", "zzzzzzzz") * [recv=U; args=-,-]
v161 = org.assertj.core.api.Assertions.assertThat(v160) * [recv=-; args=U]
v162: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v160); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v163 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v164 = new org.apache.commons.text.similarity.LevenshteinDistance(v163) *
v165 = v164.apply("zzzzzzzz", "hippo") * [recv=U; args=-,-]
v166 = org.assertj.core.api.Assertions.assertThat(v165) * [recv=-; args=U]
v167: assert ASSERTJ_INTEGER_EQUALS(expected=8, actual=v165); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v168 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v169 = new org.apache.commons.text.similarity.LevenshteinDistance(v168) *
v170 = v169.apply("hello", "hallo") * [recv=U; args=-,-]
v171 = org.assertj.core.api.Assertions.assertThat(v170) * [recv=-; args=U]
v172: assert ASSERTJ_INTEGER_EQUALS(expected=1, actual=v170); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
v173 = new org.apache.commons.text.similarity.LevenshteinDistance(1) *
v174 = v173.apply("abc", "acb") * [recv=U; args=-,-]
v175 = org.assertj.core.api.Assertions.assertThat(v174) * [recv=-; args=U]
v176 = SYMBOLIC(EXPRESSION_NOT_EVALUATED)
v177: assert ASSERTJ_INTEGER_EQUALS(expected=v176, actual=v174); {"actualNullPolicy": "FAIL_NOT_ZERO", "direction": "ACTUAL_TO_EXPECTED", "kind": "ASSERTJ_INTEGER_EQUALS", "strategy": "DIRECT_FACTORY_DEFAULT_INTEGER_COMPARISON"} [recv=U; args=-]
```

潜在修改（非实际执行/修改证明）：
- UNKNOWN_CALL_OR_CONSTRUCTOR / INVALIDATE_ALL_KNOWN_REFERENCES：v1, v2, v3, v5, v6, v7, v9, v10, v11, v13, v14, v15, v18, v19, v20, v23, v24, v25, v28, v29, v30, v32, v33, v34, v36, v37, v38, v41, v42, v43, v45, v46, v47, v49, v50, v51, v53, v54, v55, v57, v58, v59, v61, v62, v63, v65, v66, v67, v70, v71, v72, v75, v76, v77, v80, v81, v82, v85, v86, v87, v90, v91, v92, v95, v96, v97, v100, v101, v102, v104, v105, v106, v108, v109, v110, v112, v113, v114, v117, v118, v119, v121, v122, v123, v126, v127, v128, v130, v131, v132, v134, v135, v136, v139, v140, v141, v144, v145, v146, v149, v150, v151, v154, v155, v156, v159, v160, v161, v164, v165, v166, v169, v170, v171, v173, v174, v175
- gap MAY_WRITE_BARRIER ×117: UNKNOWN_CALL_OR_CONSTRUCTOR; src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java:3329..3355 (UTF-16)
- 发现边界：JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED


<!-- JTCC_TEXT_END -->
<!-- JTCC_TEXT T5 -->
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
