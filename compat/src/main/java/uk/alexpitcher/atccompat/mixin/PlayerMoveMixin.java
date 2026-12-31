package uk.alexpitcher.atccompat.mixin;

import com.mojang.logging.LogUtils;
import net.minecraft.core.SectionPos;
import net.minecraft.network.Connection;
import net.minecraft.network.protocol.game.ClientboundMoveVehiclePacket;
import net.minecraft.network.protocol.game.ServerboundMovePlayerPacket;
import net.minecraft.network.protocol.game.ServerboundMoveVehiclePacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerCommonPacketListenerImpl;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import uk.alexpitcher.atccompat.LoadedChunks;

/**
 * A player who flies faster than the terrain is generated touches a chunk that is not finished. The server then
 * waits for it inside the player's movement, and the whole world stands still: 43 and 88 seconds in issue 134.
 * Instead, hold only that player back until the chunk is there.
 */
@Mixin(ServerGamePacketListenerImpl.class)
abstract class PlayerMoveMixin extends ServerCommonPacketListenerImpl {
    private PlayerMoveMixin(MinecraftServer server, Connection connection, CommonListenerCookie cookie) {
        super(server, connection, cookie);
    }

    @Shadow public ServerPlayer player;
    @Shadow private Vec3 awaitingPositionFromClient;
    @Shadow private int aboveGroundTickCount;
    @Shadow private int aboveGroundVehicleTickCount;

    @Shadow public abstract void teleport(double x, double y, double z, float yRot, float xRot);

    @Unique private long atccompat$reported;

    // After the thread check, because the method first runs on the network's thread.
    @Inject(method = "handleMovePlayer", cancellable = true, at = @At(value = "INVOKE", shift = At.Shift.AFTER,
            target = "Lnet/minecraft/network/protocol/PacketUtils;ensureRunningOnSameThread(Lnet/minecraft/network/protocol/Packet;Lnet/minecraft/network/PacketListener;Lnet/minecraft/server/level/ServerLevel;)V"))
    private void atccompat$waitForTerrain(ServerboundMovePlayerPacket packet, CallbackInfo ci) {
        // The game itself ignores movement while a teleport is unanswered, and a passenger moves with its vehicle.
        if (!packet.hasPosition() || awaitingPositionFromClient != null || player.isPassenger() || player.wonGame) {
            return;
        }
        double x = packet.getX(player.getX()), y = packet.getY(player.getY()), z = packet.getZ(player.getZ());
        if (!Double.isFinite(x) || !Double.isFinite(y) || !Double.isFinite(z)
                || player.position().distanceToSqr(x, y, z) > 10_000) {
            return; // The game's own checks refuse these.
        }
        if (!atccompat$isReady(player, x, z)) {
            aboveGroundTickCount = 0; // Being held in the air is not cheating, so don't kick for it.
            teleport(player.getX(), player.getY(), player.getZ(), packet.getYRot(player.getYRot()), packet.getXRot(player.getXRot()));
            ci.cancel();
        }
    }

    // Boats and aircraft are steered by the player's game in the same way.
    @Inject(method = "handleMoveVehicle", cancellable = true, at = @At(value = "INVOKE", shift = At.Shift.AFTER,
            target = "Lnet/minecraft/network/protocol/PacketUtils;ensureRunningOnSameThread(Lnet/minecraft/network/protocol/Packet;Lnet/minecraft/network/PacketListener;Lnet/minecraft/server/level/ServerLevel;)V"))
    private void atccompat$waitWithVehicle(ServerboundMoveVehiclePacket packet, CallbackInfo ci) {
        Entity vehicle = player.getRootVehicle();
        double x = packet.getX(), z = packet.getZ();
        if (vehicle == player || vehicle.getControllingPassenger() != player || !Double.isFinite(x) || !Double.isFinite(z)
                || vehicle.position().distanceToSqr(x, vehicle.getY(), z) > 10_000) {
            return;
        }
        if (!atccompat$isReady(vehicle, x, z)) {
            aboveGroundVehicleTickCount = 0;
            send(new ClientboundMoveVehiclePacket(vehicle));
            ci.cancel();
        }
    }

    @Unique
    private boolean atccompat$isReady(Entity entity, double x, double z) {
        // One block wider, because Lithium's collision check looks that far.
        AABB way = entity.getBoundingBox().expandTowards(x - entity.getX(), 0, z - entity.getZ()).inflate(1);
        for (int chunkX = SectionPos.blockToSectionCoord(way.minX); chunkX <= SectionPos.blockToSectionCoord(way.maxX); chunkX++) {
            for (int chunkZ = SectionPos.blockToSectionCoord(way.minZ); chunkZ <= SectionPos.blockToSectionCoord(way.maxZ); chunkZ++) {
                if (!LoadedChunks.isReady(entity.level(), chunkX, chunkZ)) {
                    long now = System.nanoTime() / 1_000_000_000;
                    if (atccompat$reported == 0 || now - atccompat$reported >= 60) {
                        atccompat$reported = now;
                        LogUtils.getLogger().info("ATC compat: holding {} back until the terrain ahead is generated",
                                entity == player ? "a player" : "a player's vehicle");
                    }
                    return false;
                }
            }
        }
        return true;
    }
}
