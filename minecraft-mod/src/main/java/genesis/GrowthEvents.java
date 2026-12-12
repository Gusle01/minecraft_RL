package genesis;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashSet;
import net.minecraft.component.DataComponentTypes;
import net.minecraft.item.Item;
import net.minecraft.registry.Registries;
import net.minecraft.stat.Stat;
import net.minecraft.stat.Stats;

public final class GrowthEvents {
    private static final LinkedHashSet<String> pending = new LinkedHashSet<>();

    public static synchronized void record(Stat<?> stat) {
        if (pending.size() >= 128) return;
        if (stat.getType() == Stats.MINED) pending.add("mine");
        if (!(stat.getValue() instanceof Item item)) return;
        if (stat.getType() == Stats.PICKED_UP) pending.add("get " + Registries.ITEM.getId(item));
        if (stat.getType() == Stats.CRAFTED) pending.add("craft " + Registries.ITEM.getId(item));
        if (stat.getType() == Stats.USED && item.getComponents().contains(DataComponentTypes.FOOD))
            pending.add("eat");
    }

    public static synchronized byte[] drain(boolean gui, boolean night, boolean tool) {
        byte[] result = new byte[2048];
        result[0] = (byte)((gui ? 1 : 0) | (night ? 2 : 0) | (tool ? 4 : 0));
        int offset = 1;
        var iterator = pending.iterator();
        while (iterator.hasNext()) {
            byte[] line = (iterator.next() + "\n").getBytes(StandardCharsets.UTF_8);
            if (line.length > 2047) { iterator.remove(); continue; }
            if (offset + line.length > result.length) break;
            System.arraycopy(line, 0, result, offset, line.length);
            offset += line.length;
            iterator.remove();
        }
        return result;
    }
}
