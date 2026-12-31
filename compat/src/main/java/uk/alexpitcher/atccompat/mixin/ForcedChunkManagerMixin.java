package uk.alexpitcher.atccompat.mixin;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.chunk.LevelChunk;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Create Aeronautics: Discovery forces every chunk under a new airship in one tick, far from any player. NeoForge
 * generates each of them on the spot, which froze the server for over 10 seconds. The ticket added right after this
 * call loads the chunk in the background, and the mod already waits until its chunks tick, so skip the lookup for it.
 */
@Mixin(ForcedChunkManager.class)
public class ForcedChunkManagerMixin {
    @Redirect(
            method = "forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/resources/ResourceLocation;Ljava/lang/Comparable;IIZZLnet/minecraft/server/level/TicketType;Ljava/util/function/Function;)Z",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/ServerLevel;getChunk(II)Lnet/minecraft/world/level/chunk/LevelChunk;"))
    private static LevelChunk atccompat$loadInBackground(ServerLevel level, int x, int z, ServerLevel sameLevel, ResourceLocation id) {
        // NeoForge ignores the result.
        return id.getNamespace().equals("aeronauticsdiscovery") ? null : level.getChunk(x, z);
    }
}
