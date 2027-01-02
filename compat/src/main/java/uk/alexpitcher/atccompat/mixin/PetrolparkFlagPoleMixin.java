package uk.alexpitcher.atccompat.mixin;

import java.lang.reflect.Field;
import java.util.List;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Pseudo;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Petrolpark 1.5.14 sets FlaggableSmartBlockEntity.flagPole after Create's constructor has already asked for it, so
 * Create is handed nothing and placing a Redstone Programmer throws. The behaviour is made when first asked for, and
 * the same one is kept once the constructor has run.
 */
@Pseudo
@Mixin(targets = "petrolpark.mc.library.core.flags.FlaggableSmartBlockEntity", remap = false)
public class PetrolparkFlagPoleMixin {
    @Unique
    private Object atccompat$flagPole; // No initialiser: it would run after the superclass asks for the behaviour.

    @Inject(method = "addBehaviours", at = @At("HEAD"), remap = false)
    private void atccompat$makeFlagPole(List<?> behaviours, CallbackInfo ci) throws ReflectiveOperationException {
        Field field = atccompat$field();
        if (field.get(this) != null) return;
        for (var constructor : field.getType().getConstructors()) {
            if (constructor.getParameterCount() == 1 && constructor.getParameterTypes()[0].isInstance(this)) {
                atccompat$flagPole = constructor.newInstance(this);
                field.set(this, atccompat$flagPole);
                return;
            }
        }
    }

    @Inject(method = "<init>", at = @At("TAIL"), remap = false)
    private void atccompat$keepFlagPole(CallbackInfo ci) throws ReflectiveOperationException {
        if (atccompat$flagPole != null) atccompat$field().set(this, atccompat$flagPole);
    }

    @Unique
    private Field atccompat$field() throws NoSuchFieldException {
        Class<?> type = getClass();
        while (!type.getName().equals("petrolpark.mc.library.core.flags.FlaggableSmartBlockEntity")) {
            type = type.getSuperclass();
        }
        Field field = type.getDeclaredField("flagPole");
        field.setAccessible(true);
        return field;
    }
}
