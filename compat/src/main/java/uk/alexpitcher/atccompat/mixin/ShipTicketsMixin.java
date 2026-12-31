package uk.alexpitcher.atccompat.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import uk.alexpitcher.atccompat.ShipTerrain;

/**
 * Sable, the physics of airships and Loconautics trains, needs the terrain around a ship to let it collide. When that
 * is not generated yet it waited for it, and the whole world stood still. Now it asks for the terrain, tries again in
 * the next tick, and {@link ShipPhysicsMixin} keeps every ship in place until then.
 */
@Mixin(targets = "dev.ryanhcode.sable.sublevel.system.ticket.PhysicsChunkTicketManager", remap = false)
abstract class ShipTicketsMixin {
    @Inject(method = "update", at = @At("HEAD"))
    private void atccompat$startTick(CallbackInfo ci, @Local(argsOnly = true) ServerLevel level) {
        ShipTerrain.startTick(level);
    }

    // The ticket is already there, and nothing uses the chunk.
    @WrapOperation(method = "inhabitChunk", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/server/level/ServerLevel;getChunk(IILnet/minecraft/world/level/chunk/status/ChunkStatus;Z)Lnet/minecraft/world/level/chunk/ChunkAccess;"))
    private ChunkAccess atccompat$onlyAsk(ServerLevel level, int x, int z, ChunkStatus status, boolean load, Operation<ChunkAccess> original) {
        return ShipTerrain.isReady(level, x, z) ? original.call(level, x, z, status, load) : null;
    }

    // Only for a section the physics doesn't know yet. It stays unknown, so the next tick comes here again.
    @Inject(method = "addTicket", cancellable = true, at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/Level;getChunk(II)Lnet/minecraft/world/level/chunk/LevelChunk;"))
    private void atccompat$later(CallbackInfoReturnable<Object> cir, @Local(argsOnly = true) Level level,
                                 @Local(argsOnly = true, ordinal = 0) int x, @Local(argsOnly = true, ordinal = 2) int z) {
        if (level instanceof ServerLevel server && !ShipTerrain.isReady(server, x, z)) {
            cir.setReturnValue(null);
        }
    }
}
