package genesis.mixin;

import genesis.GrowthEvents;
import net.minecraft.server.network.ServerPlayerEntity;
import net.minecraft.stat.Stat;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(ServerPlayerEntity.class)
abstract class GrowthHooks {
    @Inject(method = "increaseStat", at = @At("RETURN"))
    private void genesisStat(Stat<?> stat, int amount, CallbackInfo ci) {
        var player = (ServerPlayerEntity)(Object)this;
        if (amount > 0 && !player.server.isRemote() && player.server.isHost(player.getGameProfile()))
            GrowthEvents.record(stat);
    }
}
