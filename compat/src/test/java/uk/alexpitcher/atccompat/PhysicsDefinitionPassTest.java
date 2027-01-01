package uk.alexpitcher.atccompat;

public final class PhysicsDefinitionPassTest {
    public static void main(String[] args) {
        PhysicsDefinitionPass guard = new PhysicsDefinitionPass();
        Object first = new Object(), second = new Object();
        Object pass = guard.begin(first);
        require(pass != null, "new server must apply");
        require(guard.begin(first) != null, "failed/incomplete application must retry");
        guard.complete(first, pass);
        require(guard.begin(first) == null, "identical dimension application should be skipped");
        require(guard.begin(second) != null, "new server must apply");
        require(guard.begin(null) != null, "unknown server must apply");
        guard.invalidate();
        guard.complete(first, pass);
        require(guard.begin(first) != null, "old pass must not mark a new reload");
        guard.complete(first, guard.begin(first));
        require(guard.begin(first) == null, "completed reload should be reused");
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
