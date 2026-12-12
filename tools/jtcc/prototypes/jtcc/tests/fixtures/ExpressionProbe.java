package evidence;
import java.util.*;
import java.util.function.*;
class ExpressionProbe {
    int value;
    ExpressionProbe() {}
    ExpressionProbe(int a, int b) {}
    static int mark(int n) { return n; }
    boolean ok() { return true; }
    void accept(int a, int b) {}
    void acceptOne(Integer n) {}
    void consume(Runnable r) {}
    ExpressionProbe make() { return this; }
    void straight() {
        List<String> input = Arrays.asList("a", "b");
        ExpressionProbe p = new ExpressionProbe(mark(1), mark(2));
        int x = mark(3);
        x = mark(4);
        p.accept(mark(5), mark(6));
        input.add("c");
        p.accept(mark(7), mark(7));
    }
    void branch(boolean yes) {
        if (yes) mark(1); else mark(2);
        mark(3);
    }
    void shortCircuit() { boolean b = ok() && ok(); }
    void ternary(boolean yes) { int x = yes ? mark(1) : mark(2); }
    void loop() { for (int i = 0; i < 2; i++) { mark(i); } }
    void deferred() {
        Runnable r = () -> mark(8);
        Consumer<Integer> mr = this::acceptOne;
        consume(r);
    }
    void boundReference() { Consumer<Integer> mr = make()::acceptOne; }
    void anonymous() {
        Runnable r = new Runnable() { public void run() { mark(99); } };
        mark(0);
    }
    void arrayWrite() {
        ExpressionProbe[] items = {this};
        items[mark(0)].value = mark(1);
    }
    void compound() { int x = 0; x += mark(2); }
    void names() { int value = 1; this.value = value; }
    void otherNames() { int value = 2; accept(value, value); }
    void literals() {
        String s = "甲😀";
        char c = '\n';
        long n = 0x7fffL;
        double d = 1.25;
        Object o = null;
    }
}
