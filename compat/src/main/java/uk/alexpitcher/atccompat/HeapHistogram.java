package uk.alexpitcher.atccompat;

import java.lang.management.ManagementFactory;
import javax.management.JMException;
import javax.management.ObjectName;

/**
 * Says what fills the heap when it gets nearly full, because "out of memory" alone does not say what to fix.
 * Memory in use says little by itself, because it counts garbage that is not yet collected. A level therefore also
 * needs collecting to take much of the time. Each level is reported once. The list holds class names, counts and sizes, and nothing from the world or chat.
 */
final class HeapHistogram {
    /** Percent of the maximum heap in use, and percent of the time spent collecting. */
    record Level(int used, int collecting) {}

    private final Level[] levels;
    private int next;

    HeapHistogram(Level... levels) {
        this.levels = levels;
    }

    /** The heap level in percent that was passed and not yet reported, or 0. Levels passed together count once. */
    int due(long used, long max, long collecting, long time) {
        int passed = 0;
        while (next < levels.length && used >= max / 100 * levels[next].used() && collecting * 100 >= time * levels[next].collecting()) {
            passed = levels[next++].used();
        }
        return passed;
    }

    /** What jcmd GC.class_histogram prints, cut to its first classes. */
    static String take(int classes) {
        try {
            String all = (String) ManagementFactory.getPlatformMBeanServer().invoke(
                    new ObjectName("com.sun.management:type=DiagnosticCommand"), "gcClassHistogram",
                    new Object[] {new String[0]}, new String[] {String[].class.getName()});
            String[] lines = all.split("\\R");
            StringBuilder text = new StringBuilder();
            for (int i = 0; i < lines.length && i < classes + 2; i++) {
                text.append(lines[i]).append('\n');
            }
            return text.append(lines[lines.length - 1]).toString(); // The total
        } catch (JMException | RuntimeException | OutOfMemoryError e) {
            return "No list of classes: " + e;
        }
    }
}
