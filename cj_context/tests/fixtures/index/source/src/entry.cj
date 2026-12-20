package fixture
/* 中文 😀 */	public func bounded(d: Int64, limit: Int64): Int64 {
	if (d > limit) { return -1 }
	return normalize(d)
}
public func bounded(d: String): String { return d }
public func unrelated(): Int64 { return 91 }
public func dispatch(): Int64 { return bounded(1, 2) }
class Box {
 let state: Int64 = 2
 let title: String = "中文😀"
 init() {}
 func check(d: Int64): Int64 { if (d < state) { throw Exception("low") }; return normalize(d) }
}
