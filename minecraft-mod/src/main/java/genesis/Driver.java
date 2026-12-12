package genesis;

import java.util.concurrent.CompletableFuture;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.screen.DeathScreen;
import net.minecraft.client.option.KeyBinding;
import net.minecraft.client.texture.NativeImage;
import net.minecraft.client.util.ScreenshotRecorder;
import net.minecraft.client.world.ClientWorld;
import net.minecraft.util.math.MathHelper;

public final class Driver implements Bridge.Controller {
    public static Driver instance;
    private final MinecraftClient client;
    private final Lab lab = new Lab();
    private CompletableFuture<Bridge.Frame> pending;
    private Bridge.Action action;
    private ClientWorld world;
    private int remaining;
    private boolean held;
    private boolean applied;
    private long deadline;
    private boolean respawning;

    Driver(MinecraftClient client) {
        this.client = client;
    }

    private boolean local() {
        var server = client.getServer();
        return server != null && !server.isRemote() && client.isInSingleplayer()
                && client.world != null && client.player != null;
    }

    Bridge.Snapshot snapshot() {
        if (!local()) return null;
        var p = client.player;
        return new Bridge.Snapshot(client.world.getTime(), p.getHealth(),
                p.getHungerManager().getFoodLevel(), p.isDead(), p.getX(), p.getY(), p.getZ());
    }

    public CompletableFuture<Bridge.Frame> submit(Bridge.Action next) {
        var result = new CompletableFuture<Bridge.Frame>();
        long expires = System.nanoTime() + 2_500_000_000L;
        client.execute(() -> {
            if (!local() || pending != null || System.nanoTime() >= expires) {
                result.complete(null);
                return;
            }
            pending = result;
            deadline = expires;
            action = next;
            remaining = next.ticks();
            world = client.world;
        });
        return result;
    }

    public void release() {
        client.execute(() -> finish(null));
    }

    private void keys(int mask) {
        var o = client.options;
        KeyBinding[] keys = {o.forwardKey, o.leftKey, o.backKey, o.rightKey,
                o.jumpKey, o.attackKey, o.useKey};
        for (int i = 0; i < keys.length; i++) keys[i].setPressed((mask & (1 << i)) != 0);
        held = mask != 0;
    }

    private void finish(Bridge.Frame frame) {
        if (held) keys(0);
        var result = pending;
        pending = null;
        world = null;
        remaining = 0;
        if (result != null) result.complete(frame);
    }

    public boolean breaking() {
        return held && (action.buttons() & 32) != 0 && client.currentScreen == null;
    }

    private boolean available() {
        return local() && world == client.world && !client.isPaused() && client.getOverlay() == null
                && (client.currentScreen == null || client.currentScreen instanceof DeathScreen);
    }

    public void startTick() {
        applied = false;
        lab.open(client);
        if (respawning && (!local() || (!client.player.isDead() && client.currentScreen == null))) {
            respawning = false;
        }
        if (pending == null || remaining == 0) return;
        if (respawning && System.nanoTime() < deadline) return;
        if (!available() || System.nanoTime() >= deadline) {
            finish(null);
            return;
        }
        var p = client.player;
        if (p.isDead()) {
            remaining = 0;
            if (held) keys(0);
            return;
        }
        if (remaining == action.ticks()) {
            p.setYaw(p.getYaw() + action.yaw());
            p.setPitch(MathHelper.clamp(p.getPitch() + action.pitch(), -90f, 90f));
        }
        keys(action.buttons());
        applied = true;
    }

    public void endTick() {
        if (applied && pending != null && remaining > 0 && --remaining == 0 && held) keys(0);
    }

    public void rendered() {
        if (pending == null || remaining != 0) return;
        if (!available()) {
            finish(null);
            return;
        }
        try (var full = ScreenshotRecorder.takeScreenshot(client.getFramebuffer())) {
            var state = snapshot();
            if (state == null) {
                finish(null);
                return;
            }
            finish(new Bridge.Frame(state, resize(full, 96, 96), resize(full, 144, 81)));
            lab.checkRespawn(client);
            if (state.dead() && !client.world.getLevelProperties().isHardcore()) {
                respawning = true;
                client.player.requestRespawn();
                if (client.currentScreen instanceof DeathScreen) client.setScreen(null);
            }
        } catch (RuntimeException error) {
            finish(null);
            System.err.println("Genesis 화면 캡처 실패 " + error);
        }
    }

    private static byte[] resize(NativeImage full, int width, int height) {
        try (var small = new NativeImage(width, height, false)) {
            full.resizeSubRectTo(0, 0, full.getWidth(), full.getHeight(), small);
            byte[] pixels = new byte[width * height * 3];
            int i = 0;
            for (int y = 0; y < height; y++) {
                for (int x = 0; x < width; x++) {
                    int color = small.getColor(x, y);
                    pixels[i++] = (byte) color;
                    pixels[i++] = (byte) (color >>> 8);
                    pixels[i++] = (byte) (color >>> 16);
                }
            }
            return pixels;
        }
    }
}
