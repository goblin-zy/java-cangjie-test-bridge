---
library: stdx.serialization.serialization
compatible_cangjie_versions: 1.2.x
compatible_stdx_versions: 1.2.0.1, 1.2.x
qualified_types: stdx.serialization.serialization.DataModel, stdx.serialization.serialization.DataModelStruct, stdx.serialization.serialization.DataModelSeq, stdx.serialization.serialization.DataModelString, stdx.serialization.serialization.DataModelInt, stdx.serialization.serialization.DataModelBool, stdx.serialization.serialization.DataModelNull, stdx.serialization.serialization.Field, stdx.serialization.serialization.Serializable
short_types: DataModel, DataModelStruct, DataModelSeq, DataModelString, DataModelInt, DataModelBool, DataModelNull, Serializable
verification_basis: 本地仓颉编译器 1.2.0 (cjnative) + Windows stdx 1.2.0.1 离线编译运行验证通过
---
## SDK 实测示例
仓颉 1.2.0、Windows stdx 1.2.0.1，导入 `stdx.serialization.serialization.*`。以下代码已编译运行，按需使用。
```cangjie
let obj = DataModelStruct().add(field<String>("s", "abc")).add(field<Int64>("n", 1)).add(field<Bool>("b", true))
let s = DataModelString("foo")
let arr = DataModelSeq()
arr.add(s)
let n = DataModelInt(2)
let b = DataModelBool(false)
let none = DataModelNull()
obj.add(Field("items",arr))
obj.add(Field("child",DataModelStruct()))
arr.add(n)
arr.add(b)
arr.add(none)
println(arr.getItems().size)
```
DataModelSeq.add 逐项调用。嵌套 DataModel 用 Field，field<T> 要求 T 实现 Serializable。此环境对 HashMap<String, Array<Int32>> 调用 serialize() 会导致进程异常退出。优先显式构造 DataModel，保持原始值、类型和断言语义。
