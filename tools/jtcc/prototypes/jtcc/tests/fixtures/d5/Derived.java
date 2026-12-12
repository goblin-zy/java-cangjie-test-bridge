package probe;
import java.util.*;
public class Derived extends Model {
    int position;
    public Derived(int position, List<String> lines) { super(position,lines); }
    public int getPosition() { return position; }
    public List<String> getLines() { position=3; return lines; }
}
