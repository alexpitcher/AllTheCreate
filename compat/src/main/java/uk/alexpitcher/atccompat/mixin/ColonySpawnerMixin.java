package uk.alexpitcher.atccompat.mixin;

import java.util.Random;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import uk.alexpitcher.atccompat.StartingColony;

/** Autonomous Colonies only looked for its first colony's place in chunks that are never loaded. See StartingColony. */
@Mixin(targets = "com.shadow.autonomouscolonies.AutonomousColonySpawner", remap = false)
public class ColonySpawnerMixin {
    @Unique
    private static ServerPlayer atccompat$player;

    @Shadow
    private static void trySpawnForPlayer(ServerPlayer player) {
        throw new AssertionError();
    }

    @WrapMethod(method = "trySpawnForPlayer")
    private static void atccompat$rememberPlayer(ServerPlayer player, Operation<Void> original) {
        atccompat$player = player;
        try {
            original.call(player);
        } finally {
            atccompat$player = null;
        }
    }

    @WrapMethod(method = "findCandidate")
    private static BlockPos atccompat$loadSpots(ServerLevel level, BlockPos origin, Random random, Operation<BlockPos> original) {
        return StartingColony.find(level, atccompat$player, origin, random, (from, draw) -> original.call(level, from, draw));
    }

    @Redirect(method = "findCandidate", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/server/level/ServerLevel;hasChunkAt(Lnet/minecraft/core/BlockPos;)Z"))
    private static boolean atccompat$canRead(ServerLevel level, BlockPos pos) {
        return StartingColony.canRead(level, pos);
    }

    @Inject(method = "onServerTick", at = @At("HEAD"))
    private static void atccompat$searchAgain(ServerTickEvent.Post event, CallbackInfo ci) {
        StartingColony.tick(event.getServer(), player -> trySpawnForPlayer(player));
    }
}
