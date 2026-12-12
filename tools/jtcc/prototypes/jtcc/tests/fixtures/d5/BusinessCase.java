package probe;
import java.util.*;
public class BusinessCase extends junit.framework.TestCase {
    public void testModel() {
        Model m=new Model(1,Arrays.asList("x"));
        assertEquals(new Model(1,Arrays.asList("x")),m);
        assertNotNull(m.getLines());
        assertEquals(1,m.getPosition());
        assertNotNull(m.changedGetter());
        assertNotNull(m.foreignGetter(m));
        assertNotNull(m.sortedCopy());
        assertEquals(2,m.partial());
    }
    public void testOverride() {
        Model m=new Derived(1,Arrays.asList("x"));
        assertNotNull(m.getLines());
        Derived d=new Derived(1,Arrays.asList("y"));
        assertEquals(0,d.getPosition());
    }
}
