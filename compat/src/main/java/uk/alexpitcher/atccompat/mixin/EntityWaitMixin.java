package uk.alexpitcher.atccompat.mixin;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.EntityWait;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * Minecraft decides which entities tick from the chunk tickets, so one can tick while its own chunk is still being
 * finished. Its first block or fluid read then stops the server until the chunk is there; a freeze of 6.8 s was a
 * villager looking for water at its eyes. The entity now sits out those ticks, as it does outside ticking range.
 */
@Mixin(ServerLevel.class)
public class EntityWaitMixin {
    @Inject(method = "tickNonPassenger", at = @At("HEAD"), cancellable = true)
    private void atccompat$waitForOwnChunk(Entity entity, CallbackInfo ci) {
        ServerLevel level = (ServerLevel) (Object) this;
        if (EntityWait.sitsOut(LoadedChunks.isReady(level, entity.chunkPosition().x, entity.chunkPosition().z),
                () -> entity.getSelfAndPassengers().anyMatch(rider -> rider instanceof Player))) {
            ci.cancel();
        }
    }
}
