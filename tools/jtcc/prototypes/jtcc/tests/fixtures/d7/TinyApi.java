package probe;
import java.util.*;
public class TinyApi {
    public static List<String> pass(List<String> a) { return a; }
    public static List<String> asList(String value) { return new ArrayList<String>(); }
    public static int loop(int n) { while(n<2) n++; return n; }
    public static void touch(List<String> a) { a.add("touch"); }
}
