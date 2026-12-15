# Java测试骨架提取记录

解析器：JDK javac语法树，Java17；仅解析，未执行符号绑定或测试。

文件：3；成员：26。

|成员标识|角色|原始方法体|
|---|---|---|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#field:stringEncoder|field|无方法体／非方法|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#checkEncoding(String,String)|helper|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#checkEncodings(String[][])|helper|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#checkEncodingVariations(String,String[])|helper|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#createStringEncoder()|helper|无方法体／非方法|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#getStringEncoder()|helper|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeEmpty()|test|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeNull()|test|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testEncodeWithInvalidObject()|test|已保存|
|src/test/java/org/apache/commons/codec/AbstractStringEncoderTest.java::org.apache.commons.codec.AbstractStringEncoderTest#testLocaleIndependence()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#createStringEncoder()|helper|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#testCaverphoneRevisitedCommonCodeAT1111()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#testEndMb()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#testIsCaverphoneEquals()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#testSpecificationV1Examples()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone1Test.java::org.apache.commons.codec.language.Caverphone1Test#testWikipediaExamples()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#createStringEncoder()|helper|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedCommonCodeAT11111111()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedExamples()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameKLN1111111()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameTN11111111()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomNameTTA1111111()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testCaverphoneRevisitedRandomWords()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testEndMb()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testIsCaverphoneEquals()|test|已保存|
|src/test/java/org/apache/commons/codec/language/Caverphone2Test.java::org.apache.commons.codec.language.Caverphone2Test#testSpecificationExamples()|test|已保存|

## 支持边界

方法内局部类和匿名类只保存在完整原方法体中；字段初始化保持原样；类级初始化块原样保留并报告。参数类型按源码记录，未做完整类型解析。扩展JUnit机制只识别角色，不保证其可迁移性。骨架抛出占位异常，不可当成已恢复行为的测试。

