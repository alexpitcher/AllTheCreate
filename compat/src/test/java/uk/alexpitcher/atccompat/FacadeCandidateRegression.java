package uk.alexpitcher.atccompat;

import java.util.*;
import java.util.function.Predicate;

public class FacadeCandidateRegression {
    record Stack(Object item, boolean empty, boolean patched, boolean block, int count) {}
    static List<Object> original(List<List<Stack>> tabs, Predicate<Object> accepted) {
        Set<Object> result = new LinkedHashSet<>();
        for (var tab : tabs) for (var s : tab)
            if (!s.empty && !s.patched && s.block && accepted.test(s.item)) result.add(s.item);
        return new ArrayList<>(result);
    }
    static List<Object> trial(List<List<Stack>> tabs, Predicate<Object> accepted) {
        var seen = new DistinctFacadeCandidates<Stack, Object>();
        Set<Object> result = new LinkedHashSet<>();
        for (var tab : tabs) for (var st : seen.filter(tab, x -> !x.empty && !x.patched && x.block ? x.item : null))
            if (accepted.test(st.item)) result.add(st.item);
        return new ArrayList<>(result);
    }
    public static void main(String[] args) {
        var rng = new Random(12345);
        Object[] items = new Object[512];
        for (int i=0;i<items.length;i++) items[i] = new Object();
        Set<Object> allowed = new HashSet<>();
        for(var x:items) if(rng.nextBoolean()) allowed.add(x);
        for (int run=0;run<100;run++) {
            List<List<Stack>> tabs = new ArrayList<>();
            for (int t=0;t<12;t++) {
                List<Stack> tab = new ArrayList<>();
                for (int i=0;i<1000;i++) tab.add(new Stack(items[rng.nextInt(items.length)], rng.nextInt(20)==0, rng.nextInt(8)==0,rng.nextBoolean(),rng.nextInt(64)+1));
                tabs.add(tab);
            }
            if(!original(tabs,allowed::contains).equals(trial(tabs,allowed::contains))) throw new AssertionError("changed output");
        }
        System.out.println("100 randomized synthetic tab builds preserved facade order and content");
    }
}

