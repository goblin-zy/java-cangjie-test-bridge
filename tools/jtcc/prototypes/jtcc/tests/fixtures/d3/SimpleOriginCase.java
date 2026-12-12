package probe;
import java.util.*;
public class SimpleOriginCase extends junit.framework.TestCase {
    public void testSimple() {
        List<String> a = Arrays.asList("x");
        List<String> b = Collections.emptyList();
        List<String> result = Api.combine(a, b);
        assertNotNull(result);
    }
}
