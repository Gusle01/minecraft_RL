import genesis.Bridge;
import java.net.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class Fixture {
    public static void main(String[] args) throws Exception {
        try (var listener = new ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))) {
            System.out.println(listener.getLocalPort());
            var count = new AtomicInteger();
            var state = new Bridge.Snapshot(712, 17.5f, 8, false, -12, 64, 90);
            var controller = new Bridge.Controller() {
                public CompletableFuture<Bridge.Frame> submit(Bridge.Action action) {
                    byte[] rgb = new byte[27648];
                    rgb[0] = (byte) action.buttons();
                    rgb[1] = (byte) action.yaw();
                    rgb[2] = (byte) action.pitch();
                    rgb[3] = (byte) action.ticks();
                    return CompletableFuture.completedFuture(new Bridge.Frame(state, rgb, new byte[144*81*3],
                            new Bridge.Body(.875f, .4f, 1f, 0f, 1f, .25f), new byte[2048], "{}".getBytes()));
                }
                public void release() {}
            };
            new Bridge(() -> CompletableFuture.completedFuture(count.getAndIncrement() == 0
                ? null : state), controller, new byte[32]).serve(listener);
        }
    }
}
