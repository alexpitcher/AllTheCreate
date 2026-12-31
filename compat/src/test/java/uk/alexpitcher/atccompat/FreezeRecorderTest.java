package uk.alexpitcher.atccompat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.locks.LockSupport;

/** Freezes a thread and reads what was recorded, also before the freeze ends. Runs without Minecraft. */
public final class FreezeRecorderTest {
    private static final LinkedBlockingQueue<Runnable> TASKS = new LinkedBlockingQueue<>();

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempDirectory("freezes").resolve("logs/freezes.log");
        Files.createDirectories(file.getParent());
        Files.writeString(file, "from the last game");
        Thread world = new Thread(() -> {
            try {
                while (true) {
                    TASKS.take().run();
                }
            } catch (InterruptedException e) {
                // Done
            }
        }, "Test world");
        world.start();
        List<String> log = new CopyOnWriteArrayList<>();
        FreezeRecorder recorder = new FreezeRecorder(file, 200_000, new FreezeRecorder.Times(20, 300, 400, 1_500), log::add);
        recorder.watch("world", world, TASKS::add);
        recorder.start();

        Thread.sleep(1_800);
        String quiet = Files.readString(file);
        check(!quiet.contains("START"), "A thread that answers is not frozen:\n" + quiet);
        check(quiet.contains("allocating "), "No regular summary:\n" + quiet);
        check(log.isEmpty(), "Nothing to report yet: " + log);

        TASKS.add(() -> {
            standStill();
            standStillElsewhere();
        });
        Thread.sleep(2_200);
        String during = Files.readString(file);
        check(during.contains("START the world") && during.contains("standStill"), "The file must show the freeze while it lasts:\n" + during);
        check(!during.contains("END"), "The freeze had not ended:\n" + during);
        check(during.split("FreezeRecorderTest.standStill", -1).length == 2, "An unchanged stack is written once:\n" + during);

        Thread.sleep(3_500);
        String after = Files.readString(file);
        check(after.contains("standStillElsewhere") && after.contains(" of stack 1"), "The second stack must show only what is new:\n" + after);
        check(after.split("FreezeRecorderTest.main", -1).length <= 3 && after.split("Thread.run", -1).length == 2, "Common lines are written once:\n" + after);
        check(Files.readString(file).contains("END the world did not answer for "), "The end is missing:\n" + Files.readString(file));
        check(log.size() == 2, "One message at the start and one at the end: " + log);
        check(Files.readString(file.resolveSibling("freezes-previous.log")).equals("from the last game"), "The last game's file was not kept");

        recorder.forget("world");
        long size = Files.size(file);
        TASKS.add(FreezeRecorderTest::standStill);
        Thread.sleep(1_000);
        check(Files.size(file) == size, "A forgotten thread is not watched");
        world.interrupt();
        world.join();
        recorder.watch("world", world, TASKS::add);
        Thread.sleep(800);
        check(!Files.readString(file).substring((int) size).contains("START"), "A thread that has ended is not frozen");
        recorder.interrupt();
        System.out.println("Freeze recorder: passed");
    }

    private static void standStill() {
        try {
            Thread.sleep(3_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private static void standStillElsewhere() {
        LockSupport.parkNanos(1_000_000_000L);
    }

    private static void check(boolean good, String otherwise) {
        if (!good) {
            throw new AssertionError(otherwise);
        }
    }
}
