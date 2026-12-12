package probe;
import java.util.*;
public class CompactCase extends junit.framework.TestCase {
    List<String> fixture;
    protected void setUp() { fixture=Arrays.asList("fixture"); }
    void helper(List<String> value) { assertNotNull(value); }
    public void testMultiple() {
        List<String> a=Api.combine(Arrays.asList("left"),Collections.<String>emptyList());
        List<String> b=Api.combine(Arrays.asList("right"),Collections.<String>emptyList());
        assertSame(a,b);
    }
    public void testAliasTail() {
        List<String> a=new ArrayList<String>();
        List<String> b=a;
        assertSame(a,b);
        a.add("late");
    }
    public void testPartial() {
        if (fixture!=null) assertNotNull(Api.combine(fixture,fixture));
    }
    public void testDeferred() {
        Runnable r=()->assertNotNull(Api.combine(fixture,fixture));
    }
    public void testLiterals() { assertEquals(1,1); assertEquals("1","1"); assertTrue(true); assertNull(null); }
    public void testHelperOnly() { helper(fixture); }
    public void testTailLocalWrite() { int n=1; assertEquals(1,n); n=2; }
}
