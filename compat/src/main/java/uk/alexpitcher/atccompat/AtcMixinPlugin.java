package uk.alexpitcher.atccompat;

import java.util.List;
import java.util.Set;

import org.objectweb.asm.Opcodes;
import org.objectweb.asm.Type;
import org.objectweb.asm.commons.ClassRemapper;
import org.objectweb.asm.commons.SimpleRemapper;
import org.objectweb.asm.tree.AbstractInsnNode;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.InsnList;
import org.objectweb.asm.tree.InsnNode;
import org.objectweb.asm.tree.LdcInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.VarInsnNode;
import org.spongepowered.asm.mixin.extensibility.IMixinConfigPlugin;
import org.spongepowered.asm.mixin.extensibility.IMixinInfo;

/** For the few fixes an ordinary mixin cannot express. Each one is tied to a mixin by name. */
public class AtcMixinPlugin implements IMixinConfigPlugin {
    @Override
    public void postApply(String targetClassName, ClassNode target, String mixinClassName, IMixinInfo info) {
        if (mixinClassName.endsWith(".FrequencyEntryMixin")) {
            removeConfigScreen(target);
        } else if (mixinClassName.endsWith(".OrganEntityMixin")) {
            removeHeadPose(target);
        } else if (mixinClassName.endsWith(".EggJeiMixin")) {
            replaceClass(target, "com/simibubi/create/foundation/fluid/FluidIngredient", "uk/alexpitcher/atccompat/EggWater");
        } else if (mixinClassName.endsWith(".GarnishedJeiMixin")) {
            registerOnce(target);
        }
    }

    /** Drops the second {@code registration.addRecipeCategories(categories)}, together with its two arguments. */
    private static void registerOnce(ClassNode target) {
        for (MethodNode method : target.methods) {
            if (!method.name.equals("registerCategories")) {
                continue;
            }
            for (AbstractInsnNode node : method.instructions.toArray()) {
                if (node instanceof MethodInsnNode call && call.name.equals("addRecipeCategories")) {
                    method.instructions.set(node, new InsnNode(Opcodes.POP2));
                    return;
                }
            }
        }
        throw new IllegalStateException("ATC compat: Garnished no longer registers its JEI categories twice; delete this fix");
    }

    /** Makes every field and method of the target use another class of the same shape. */
    private static void replaceClass(ClassNode target, String from, String to) {
        ClassNode changed = new ClassNode();
        target.accept(new ClassRemapper(changed, new SimpleRemapper(from, to)));
        target.fields = changed.fields;
        target.methods = changed.methods;
    }

    /**
     * Removes {@code container.registerExtensionPoint(IConfigScreenFactory.class, lambda)} from the
     * constructor. Linking the lambda loads the client's Screen class before the call happens, so
     * redirecting the call would be too late.
     */
    private static void removeConfigScreen(ClassNode target) {
        for (MethodNode method : target.methods) {
            if (!method.name.equals("<init>")) {
                continue;
            }
            InsnList code = method.instructions;
            for (AbstractInsnNode node : code.toArray()) {
                if (node instanceof LdcInsnNode ldc && ldc.cst instanceof Type type
                        && type.getInternalName().equals("net/neoforged/neoforge/client/gui/IConfigScreenFactory")
                        && node.getPrevious() instanceof VarInsnNode) {
                    AbstractInsnNode current = node.getPrevious();
                    boolean last = false;
                    while (!last) {
                        AbstractInsnNode next = current.getNext();
                        last = current instanceof MethodInsnNode call && call.name.equals("registerExtensionPoint");
                        code.remove(current);
                        current = next;
                        if (!last && current == null) {
                            throw new IllegalStateException("ATC compat: unexpected Create Frequency constructor");
                        }
                    }
                    return;
                }
            }
        }
        throw new IllegalStateException("ATC compat: Create Frequency no longer registers a config screen; delete this fix");
    }

    /** Removes {@code this.headRot = PartPose.ZERO}. Only the client's model reads the field, and only a client has the class. */
    private static void removeHeadPose(ClassNode target) {
        for (MethodNode method : target.methods) {
            for (AbstractInsnNode node : method.instructions.toArray()) {
                if (method.name.equals("<init>") && node instanceof FieldInsnNode field && field.getOpcode() == Opcodes.GETSTATIC
                        && field.owner.equals("net/minecraft/client/model/geom/PartPose")
                        && node.getPrevious() instanceof VarInsnNode && node.getNext().getOpcode() == Opcodes.PUTFIELD) {
                    method.instructions.remove(node.getPrevious());
                    method.instructions.remove(node.getNext());
                    method.instructions.remove(node);
                    return;
                }
            }
        }
        throw new IllegalStateException("ATC compat: Create Bionics no longer sets a client pose; delete this fix");
    }

    @Override
    public void onLoad(String mixinPackage) {
    }

    @Override
    public String getRefMapperConfig() {
        return null;
    }

    @Override
    public boolean shouldApplyMixin(String targetClassName, String mixinClassName) {
        return true;
    }

    @Override
    public void acceptTargets(Set<String> myTargets, Set<String> otherTargets) {
    }

    @Override
    public List<String> getMixins() {
        return null;
    }

    @Override
    public void preApply(String targetClassName, ClassNode target, String mixinClassName, IMixinInfo info) {
    }
}
