package probe;
import java.util.List;
public class Effects {
    public static void touch(List<String> values) { }
    public static List<String> mutateAndReturn(List<String> values) { values.add("later"); return values; }
}
