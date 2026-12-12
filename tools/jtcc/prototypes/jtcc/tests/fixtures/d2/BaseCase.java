package probe;
import junit.framework.TestCase;
public abstract class BaseCase extends TestCase {
    protected void setUp() { }
    public void testInherited() { assertEquals("base", "base"); }
    public void testOverride() { assertTrue(true); }
}
