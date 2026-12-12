package probe;
import java.util.*;
public class DeltaCase extends junit.framework.TestCase {
    void helper() { assertTrue(true); }
    public void testStraight() {
        List<String> a=Arrays.asList("x");
        List<String> b=TinyApi.pass(a);
        assertSame(a,b);
    }
    public void testRepeated() {
        List<String> a=TinyApi.pass(new ArrayList<String>());
        List<String> b=TinyApi.pass(new ArrayList<String>());
        assertSame(a,b);
    }
    public void testNamedFactory() { assertNotNull(TinyApi.asList("1")); }
    public void testTailReassignment() { int n=1; assertEquals(1,n); n=2; }
    public void testPartial() { if(System.nanoTime()>0) assertNotNull(TinyApi.pass(Arrays.asList("p"))); }
    public void testDeferred() { Runnable r=()->assertNotNull(TinyApi.pass(Arrays.asList("d"))); }
    public void testTailUnknown() { List<String> a=new ArrayList<String>(); assertNotNull(a); TinyApi.touch(a); }
    public void testPartialBusiness() { assertEquals(2,TinyApi.loop(1)); }
    public void testHelperOnly() { helper(); }
}
