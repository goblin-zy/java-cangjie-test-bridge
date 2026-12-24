package dd_plist.lib_ns_types

// 统一的 plist 格式/解析异常类型。
// 所有解析/写入/值构造阶段的错误都抛此类型（或其子类 ParseException），
// 调用方可以 catch (e: PropertyListFormatException) 精确区分 plist 错误与
// 其他（如空指针）异常，而不必退化为 catch (e: Exception)。
public open class PropertyListFormatException <: Exception {
    public init(message: String) {
        super(message)
    }
    public open override func getClassName(): String {
        "PropertyListFormatException"
    }
}
