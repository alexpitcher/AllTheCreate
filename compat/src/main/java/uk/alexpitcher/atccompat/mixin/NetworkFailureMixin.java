package uk.alexpitcher.atccompat.mixin;

import java.util.Map;

import com.mojang.logging.LogUtils;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.network.payload.ModdedNetworkSetupFailedPayload;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * When a client and server disagree about a mod's network channels, NeoForge refuses the player with only
 * "Incompatible client!" in the logs. Name the channels, so that the mod at fault can be found.
 */
@Mixin(ModdedNetworkSetupFailedPayload.class)
public class NetworkFailureMixin {
    @Inject(method = "<init>", at = @At("RETURN"))
    private void atccompat$nameChannels(Map<ResourceLocation, Component> failureReasons, CallbackInfo callback) {
        failureReasons.forEach((channel, reason) ->
                LogUtils.getLogger().error("ATC compat: channel {} refused: {}", channel, reason.getString()));
    }
}
