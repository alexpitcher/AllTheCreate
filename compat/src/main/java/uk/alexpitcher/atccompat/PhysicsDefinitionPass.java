package uk.alexpitcher.atccompat;

import java.lang.ref.WeakReference;

/** Cache only completed applications to a single server and data generation. */
public final class PhysicsDefinitionPass {
    private Object generation = new Object();
    private WeakReference<Object> appliedServer = new WeakReference<>(null);

    public synchronized Object begin(Object server) {
        return server != null && appliedServer.get() == server ? null : generation;
    }

    public synchronized void complete(Object server, Object pass) {
        if (server != null && pass == generation) {
            appliedServer = new WeakReference<>(server);
        }
    }

    public synchronized void invalidate() {
        generation = new Object();
        appliedServer.clear();
    }
}
