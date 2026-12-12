package genesis;

import java.io.*;
import java.net.*;
import java.util.concurrent.*;
import java.util.function.Supplier;

public final class Bridge {
    public record Snapshot(long tick, float health, int hunger, boolean dead,
                           double x, double y, double z) {}
    private static final int MAGIC = 0x47454e31;
    private final Supplier<CompletableFuture<Snapshot>> source;

    public Bridge(Supplier<CompletableFuture<Snapshot>> source) {
        this.source = source;
    }

    public void serve(ServerSocket listener) throws IOException {
        while (!listener.isClosed()) {
            try (Socket socket = listener.accept()) {
                socket.setSoTimeout(5000);
                socket.setTcpNoDelay(true);
                var in = new DataInputStream(socket.getInputStream());
                var out = new DataOutputStream(new BufferedOutputStream(socket.getOutputStream()));
                long previous = -1;
                while (in.readInt() == MAGIC && in.readUnsignedByte() == 1
                        && in.readUnsignedByte() == 1 && in.readUnsignedShort() == 0) {
                    long step = in.readLong();
                    if (step <= previous) break;
                    previous = step;
                    Snapshot state = source.get().get(2, TimeUnit.SECONDS);
                    out.writeInt(MAGIC);
                    out.writeByte(1);
                    out.writeByte(state == null ? 3 : 2);
                    out.writeShort(state == null ? 0 : 41);
                    out.writeLong(step);
                    if (state != null) {
                        out.writeLong(state.tick());
                        out.writeFloat(state.health());
                        out.writeInt(state.hunger());
                        out.writeBoolean(state.dead());
                        out.writeDouble(state.x());
                        out.writeDouble(state.y());
                        out.writeDouble(state.z());
                    }
                    out.flush();
                }
            } catch (EOFException | SocketTimeoutException ignored) {
                // 연결 종료 또는 유휴 시간 초과 후 다음 클라이언트를 기다린다.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            } catch (ExecutionException | TimeoutException | IOException e) {
                System.err.println("Genesis 통신 오류 " + e);
            }
        }
    }
}
