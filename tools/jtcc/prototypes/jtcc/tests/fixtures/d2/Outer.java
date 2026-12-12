package probe;
public class Outer {
    public static class Nested extends junit.framework.TestCase {
        public void testNested() { junit.framework.Assert.assertEquals(1, 2); }
    }
}
