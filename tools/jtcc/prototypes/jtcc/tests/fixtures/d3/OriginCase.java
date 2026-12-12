package probe;
import java.util.*;
import junit.framework.TestCase;
public class OriginCase extends TestCase {
    List<String> holder;
    public void testReassign() {
        int n = 1; assertEquals(1, n);
        n = 2; assertEquals(2, n);
    }
    public void testAlias() {
        List<String> a = new ArrayList<String>();
        List<String> b = a;
        b.add("x");
        assertNotNull(a);
    }
    public void testUnknown() {
        List<String> a = Arrays.asList("old");
        Effects.touch(a);
        assertNotNull(a);
    }
    public void testArgumentOrder() {
        List<String> a = new ArrayList<String>();
        assertSame(a, Effects.mutateAndReturn(a));
    }
    public void testShadow() {
        { int x = 1; assertEquals(1, x); }
        { int x = 2; assertEquals(2, x); }
    }
    public void testBranch() {
        int n = 1;
        if (System.nanoTime() > 0) n = 2;
        assertEquals(1, n);
    }
    public void testLoop() {
        List<String> a = new ArrayList<String>();
        for (int i = 0; i < 2; i++) a.add("x");
        assertNotNull(a);
    }
    public void testDeferred() {
        List<String> a = Arrays.asList("capture");
        Runnable r = () -> assertNotNull(a);
        assertNotNull(r);
    }
    public void testVarargs() {
        String[] values = {"a", "b"};
        List<String> a = Arrays.asList(values);
        assertNotNull(a);
    }
    public void testThreeKinds() {
        List<String> a = Arrays.asList("a");
        List<String> b = Collections.emptyList();
        List<String> c = new ArrayList<String>();
        assertNotNull(a); assertNotNull(b); assertNotNull(c);
    }
    public void testHelperOnly() { helper(); }
    void helper() { assertNotNull("helper body outside direct assertion coverage"); }
    public void testTrailingEffect() {
        List<String> a = new ArrayList<String>();
        assertNotNull(a);
        a.add("after");
    }
    public void testHeapWrite() {
        List<String> a = new ArrayList<String>();
        holder = a;
        assertNotNull(a);
    }
    public void testIncrement() { int n = 0; n++; assertEquals(1, n); }
    public void testAnonymousCollection() {
        List<String> a = new ArrayList<String>() {{ add("hidden"); }};
        assertNotNull(a);
    }
}
