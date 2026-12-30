package uk.alexpitcher.atccompat.mixin;

import java.util.Optional;
import java.util.concurrent.atomic.AtomicBoolean;

import com.mojang.logging.LogUtils;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.ai.Brain;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Better Than Village reads its own memories from every villager it ticks, but Settlements villagers
 * build their own brain without them, and the vanilla brain throws for an unregistered memory. That
 * crashed the server. Answer "no memory" for that mod only; any other unregistered memory still throws.
 */
@Mixin(Brain.class)
public class BrainMixin {
    @Unique
    private static final AtomicBoolean ATCCOMPAT$REPORTED = new AtomicBoolean();

    @Inject(
            method = "getMemory(Lnet/minecraft/world/entity/ai/memory/MemoryModuleType;)Ljava/util/Optional;",
            at = @At(value = "NEW", target = "java/lang/IllegalStateException"),
            cancellable = true)
    private void atccompat$unregisteredVillageMemory(MemoryModuleType<?> type,
            CallbackInfoReturnable<Optional<?>> callback) {
        ResourceLocation id = BuiltInRegistries.MEMORY_MODULE_TYPE.getKey(type);
        if (id != null && id.getNamespace().equals("better_than_village")) {
            if (ATCCOMPAT$REPORTED.compareAndSet(false, true)) {
                LogUtils.getLogger().warn("ATC compat: answered a lookup of unregistered memory {}", id);
            }
            callback.setReturnValue(Optional.empty());
        }
    }
}
