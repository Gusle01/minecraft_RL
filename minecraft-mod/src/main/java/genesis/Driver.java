package genesis;

import java.util.concurrent.CompletableFuture;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.screen.DeathScreen;
import net.minecraft.client.gui.screen.ingame.InventoryScreen;
import net.minecraft.client.gui.screen.ingame.CraftingScreen;
import net.minecraft.client.gui.screen.ingame.HandledScreen;
import net.minecraft.client.gui.DrawContext;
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
    private boolean firstActionTick;
    private boolean held;
    private boolean applied;
    private long deadline;
    private boolean respawning;
    private HandledScreen<?> inventory;
    private int cursorX, cursorY;
    private Knowledge knowledge;
    private ClientWorld knowledgeWorld;
    private boolean sendCatalog;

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
            firstActionTick = true;
            var heldStack = client.player.getMainHandStack();
            if (next.operation() == 2 && heldStack.contains(net.minecraft.component.DataComponentTypes.FOOD))
                remaining = Math.min(40, heldStack.getMaxUseTime(client.player) + 1);
            world = client.world;
        });
        return result;
    }

    public void release() {
        client.execute(() -> finish(null));
    }

    private void keys(int mask) {
        keys(mask, 0);
    }

    private void keys(int mask, int posture) {
        var o = client.options;
        KeyBinding[] keys = {o.forwardKey, o.leftKey, o.backKey, o.rightKey,
                o.jumpKey, o.attackKey, o.useKey};
        for (int i = 0; i < keys.length; i++) keys[i].setPressed((mask & (1 << i)) != 0);
        o.sprintKey.setPressed(posture == 1);
        o.sneakKey.setPressed(posture == 2);
        held = mask != 0 || posture != 0;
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
        if (client.currentScreen instanceof HandledScreen<?> table && inventory != table
                && (table instanceof CraftingScreen
                    || table.getScreenHandler() instanceof net.minecraft.screen.AbstractFurnaceScreenHandler
                    || table.getScreenHandler() instanceof net.minecraft.screen.GenericContainerScreenHandler)) {
            inventory = table;
            cursorX = table.width / 2;
            cursorY = table.height / 2;
        }
        return local() && world == client.world && !client.isPaused() && client.getOverlay() == null
                && (client.currentScreen == null || client.currentScreen instanceof DeathScreen
                    || client.currentScreen == inventory);
    }

    public void cursor(DrawContext context) {
        if (inventory == null || client.currentScreen != inventory) return;
        context.fill(cursorX-4, cursorY-1, cursorX+5, cursorY+2, 0xff00ffad);
        context.fill(cursorX-1, cursorY-4, cursorX+2, cursorY+5, 0xff00ffad);
    }

    private void controls() {
        var p = client.player;
        int cmd = action.command();
        if (cmd == 1) {
            if (client.currentScreen == null) {
                inventory = new InventoryScreen(p);
                client.setScreen(inventory);
                cursorX = inventory.width / 2;
                cursorY = inventory.height / 2;
            } else if (client.currentScreen == inventory) {
                p.closeHandledScreen();
                inventory = null;
            }
            return;
        }
        if (client.currentScreen != null) {
            if (client.currentScreen != inventory) return;
            cursorX = MathHelper.clamp(cursorX + action.yaw(), 0, inventory.width - 1);
            cursorY = MathHelper.clamp(cursorY + action.pitch(), 0, inventory.height - 1);
            if ((action.buttons() & 96) != 0) {
                int button = (action.buttons() & 32) != 0 ? 0 : 1;
                inventory.mouseClicked(cursorX, cursorY, button);
                inventory.mouseReleased(cursorX, cursorY, button);
            }
            return;
        }
        if (cmd == 2) p.dropSelectedItem(false);
        if (cmd >= 3) p.getInventory().selectedSlot = cmd - 3;
        p.setYaw(p.getYaw() + action.yaw());
        p.setPitch(MathHelper.clamp(p.getPitch() + action.pitch(), -90f, 90f));
    }

    public void startTick() {
        applied = false;
        lab.open(client);
        if (inventory != null && client.currentScreen != inventory) inventory = null;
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
        if (action.operation() >= 0 && firstActionTick) {
            firstActionTick = false;
            if (knowledge == null || knowledgeWorld != world) {
                knowledge = new Knowledge(client);
                knowledgeWorld = world;
                sendCatalog = true;
            }
            knowledge.begin(action.operation());
        }
        if (action.operation() > 0) {
            if (action.operation() >= 39) knowledge.collect();
            if (action.operation() <= 2 && client.currentScreen == null) {
                var stack = p.getMainHandStack();
                if (action.operation() == 2 || stack.getItem() instanceof net.minecraft.item.BlockItem)
                    keys(64);
            }
        } else if (client.currentScreen == null && action.command() != 1) {
            if (remaining == action.ticks()) controls();
            keys(action.buttons(), action.posture());
        } else {
            if (remaining == action.ticks()) controls();
            if (held) keys(0);
        }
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
            var p = client.player;
            var body = new Bridge.Body(state.health() / Math.max(1f, p.getMaxHealth()),
                    state.hunger() / 20f, (float)p.getAir() / Math.max(1, p.getMaxAir()),
                    p.hurtTime > 0 ? 1f : 0f, p.isOnGround() ? 1f : 0f,
                    (float)(p.isOnGround() ? p.getVelocity().horizontalLength() : p.getVelocity().length()));
            byte[] details = null;
            if (action.operation() >= 0) {
                if (knowledge == null || knowledgeWorld != world) {
                    knowledge = new Knowledge(client);
                    knowledgeWorld = world;
                    sendCatalog = true;
                }
                details = knowledge.snapshot(action.catalog() || sendCatalog);
                sendCatalog = false;
            }
            finish(new Bridge.Frame(state, resize(full, 96, 96), resize(full, 144, 81), body,
                    GrowthEvents.drain(inventory != null && inventory == client.currentScreen,
                            client.world.isNight(),
                            p.getMainHandStack().contains(net.minecraft.component.DataComponentTypes.TOOL)), details));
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
