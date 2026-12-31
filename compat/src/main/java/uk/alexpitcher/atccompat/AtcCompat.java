package uk.alexpitcher.atccompat;

import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;

@Mod("atccompat")
public class AtcCompat {
    public AtcCompat(IEventBus modBus) {
        modBus.addListener(ColonyShopChannel::register);
    }
}
