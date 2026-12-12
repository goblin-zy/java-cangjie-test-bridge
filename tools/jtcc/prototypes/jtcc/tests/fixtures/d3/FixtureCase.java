package probe;
public class FixtureCase extends junit.framework.TestCase {
    Object value;
    protected void setUp() { value = new Object(); }
    public void testFixture() { assertNotNull(value); }
}
