package genesis;

import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.screen.TitleScreen;
import net.minecraft.resource.DataConfiguration;
import net.minecraft.world.*;
import net.minecraft.world.gen.GeneratorOptions;
import net.minecraft.world.gen.WorldPresets;
import net.minecraft.world.level.LevelInfo;

final class Lab {
    private boolean pending = FabricLoader.getInstance().isDevelopmentEnvironment()
            && Boolean.getBoolean("genesis.lab");
    private String testWorld;
    private int checks;

    void checkRespawn(MinecraftClient client) {
        if (testWorld == null) return;
        var server = client.getServer();
        if (server == null || server.isRemote()
                || !testWorld.equals(server.getSaveProperties().getLevelName())) return;
        if (++checks == 3) {
            var id = client.player.getUuid();
            server.execute(() -> {
                var player = server.getPlayerManager().getPlayer(id);
                if (player != null && !server.isRemote()) player.kill();
            });
        }
        if (checks == 10) client.scheduleStop();
    }

    void open(MinecraftClient client) {
        if (!pending || !(client.currentScreen instanceof TitleScreen) || client.getOverlay() != null) return;
        pending = false;
        client.options.pauseOnLostFocus = false;
        String name = "Genesis-" + System.currentTimeMillis();
        if (Boolean.getBoolean("genesis.respawnTest")
                && client.runDirectory.toPath().toAbsolutePath().normalize().endsWith("respawn-test")) {
            testWorld = name;
        }
        var info = new LevelInfo(name, GameMode.SURVIVAL, false, Difficulty.NORMAL,
                false, new GameRules(), DataConfiguration.SAFE_MODE);
        client.createIntegratedServerLoader().createAndStart(name, info,
                GeneratorOptions.createRandom(), WorldPresets::createDemoOptions, client.currentScreen);
    }
}
