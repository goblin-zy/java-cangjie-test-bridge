package probe;
import java.util.*;
public class MultipleCase extends junit.framework.TestCase {
    public void testTwoApis() {
        List<String> a = Api.combine(Arrays.asList("left"), Collections.<String>emptyList());
        List<String> b = Api.combine(Arrays.asList("right"), Collections.<String>emptyList());
        assertSame(a, b);
    }
    public void testLiterals() {
        assertEquals(1, 1);
        assertEquals((Object) "1", (Object) "1");
        assertTrue(true);
        assertNull(null);
        assertEquals(0x10, 16);
    }
}
