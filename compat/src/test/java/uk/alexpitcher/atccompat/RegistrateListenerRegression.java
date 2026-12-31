package uk.alexpitcher.atccompat;

import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodNode;

/** Regression of the actual access-flag transformation, independent of a Minecraft launch. */
public final class RegistrateListenerRegression {
    private static final String DESCRIPTOR =
            "(Lcom/tterrag/registrate/AbstractRegistrate;Lnet/neoforged/bus/api/EventPriority;"
            + "Ljava/lang/Class;Ljava/util/function/Consumer;)V";

    public static void main(String[] args) {
        ClassNode target = new ClassNode();
        MethodNode overload = new MethodNode(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
                "addModListener", "(Lcom/tterrag/registrate/AbstractRegistrate;Ljava/lang/Class;Ljava/util/function/Consumer;)V",
                null, null);
        MethodNode registration = new MethodNode(Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC,
                "addModListener", DESCRIPTOR, null, null);
        target.methods.add(overload);
        target.methods.add(registration);

        AtcMixinPlugin plugin = new AtcMixinPlugin();
        String marker = "uk.alexpitcher.atccompat.mixin.RegistrateListenersMixin";
        plugin.postApply("com.tterrag.registrate.util.OneTimeEventReceiver", target, marker, null);
        plugin.postApply("com.tterrag.registrate.util.OneTimeEventReceiver", target, marker, null);
        if (registration.access != (Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC | Opcodes.ACC_SYNCHRONIZED)
                || overload.access != (Opcodes.ACC_PUBLIC | Opcodes.ACC_STATIC)) {
            throw new AssertionError("Registration must acquire the class monitor before injected HEAD code");
        }

        try {
            AtcMixinPlugin.serializeRegistrateListeners(new ClassNode());
            throw new AssertionError("Unknown Registrate bytecode must not silently bypass the fix");
        } catch (IllegalStateException expected) {
            // A changed upstream version needs review.
        }
        System.out.println("Registrate listener bytecode regression passed");
    }
}
