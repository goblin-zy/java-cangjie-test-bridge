package fixture
// ASCII and 中文 😀
func normalize(d: Int64): Int64 {
	if (d < 0) { return normalize(-d) }
	return d
}
