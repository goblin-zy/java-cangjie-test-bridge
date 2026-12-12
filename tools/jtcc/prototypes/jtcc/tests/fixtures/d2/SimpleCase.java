package probe;
import junit.framework.TestCase;
public class SimpleCase extends TestCase {
    public void testOne() { assertEquals(1, 2); assertNotNull(null); }
    public void testTwo() { assertEquals((Object) "a", (Object) "b"); }
}
