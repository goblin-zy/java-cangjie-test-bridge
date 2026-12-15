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
- target_package: `caverphone`
- target_file: `Caverphone2Test_test.cj`
- slot_prefix: `C002_`（本文件全部 slot_id 从此前缀开始）
- source_members_file: `02-java-skeleton/members.json`

## 目标仓颉业务公开签名（C03）
- [method] caverphone.replaceString: replaceString(word: String, regex: String, targetStr: String): String
- [method] caverphone.caverphone: caverphone(word: String): String

## 唯一的目标业务实现文件 caverphone.cj
将源码和注释作为证据。核对每个目标 API 实际支持的算法版本、参数和行为，尤其不要用另一个算法版本替代源测试。逐项记录继承的测试及受阻原因。
```cj
/*
 * Copyright (c) Huawei Technologies Co., Ltd. 2024-2024. All rights resvered.
 */
package caverphone
import std.unicode.*
import std.regex.*

func replaceString(word: String, regex: String, targetStr: String):String {
    var r = Regex(regex);
    var m = Matcher(r, word);
    return m.replaceAll(targetStr);
}
public func caverphone(word: String): String {

    var result = word.toLower()
    result = replaceString(result, "[^a-z]", "")
    result = replaceString(result, "e$", "")
    result = replaceString(result, "^cough", "cou2f")
    result = replaceString(result, "^rough", "rou2f")
    result = replaceString(result, "^tough", "tou2f")
    result = replaceString(result, "^enough", "enou2f")
    result = replaceString(result, "^trough", "trou2f")
    result = replaceString(result, "^gn", "2n")
    result = replaceString(result, "mb$", "m2")
    result = replaceString(result, "cq", "2q")
    result = replaceString(result, "ci", "si")
    result = replaceString(result, "ce", "se")
    result = replaceString(result, "cy", "sy")
    result = replaceString(result, "tch", "2ch")
    result = replaceString(result, "c", "k")
    result = replaceString(result, "q", "k")
    result = replaceString(result, "x", "k")
    result = replaceString(result, "v", "f")
    result = replaceString(result, "dg", "2g")
    result = replaceString(result, "tio", "sio")
    result = replaceString(result, "tia", "sia")
    result = replaceString(result, "d", "t")
    result = replaceString(result, "ph", "fh")
    result = replaceString(result, "b", "p")
    result = replaceString(result, "sh", "s2")
    result = replaceString(result, "z", "s")
    result = replaceString(result, "^[aeiou]", "A")
    result = replaceString(result, "[aeiou]", "3")
    result = replaceString(result, "j", "y")
    result = replaceString(result, "^y3", "Y3")
    result = replaceString(result, "^y", "A")
    result = replaceString(result, "y", "3")
    result = replaceString(result, "3gh3", "3kh3")
    result = replaceString(result, "gh", "22")
    result = replaceString(result, "g", "k")
    result = replaceString(result, "s+", "S")
    result = replaceString(result, "t+", "T")
    result = replaceString(result, "p+", "P")
    result = replaceString(result, "k+", "K")
    result = replaceString(result, "f+", "F")
    result = replaceString(result, "m+", "M")
    result = replaceString(result, "n+", "N")
    result = replaceString(result, "w3", "W3")
    result = replaceString(result, "wh3", "Wh3")
    result = replaceString(result, "w$", "3")
    result = replaceString(result, "w", "2")
    result = replaceString(result, "^h", "A")
    result = replaceString(result, "h", "2")
    result = replaceString(result, "r3", "R3")
    result = replaceString(result, "r$", "3")
    result = replaceString(result, "r", "2")
    result = replaceString(result, "l3", "L3")
    result = replaceString(result, "l$", "3")
    result = replaceString(result, "l", "2")
    result = replaceString(result, "2", "")
    result = replaceString(result, "3$", "A")
    result = replaceString(result, "3", "")

    result = result + "1111111111"
    return result[0..10]
}


main(): Int64 {
    return 0
}
```


## 本文件源成员清单（必须全部出现在 member_mapping 中）
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#createStringEncoder()` | kind=method | role=helper | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedCommonCodeAT11111111()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedExamples()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameKLN1111111()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameTN11111111()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameTTA1111111()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomWords()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testEndMb()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testIsCaverphoneEquals()` | kind=method | role=test | has_body=True | has_init=False
- `src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testSpecificationExamples()` | kind=method | role=test | has_body=True | has_init=False
## 继承自测试基类的可执行测试入口（如需在本类落地请一并登记映射）
- selector=`org.apache.commons.codec.language.Caverphone2Test#testEncodeEmpty()` -> source_member_id=`src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeEmpty()`
- selector=`org.apache.commons.codec.language.Caverphone2Test#testEncodeNull()` -> source_member_id=`src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeNull()`
- selector=`org.apache.commons.codec.language.Caverphone2Test#testEncodeWithInvalidObject()` -> source_member_id=`src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeWithInvalidObject()`
- selector=`org.apache.commons.codec.language.Caverphone2Test#testLocaleIndependence()` -> source_member_id=`src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testLocaleIndependence()`


## Java 测试骨架源码（src/test/java/org/apache/commons/codec/language/Caverphone2Test.java）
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

package org.apache.commons.codec.language;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.apache.commons.codec.AbstractStringEncoderTest;
import org.apache.commons.codec.EncoderException;
import org.junit.jupiter.api.Test;

/**
 * Tests Caverphone2.
 */
public class Caverphone2Test extends AbstractStringEncoderTest<Caverphone2> {

    @Override
    protected Caverphone2 createStringEncoder() {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * AT11111111 words: add, aid, at, art, eat, earth, head, hit, hot, hold, hard, heart, it, out, old
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedCommonCodeAT11111111() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedExamples() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedRandomNameKLN1111111() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedRandomNameTN11111111() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedRandomNameTTA1111111() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    /**
     * See https://caversham.otago.ac.nz/files/working/ctp150804.pdf
     *
     * @throws EncoderException for some failure scenarios     */
    @Test
    public void testCaverphoneRevisitedRandomWords() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testEndMb() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    // Caverphone Revisited
    @Test
    public void testIsCaverphoneEquals() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

    @Test
    public void testSpecificationExamples() throws EncoderException {
        throw new UnsupportedOperationException("SKELETON_PLACEHOLDER");
    }

}
```
