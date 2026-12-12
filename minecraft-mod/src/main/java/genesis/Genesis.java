package genesis;

import net.fabricmc.api.ClientModInitializer;
import net.minecraft.client.MinecraftClient;
import java.net.*;
import java.io.IOException;
import java.util.concurrent.CompletableFuture;

public final class Genesis implements ClientModInitializer {
    public void onInitializeClient() {
        MinecraftClient client = MinecraftClient.getInstance();
        Bridge bridge = new Bridge(() -> CompletableFuture.supplyAsync(() -> {
            var player = client.player;
            if (!client.isInSingleplayer() || client.world == null || player == null) return null;
            return new Bridge.Snapshot(client.world.getTime(), player.getHealth(),
                    player.getHungerManager().getFoodLevel(), player.isDead(),
                    player.getX(), player.getY(), player.getZ());
        }, client));
        Thread.ofPlatform().daemon().name("genesis-local").start(() -> {
            int port = Integer.getInteger("genesis.port", 47321);
            try (var listener = new ServerSocket(port, 1, InetAddress.getByName("127.0.0.1"))) {
                bridge.serve(listener);
            } catch (IOException e) {
                System.err.println("Genesis 서버 시작 실패 " + e);
            }
        });
    }
}
