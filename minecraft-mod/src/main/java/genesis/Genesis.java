package genesis;

import net.fabricmc.api.ClientModInitializer;
import net.minecraft.client.MinecraftClient;
import java.net.*;
import java.io.IOException;
import java.nio.file.Files;
import java.security.SecureRandom;
import java.util.concurrent.CompletableFuture;

public final class Genesis implements ClientModInitializer {
    public void onInitializeClient() {
        MinecraftClient client = MinecraftClient.getInstance();
        var driver = new Driver(client);
        Driver.instance = driver;
        byte[] token = new byte[32];
        new SecureRandom().nextBytes(token);
        Bridge bridge = new Bridge(() -> CompletableFuture.supplyAsync(driver::snapshot, client),
                driver, token);
        Thread.ofPlatform().daemon().name("genesis-local").start(() -> {
            int port = Integer.getInteger("genesis.port", 47321);
            try (var listener = new ServerSocket(port, 1, InetAddress.getByName("127.0.0.1"))) {
                Files.write(client.runDirectory.toPath().resolve("genesis.token"), token);
                bridge.serve(listener);
            } catch (IOException e) {
                System.err.println("Genesis 서버 시작 실패 " + e);
            }
        });
    }
}
