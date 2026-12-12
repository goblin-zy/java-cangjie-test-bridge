package probe;
public class ConcreteCase extends BaseCase {
    public ConcreteCase() { throw new Error("static analyzer must never instantiate this class"); }
    public static junit.framework.Test suite() { throw new Error("must never execute suite"); }
    public void testRoles() {
        Object a = new Object(), b = new Object();
        assertNotNull(a);
        assertEquals(1, 2);
        assertEquals((Object) "a", (Object) "b");
        assertEquals("message", 3, 4);
        assertSame(a, b);
        assertTrue("ok", false);
        org.junit.Assert.assertEquals(5L, 6L);
        junit.framework.Assert.assertNull(null);
    }
    @Override public void testOverride() { assertFalse(false); }
    public void testDeferred() {
        Runnable r = () -> assertNotNull("late");
        assertNotNull(r);
    }
    public void testUnsupported() { assertEquals(1.0, 2.0, 0.1); }
    public void testCustom() { CustomAssertions.assertEquals("x", "y"); }
    public void testObjectQualified() {
        junit.framework.TestCase receiver = new junit.framework.TestCase() {};
        receiver.assertEquals(1, 2);
    }
    public void testExactClass() { assertEquals(Object.class, new Object().getClass()); }
    public int testWrongReturn() { return 1; }
    public void testWithArgument(int n) { }
    protected void testProtected() { }
    public static void testStatic() { }
    public void helper() { assertNotNull("helper outside D2 direct scope"); }
}
