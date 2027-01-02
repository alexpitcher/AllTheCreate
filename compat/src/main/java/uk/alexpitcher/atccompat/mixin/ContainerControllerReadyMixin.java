package uk.alexpitcher.atccompat.mixin;

import com.simibubi.create.foundation.blockEntity.IMultiBlockEntityContainer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Gadgets n' Gizmos asks a tank or item vault for its controller whenever a pipe or funnel looks at it. With the
 * controller in a chunk that was still generating, the server waited for it. The block now answers for itself, as the
 * mod already does when there is no controller.
 */
@Mixin(targets = "com.rieno.gadgetsandgizmos.lib.create.CreateStorageContainers", remap = false)
public class ContainerControllerReadyMixin {
    @Inject(method = "controller", at = @At("HEAD"), cancellable = true)
    private static void atccompat$onlyReadyController(BlockEntity part, CallbackInfoReturnable<BlockEntity> cir) {
        Level level = part.getLevel();
        if (level != null && !level.isClientSide && part instanceof IMultiBlockEntityContainer container
                && container.getController() != null && !LoadedChunks.isReady(level, container.getController())) {
            cir.setReturnValue(part);
        }
    }
}
