package genesis.mixin;

import genesis.Driver;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.ingame.InventoryScreen;
import net.minecraft.client.gui.screen.ingame.CraftingScreen;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin({InventoryScreen.class, CraftingScreen.class})
abstract class InventoryHooks {
    @Inject(method = "render", at = @At("RETURN"))
    private void genesisCursor(DrawContext context, int x, int y, float delta, CallbackInfo ci) {
        if (Driver.instance != null) Driver.instance.cursor(context);
    }
}
