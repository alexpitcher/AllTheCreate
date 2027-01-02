package uk.alexpitcher.atccompat.mixin;

import net.minecraft.client.Minecraft;
import net.minecraft.resources.ResourceLocation;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** NTGL's old grenade still asks GeckoLib for missing old-named resources.
 * Reuse the installed grenade assets only when the requested resource is absent.
 */
@Pseudo
@Mixin(targets = "com.nukateam.ntgl.client.model.gun.GeoWeaponModel", remap = false)
public class NtglGrenadeModelMixin {
    @Inject(method = {
            "getModelResource(Lcom/nukateam/ntgl/client/animators/WeaponAnimator;)Lnet/minecraft/resources/ResourceLocation;",
            "getAnimationResource(Lcom/nukateam/ntgl/client/animators/WeaponAnimator;)Lnet/minecraft/resources/ResourceLocation;",
            "getTextureResource(Lcom/nukateam/ntgl/client/animators/WeaponAnimator;)Lnet/minecraft/resources/ResourceLocation;"
    }, at = @At("RETURN"), cancellable = true, require = 3)
    private void atccompat$useExistingGrenade(CallbackInfoReturnable<ResourceLocation> cir) {
        ResourceLocation original = cir.getReturnValue();
        if (original == null || !original.getNamespace().equals("ntgl")) return;
        String replacement = switch (original.getPath()) {
            case "geo/weapons/grenade_old.geo.json" -> "geo/weapons/grenade.geo.json";
            case "animations/weapons/grenade_old.animation.json" -> "animations/weapons/grenade.animation.json";
            case "textures/weapons/grenade_old/grenade_old.png" -> "textures/weapons/grenade/grenade.png";
            default -> null;
        };
        if (replacement == null) return;
        var resources = Minecraft.getInstance().getResourceManager();
        var fallback = ResourceLocation.fromNamespaceAndPath("ntgl", replacement);
        if (resources.getResource(original).isEmpty() && resources.getResource(fallback).isPresent()) {
            cir.setReturnValue(fallback);
        }
    }
}
