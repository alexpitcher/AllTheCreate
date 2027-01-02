package uk.alexpitcher.atccompat;

import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.loading.FMLEnvironment;
import net.neoforged.neoforge.registries.DeferredRegister;
import net.neoforged.neoforge.common.NeoForge;

@Mod("atccompat")
public class AtcCompat {
    public AtcCompat(IEventBus bus) {
        bus.addListener(ColonyShopChannel::register);
        bus.addListener(FixPacks::add);
        Freezes.register();
        if (PhaseBProbe.active()) {
            if (FMLEnvironment.dist.isClient()) PhaseBClientProbe.clientRegister();
            else PhaseBProbe.serverRegister();
        }
        if (FMLEnvironment.dist.isClient() && ModList.get().isLoaded("createrailwaysnavigator")) {
            bus.addListener(NavigatorKeys::register);
        }
        if (Boolean.getBoolean("atccompat.firstJoinProbe")) {
            NeoForge.EVENT_BUS.addListener(FirstJoinProbe::register);
        }
        if (ModList.get().isLoaded("createbionics")) {
            // Create Bionics 2.5.3 lists replete_item in Create's upright_on_belt tag, but its item is called
            // replete_body_item. One unknown id empties the whole tag, so Create would lay bottles flat on belts.
            DeferredRegister<?> items = DeferredRegister.create(Registries.ITEM, "createbionics");
            items.addAlias(ResourceLocation.parse("createbionics:replete_item"), ResourceLocation.parse("createbionics:replete_body_item"));
            items.register(bus);
        }
    }
}
