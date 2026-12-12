package genesis;

import com.google.gson.Gson;
import java.nio.charset.StandardCharsets;
import java.util.*;
import net.minecraft.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.client.MinecraftClient;
import net.minecraft.component.DataComponentTypes;
import net.minecraft.item.*;
import net.minecraft.recipe.*;
import net.minecraft.registry.Registries;
import net.minecraft.registry.tag.ItemTags;
import net.minecraft.screen.*;
import net.minecraft.screen.slot.SlotActionType;
import net.minecraft.util.hit.BlockHitResult;
import net.minecraft.util.hit.HitResult;
import net.minecraft.util.math.Vec3d;
import net.minecraft.util.math.BlockPos;
import net.minecraft.world.RaycastContext;
import net.minecraft.registry.tag.FluidTags;
import net.minecraft.entity.passive.AnimalEntity;
import net.minecraft.entity.mob.HostileEntity;

final class Knowledge {
    private static final Gson JSON = new Gson();
    private final MinecraftClient client;
    private final List<RecipeEntry<CraftingRecipe>> recipes = new ArrayList<>();
    private final List<Object> catalog = new ArrayList<>();
    private final Map<Item,Integer> fuel = AbstractFurnaceBlockEntity.createFuelTimeMap();
    private final List<Integer> available = new ArrayList<>();
    private final List<Integer> ready = new ArrayList<>();
    private int lastHash;
    private long nextRefresh;
    private int pending = -1;
    private ScreenHandler handler;
    private String result = "";

    Knowledge(MinecraftClient client) {
        this.client = client;
        var entries = new ArrayList<>(client.world.getRecipeManager().listAllOfType(RecipeType.CRAFTING));
        entries.sort(Comparator.comparing(e -> e.id().toString()));
        for (var entry : entries) {
            var recipe = entry.value();
            var output = recipe.getResult(client.world.getRegistryManager());
            if (recipe.isIgnoredInRecipeBook() || output.isEmpty() || recipe.getIngredients().isEmpty()) continue;
            var ingredients = new ArrayList<List<String>>();
            for (var ingredient : recipe.getIngredients()) {
                ingredients.add(Arrays.stream(ingredient.getMatchingStacks()).map(Knowledge::id).toList());
            }
            int width = recipe instanceof ShapedRecipe shaped ? shaped.getWidth() : 0;
            recipes.add(entry);
            catalog.add(Map.of("id",entry.id().toString(), "out", item(output), "width",width,
                    "table",!recipe.fits(2,2), "ingredients",ingredients));
        }
    }

    private static String id(ItemStack stack) {
        return Registries.ITEM.getId(stack.getItem()).toString();
    }

    private static String tool(ItemStack s) {
        if (s.isIn(ItemTags.PICKAXES)) return "pickaxe";
        if (s.isIn(ItemTags.AXES)) return "axe";
        if (s.isIn(ItemTags.SHOVELS)) return "shovel";
        if (s.isIn(ItemTags.HOES)) return "hoe";
        if (s.getItem() instanceof ShearsItem) return "shears";
        return s.contains(DataComponentTypes.TOOL) ? "other" : "";
    }

    private Map<String,Object> item(ItemStack s) {
        var food = s.get(DataComponentTypes.FOOD);
        var block = s.getItem() instanceof BlockItem b ? b.getBlock() : null;
        return Map.of("id", id(s), "count",s.getCount(), "food",food == null ? 0 : food.nutrition(),
                "tool",tool(s), "remaining",Math.max(0,s.getMaxDamage()-s.getDamage()),
                "max",s.getMaxDamage(), "place",block != null, "fuel",fuel.getOrDefault(s.getItem(),0),
                "hardness",block == null ? 0f : block.getHardness());
    }

    private AbstractRecipeScreenHandler<?,?> grid() {
        var h = client.player.currentScreenHandler;
        if (h instanceof PlayerScreenHandler || h instanceof CraftingScreenHandler)
            return (AbstractRecipeScreenHandler<?,?>)h;
        return null;
    }

    private boolean clearGrid() {
        var h = grid();
        if (h == null || !h.getCursorStack().isEmpty()) return false;
        for (int i=0; i<=h.getCraftingWidth()*h.getCraftingHeight(); i++)
            if (h.getSlot(i).hasStack()) return false;
        return true;
    }

    private boolean room(ItemStack output) {
        for (var stack : client.player.getInventory().main)
            if (stack.isEmpty() || (ItemStack.areItemsAndComponentsEqual(stack, output)
                    && stack.getCount()+output.getCount() <= stack.getMaxCount())) return true;
        return false;
    }

    private boolean permitted(RecipeEntry<CraftingRecipe> e) {
        var h = grid();
        return h != null && e.value().fits(h.getCraftingWidth(),h.getCraftingHeight())
                && client.player.getRecipeBook().contains(e)
                && room(e.value().getResult(client.world.getRegistryManager()));
    }

    private RecipeMatcher materials() {
        var matcher = new RecipeMatcher();
        client.player.getInventory().populateRecipeFinder(matcher);
        return matcher;
    }

    void begin(int op) {
        pending = -1;
        result = "";
        if (op <= 2) return;
        var p = client.player;
        var h = grid();
        result = "rejected";
        if (h == null || !h.getCursorStack().isEmpty() || client.interactionManager == null) return;
        if (op < 39) {
            int index = op-3;
            if (p.getInventory().main.get(index).isEmpty()) return;
            if (index < 9) p.getInventory().selectedSlot = index;
            else {
                var slot = h.getSlotIndex(p.getInventory(), index);
                if (slot.isEmpty()) return;
                client.interactionManager.clickSlot(h.syncId, slot.getAsInt(),
                        p.getInventory().selectedSlot, SlotActionType.SWAP, p);
            }
            result = "equipped";
            return;
        }
        int index = op-39;
        if (index >= recipes.size() || !ready.contains(index) || !clearGrid()) return;
        var entry = recipes.get(index);
        if (!permitted(entry) || !materials().match(entry.value(), null)) return;
        handler = h;
        pending = index;
        result = "requested";
        client.interactionManager.clickRecipe(h.syncId, entry, false);
    }

    void collect() {
        if (pending < 0 || handler != grid() || client.interactionManager == null) return;
        var entry = recipes.get(pending);
        var output = handler.getSlot(0).getStack();
        if (output.isEmpty() || !handler.getCursorStack().isEmpty()
                || !ItemStack.areItemsAndComponentsEqual(output,
                    entry.value().getResult(client.world.getRegistryManager())) || !room(output)) return;
        pending = -1;
        client.interactionManager.clickSlot(handler.syncId, 0, 0, SlotActionType.QUICK_MOVE, client.player);
        result = "collected";
    }

    private String block(BlockPos pos) {
        var state = client.world.getBlockState(pos);
        if (state.getFluidState().isIn(FluidTags.LAVA)) return "lava";
        if (state.getFluidState().isIn(FluidTags.WATER)) return "water";
        return Registries.BLOCK.getId(state.getBlock()).getPath();
    }

    private Map<String,Object> scene() {
        var p = client.player;
        var w = client.world;
        var eye = p.getEyePos();
        var sights = new ArrayList<Object>();
        for (int yaw : new int[]{0,-12,12,-24,24}) {
            for (int pitch : new int[]{0,-12,12}) {
                var end = eye.add(Vec3d.fromPolar(pitch, p.getYaw()+yaw).multiply(14));
                var hit = w.raycast(new RaycastContext(eye,end,RaycastContext.ShapeType.OUTLINE,
                        RaycastContext.FluidHandling.ANY,p));
                if (hit.getType() == HitResult.Type.BLOCK)
                    sights.add(Map.of("id",block(hit.getBlockPos()), "yaw",yaw, "pitch",pitch,
                            "distance",eye.distanceTo(hit.getPos())));
            }
        }
        var ahead = BlockPos.ofFloored(p.getPos().add(Vec3d.fromPolar(0,p.getYaw()).multiply(1.1)));
        boolean drop = true;
        for (int i=1; i<=4; i++) {
            var pos = ahead.down(i);
            if (!w.getBlockState(pos).getCollisionShape(w,pos).isEmpty()) drop = false;
        }
        var mobs = new ArrayList<String>();
        for (var e : w.getOtherEntities(p,p.getBoundingBox().expand(12))) {
            if (!(e instanceof AnimalEntity || e instanceof HostileEntity)
                    || p.squaredDistanceTo(e)>144 || !p.canSee(e)
                    || p.getRotationVec(1).dotProduct(e.getPos().subtract(p.getPos()).normalize()) < .65) continue;
            mobs.add((e instanceof HostileEntity ? "hostile/" : "animal/")
                    + Registries.ENTITY_TYPE.getId(e.getType()).getPath());
        }
        var view = new LinkedHashMap<String,Object>();
        view.put("mobs",mobs);
        view.put("sights",sights);
        view.put("pitch",p.getPitch());
        view.put("ahead",block(ahead));
        view.put("floor",block(ahead.down()));
        view.put("drop",drop);
        view.put("wall",!w.getBlockState(ahead).getCollisionShape(w,ahead).isEmpty());
        view.put("headroom",w.getBlockState(ahead.up()).getCollisionShape(w,ahead.up()).isEmpty()
                && w.getBlockState(ahead.up(2)).getCollisionShape(w,ahead.up(2)).isEmpty());
        view.put("light",w.getLightLevel(p.getBlockPos()));
        view.put("burning",p.isOnFire());
        view.put("water",p.isSubmergedInWater());
        view.put("entity",client.targetedEntity != null);
        return view;
    }

    byte[] snapshot(boolean first) {
        var p = client.player;
        var inv = p.getInventory();
        var h = grid();
        var data = new LinkedHashMap<String,Object>();
        if (first) data.put("catalog", catalog);
        var inventory = new LinkedHashMap<Integer,Object>();
        for (int i=0; i<inv.main.size(); i++) {
            var stack = inv.main.get(i);
            if (!stack.isEmpty()) inventory.put(i, item(stack));
        }
        int size = h == null ? 0 : h.getCraftingWidth();
        boolean empty = clearGrid();
        int hash = Objects.hash(inventory, size, empty);
        if (first || hash != lastHash || p.age >= nextRefresh) {
            available.clear();
            ready.clear();
            var matcher = materials();
            for (int i=0; i<recipes.size(); i++) {
                var entry = recipes.get(i);
                if (!matcher.match(entry.value(), null)) continue;
                available.add(i);
                if (empty && permitted(entry)) ready.add(i);
            }
            lastHash = hash;
            nextRefresh = p.age+20L;
        }
        data.put("inventory", inventory);
        data.put("held", inv.selectedSlot);
        data.put("grid", size);
        data.put("clear", empty);
        data.put("materials", available);
        data.put("ready", ready);
        data.put("result", result);
        data.put("scene",scene());
        if (client.crosshairTarget instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK) {
            var state = client.world.getBlockState(hit.getBlockPos());
            data.put("target", Map.of("id",block(hit.getBlockPos()),"hardness",state.getHardness(client.world,hit.getBlockPos()),
                    "speed",p.getMainHandStack().getMiningSpeedMultiplier(state),
                    "suitable",p.canHarvest(state)));
        }
        return JSON.toJson(data).getBytes(StandardCharsets.UTF_8);
    }
}
