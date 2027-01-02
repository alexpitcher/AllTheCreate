package uk.alexpitcher.atccompat;

import java.util.List;
import java.util.Set;

import net.neoforged.fml.loading.LoadingModList;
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
        } else if (mixinClassName.endsWith(".RegistrateListenersMixin")) {
            serializeRegistrateListeners(target);
        } else if (mixinClassName.endsWith(".GarnishedJeiMixin")) {
            registerOnce(target);
        } else if (mixinClassName.endsWith(".ConnectionForwardingReadyMixin")) {
            forwardOnlyThroughReadyChunks(target);
        }
    }

    private static void forwardOnlyThroughReadyChunks(ClassNode target) {
        int changed = 0;
        for (MethodNode method : target.methods) {
            if (!method.name.endsWith("create_connected$forwardConnection")) {
                continue;
            }
            for (AbstractInsnNode node : method.instructions.toArray()) {
                if (node instanceof MethodInsnNode call && call.owner.equals("net/minecraft/world/level/Level")
                        && call.name.equals("getBlockState")) {
                    method.instructions.set(node, new MethodInsnNode(Opcodes.INVOKESTATIC,
                            "uk/alexpitcher/atccompat/LoadedChunks", "blockOrAir",
                            "(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/state/BlockState;"));
                    changed++;
                }
            }
        }
        if (changed == 0) {
            throw new IllegalStateException("ATC compat: Create Connected no longer forwards kinetic connections this way; review this fix");
        }
    }

    /**
     * Registrate 1.3.0+67 queues mod listeners in a shared HashBasedTable. Azimuth's HEAD injection
     * flushes that table per owner, using a shared HashSet and a non-atomic check/add. Parallel mod
     * construction can corrupt these collections or flush the same owner twice. Take the class
     * monitor at method entry, before any HEAD injection, including Azimuth's. The three-argument
     * overload delegates here and the recursive load-complete registration is reentrant.
     */
    static void serializeRegistrateListeners(ClassNode target) {
        String descriptor = "(Lcom/tterrag/registrate/AbstractRegistrate;"
                + "Lnet/neoforged/bus/api/EventPriority;Ljava/lang/Class;Ljava/util/function/Consumer;)V";
        for (MethodNode method : target.methods) {
            if (method.name.equals("addModListener") && method.desc.equals(descriptor)
                    && (method.access & Opcodes.ACC_STATIC) != 0
                    && (method.access & (Opcodes.ACC_ABSTRACT | Opcodes.ACC_NATIVE)) == 0) {
                method.access |= Opcodes.ACC_SYNCHRONIZED;
                return;
            }
        }
        throw new IllegalStateException("ATC compat: Registrate listener registration changed; review the race fix");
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
        // The replacements for Gears n' Kinetics' mixins target Minecraft classes, so skip them without the mod.
        if (mixinClassName.contains(".GearsRemap")) {
            return LoadingModList.get().getModFileById("gnkinetics") != null;
        }
        if (mixinClassName.endsWith(".NozzleColoringIndexMixin")) {
            return LoadingModList.get().getModFileById("createfirefightingadd") != null
                    && LoadingModList.get().getModFileById("create_dragons_plus") != null;
        }
        if (mixinClassName.endsWith(".IsotopePlantMixin") || mixinClassName.endsWith(".IsotopeAnimalSpawnMixin")) {
            return LoadingModList.get().getModFileById("isotope") != null;
        }
        if (mixinClassName.endsWith("PollutionMixin") && mixinClassName.contains(".Tfmg")) {
            return LoadingModList.get().getModFileById("tfmg") != null
                    && LoadingModList.get().getModFileById("adpother") != null;
        }
        if (mixinClassName.endsWith(".NtglGrenadeModelMixin")) {
            return LoadingModList.get().getModFileById("ntgl") != null
                    && LoadingModList.get().getModFileById("geckolib") != null;
        }
        if (mixinClassName.endsWith(".NavigatorLateKeyMixin")) {
            return LoadingModList.get().getModFileById("createrailwaysnavigator") != null;
        }
        if (mixinClassName.endsWith(".SableDefinitionMixin")) {
            return LoadingModList.get().getModFileById("sable") != null;
        }
        if (mixinClassName.endsWith(".JeiEmptyStackMixin")) {
            return LoadingModList.get().getModFileById("jei") != null;
        }
        if (mixinClassName.endsWith(".NuclearPotionSubtypeMixin")) {
            return LoadingModList.get().getModFileById("createnuclear") != null;
        }
        if (mixinClassName.endsWith(".TracksTagCaseMixin")) {
            return LoadingModList.get().getModFileById("tracks") != null;
        }
        if (mixinClassName.endsWith(".RotaRoadQueueMixin")) {
            return LoadingModList.get().getModFileById("rota_roads") != null;
        }
        if (mixinClassName.endsWith(".RailwayStructureDfuMixin")) {
            var file = LoadingModList.get().getModFileById("railways");
            return file != null && file.getMods().stream().anyMatch(mod -> mod.getModId().equals("railways")
                    && mod.getVersion().toString().equals("0.3.0-beta.2+neoforge-mc1.21.1"));
        }
        if (mixinClassName.endsWith(".Ae2FacadeTabMixin")) {
            return LoadingModList.get().getModFileById("ae2") != null;
        }
        if (mixinClassName.endsWith(".LocoMapSamplerMixin")) {
            return LoadingModList.get().getModFileById("loconautics") != null;
        }
        if (mixinClassName.endsWith(".VillageLandWorkMixin")) {
            return LoadingModList.get().getModFileById("better_than_village") != null;
        }
        if (mixinClassName.endsWith(".ClockwareRandomItemMixin") || mixinClassName.endsWith(".ClockwareSlotCompareMixin")) {
            return LoadingModList.get().getModFileById("clockware") != null;
        }
        if (mixinClassName.endsWith(".ComponentHashMixin")) {
            return LoadingModList.get().getModFileById("recipeessentials") != null;
        }
        if (mixinClassName.endsWith(".PipeSourceReadyMixin")) {
            return LoadingModList.get().getModFileById("create") != null;
        }
        if (mixinClassName.endsWith(".BogeyShaftReadyMixin")) {
            return LoadingModList.get().getModFileById("loconautics") != null;
        }
        if (mixinClassName.endsWith(".ContainerControllerReadyMixin")) {
            return LoadingModList.get().getModFileById("gadgetsngizmos") != null;
        }
        if (mixinClassName.endsWith(".ConnectionForwardingReadyMixin")) {
            return LoadingModList.get().getModFileById("create_connected") != null;
        }
        if (mixinClassName.endsWith(".JobSiteReadyMixin")) {
            return LoadingModList.get().getModFileById("settlements") != null;
        }
        if (mixinClassName.endsWith(".VillageSpawnQueueMixin") || mixinClassName.endsWith(".ContentFirstReadMixin")
                || mixinClassName.endsWith(".MillenaireDeployPathsMixin")) {
            return LoadingModList.get().getModFileById("millenaire") != null;
        }
        if (mixinClassName.endsWith(".HarmonicsFfmpegLinkMixin")) {
            return LoadingModList.get().getModFileById("createharmonics") != null;
        }
        if (mixinClassName.endsWith(".QolReachConfigMixin")) {
            return LoadingModList.get().getModFileById("createqol") != null;
        }
        if (mixinClassName.endsWith(".JsonVillagerLoaderMixin")) {
            return LoadingModList.get().getModFileById("better_lib") != null;
        }
        if (mixinClassName.endsWith(".IrisPathMixin")) {
            return LoadingModList.get().getModFileById("iris") != null;
        }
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
