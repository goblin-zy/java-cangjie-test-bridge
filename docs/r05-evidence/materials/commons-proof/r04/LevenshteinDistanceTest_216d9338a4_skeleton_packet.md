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
- target_package: `leven4cj`
- target_file: `LevenshteinDistanceTest_216d9338a4_test.cj`
- source_members_file: `02-java-skeleton/members.json`

## 目标仓颉业务公开签名（C03）
- [method] leven4cj.leven: leven(firstString: String, secondString: String): Int64

## 本文件源成员清单（必须全部出现在 member_mapping 中）
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#field:UNLIMITED_DISTANCE` | kind=field | role=field | has_body=False | has_init=True
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testApplyThrowsIllegalArgumentExceptionAndCreatesLevenshteinDistanceTakingInteger()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testConstructorWithNegativeThreshold()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNull()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNullInt()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringString()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringStringInt()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetThresholdDirectlyAfterObjectInstantiation()` | kind=method | role=test | has_body=True | has_init=False

## Java 测试骨架源码（src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java）
```java
/*
 * Licensed to the Apache Software Foundation (ASF) under one or more
 * contributor license agreements.  See the NOTICE file distributed with
 * this work for additional information regarding copyright ownership.
 * The ASF licenses this file to You under the Apache License, Version 2.0
 * (the "License"); you may not use this file except in compliance with
 * the License.  You may obtain a copy of the License at
 *
 *      http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */
package org.apache.commons.text.similarity;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;

import org.junit.jupiter.api.Test;

/**
 * Tests {@link LevenshteinDistance}.
 */
public class LevenshteinDistanceTest {

    private static final LevenshteinDistance UNLIMITED_DISTANCE = new LevenshteinDistance();

    @Test
    public void testApplyThrowsIllegalArgumentExceptionAndCreatesLevenshteinDistanceTakingInteger() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testConstructorWithNegativeThreshold() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_NullString() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_NullStringInt() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_StringNull() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_StringNullInt() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_StringString() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetLevenshteinDistance_StringStringInt() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testGetThresholdDirectlyAfterObjectInstantiation() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

}
```

## JTCC 骨架辅助上下文（不提供第二份 Java 骨架）

来源：files/4338138b7e80aec982d7a8e330c025c8/skeleton-context.md; SHA256=953959e64a7c833c6f78bab35ff97fae425bcc414b59e3a445d508c0aea20a60

# JTCC 骨架翻译辅助上下文

src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java

权威 Java 骨架由团队提取器另行提供。这里只补充源声明证据，不提供第二份骨架或目标 API。
静态分析：初始化值、顺序、fixture 执行、运行实例和效果均未经执行验证；reference/boxed 的 null 可能性不作收窄。

框架/断言库身份：org.assertj:assertj-core/3.25.3; org.junit.jupiter:junit-jupiter-api/5.10.2

## org.apache.commons.text.similarity.LevenshteinDistanceTest
源角色：TYPE; 外部角色：None; 冲突：False
声明修饰符：public
源锚点：{"end": 1135, "start": 1097, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
声明原文回退（语法已知；完整类型绑定/执行语义 UNKNOWN）：
```java
public class LevenshteinDistanceTest {
```

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullString()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 1706, "start": 1643, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=083b5977f7a145552f0db4d76a237d7f
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=d42f2b555fe9e06a63f42c6161682581

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNull()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 2069, "start": 2006, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=17f34d8999eeccd72c68642adc8877eb
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=93d32adcf12ae149514e77c7e5757b0a

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetThresholdDirectlyAfterObjectInstantiation()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 7218, "start": 7144, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=4dd5f57cc86ef1cb60b599a16e04cfe5
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=9227bb076f33cd10c989f89671da7ca1

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testApplyThrowsIllegalArgumentExceptionAndCreatesLevenshteinDistanceTakingInteger()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 1346, "start": 1239, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=2b8e5f956b862be5cdcd90a8e6bb9e3e
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=93f29c880021ee8bc4c94676203d7845

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testConstructorWithNegativeThreshold()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 1534, "start": 1472, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=06ec8ed1dbee567f6e454c98d052fff4
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=cbffda910d51a34d7d701d30e2cbb014

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#field:UNLIMITED_DISTANCE
源角色：FIELD; 外部角色：field; 冲突：False
声明修饰符：private static final
源锚点：{"end": 1205, "start": 1143, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- FIELD_TYPE: org.apache.commons.text.similarity.LevenshteinDistance; COMPILER_BOUND; origin=SOURCE; edge=fdf382c8345b32ce37d6fc3644576067
初始化表达式独立片段：F21b5dbae0aa53d1fc86a；不推断运行值。

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringString()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 2434, "start": 2369, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=1476862dadb3150b445f53ad6cd9c3a0
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=8e3a2c1b5c98499449bdedc8eb406eab

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringStringInt()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 3281, "start": 3213, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=7a3bc6d29cf165af23fc3e4bd41897c4
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=8b5c493fe98a38f998ccca6de284f18f

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_NullStringInt()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 1889, "start": 1823, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=cc764bb12193fb46093279c5befdd674
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=f6edf8e85da45f5dfbc0c4f8fa981be9

## src/test/java/org/apache/commons/text/similarity/LevenshteinDistanceTest.java::org.apache.commons.text.similarity.LevenshteinDistanceTest#testGetLevenshteinDistance_StringNullInt()
源角色：TEST_DECLARATION_CONFIRMED; 外部角色：test; 冲突：False
声明修饰符：public
源锚点：{"end": 2252, "start": 2186, "unit": "utf16"}; sourceHash=079618b994dae7cca4bea1281868f0811e5eb8515f47c2fb5cb6e3b4c5da2451
- TYPE_USE: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=9532ca1d2d2cc3aacda5707939ac18b3
- ANNOTATION: org.junit.jupiter.api.Test; COMPILER_BOUND; origin=ARTIFACT; edge=b77b09e3a8e974841399842afafa0d9a

发现/框架边界（完整保留）：
[{"classId": "0a0f66c4bb6e13e45db775a51759f419", "code": "JUPITER_DIRECT_DECLARATIONS_ONLY; RUNTIME_EXTENSIONS_AND_INITIALIZATION_NOT_EXECUTED"}]
未确认/未支持声明：
{}

测试行为契约与业务方法正文在片段材料中，不在此处展开。


## 已选转换规则
[{"id": "SYNTAX-01", "name": "变量、常量与常用字面量", "target": "需要再赋值用 var；只绑定一次可用 let；类型写作 name: T。普通 final 不直接改成 const，编译期常量另行判断。"}, {"id": "ASSERT-01", "name": "标量断言、参数角色与快速失败", "target": "基础整数/布尔/普通字符串采用 @Assert(expected, actual)，保留源参数角色；真假断言用 @Assert(condition) 或 @Assert(!condition)。有副作用时先按源顺序求 expected、actual，再比较临时值。"}, {"id": "SYNTAX-02", "name": "测试中的条件与循环", "target": "保留 if/else、while；遍历写 for (item in items)，确定上界且无特殊更新时可用 0..size；保留循环中的操作和断言。"}]
