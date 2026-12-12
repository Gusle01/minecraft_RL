import genesis.Bridge;
import java.net.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class Fixture {
    public static void main(String[] args) throws Exception {
        try (var listener = new ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))) {
            System.out.println(listener.getLocalPort());
            var count = new AtomicInteger();
            new Bridge(() -> CompletableFuture.completedFuture(count.getAndIncrement() == 0
                ? null : new Bridge.Snapshot(712, 17.5f, 8, false, -12, 64, 90))).serve(listener);
        }
    }
}
