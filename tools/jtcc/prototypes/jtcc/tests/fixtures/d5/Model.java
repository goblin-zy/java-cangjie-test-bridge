package probe;
import java.util.*;
public class Model {
    int position;
    List<String> lines;
    public Model(int position, List<String> lines) { this.position=position; this.lines=lines; }
    public List<String> getLines() { return lines; }
    public int getPosition() { return position; }
    public List<String> changedGetter() { position=2; return lines; }
    public List<String> foreignGetter(Model other) { return other.lines; }
    public List<String> sortedCopy() { Collections.sort(lines); return new ArrayList<String>(lines); }
    public boolean equals(Object obj) {
        if (this==obj) return true;
        if (obj==null) return false;
        if (getClass()!=obj.getClass()) return false;
        Model other=(Model)obj;
        if(lines==null) { if(other.lines!=null) return false; }
        else if(!lines.equals(other.lines)) return false;
        if(position!=other.position) return false;
        return true;
    }
    public int partial() { while(position<2) position++; return position; }
}
