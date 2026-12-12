package genesis.mixin;

import genesis.Driver;
import net.minecraft.client.MinecraftClient;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.*;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(MinecraftClient.class)
abstract class ClientHooks {
    @Inject(method = "tick", at = @At("HEAD"))
    private void genesisStart(CallbackInfo ci) {
        if (Driver.instance != null) Driver.instance.startTick();
    }

    @ModifyArg(method = "handleInputEvents", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/client/MinecraftClient;handleBlockBreaking(Z)V"), index = 0)
    private boolean genesisBreak(boolean pressed) {
        return pressed || (Driver.instance != null && Driver.instance.breaking());
    }

    @Inject(method = "tick", at = @At("RETURN"))
    private void genesisEnd(CallbackInfo ci) {
        if (Driver.instance != null) Driver.instance.endTick();
    }

    @Inject(method = "render", at = @At("RETURN"))
    private void genesisFrame(boolean tick, CallbackInfo ci) {
        if (Driver.instance != null) Driver.instance.rendered();
    }
}
