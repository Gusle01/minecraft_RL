package genesis;

import java.io.*;
import java.net.*;
import java.util.concurrent.*;
import java.util.function.Supplier;
import java.security.MessageDigest;

public final class Bridge {
    public record Snapshot(long tick, float health, int hunger, boolean dead,
                           double x, double y, double z) {}
    private static final int MAGIC = 0x47454e31;
    private final Supplier<CompletableFuture<Snapshot>> source;
    public record Action(int buttons, int yaw, int pitch, int ticks, int posture, int command,
                         int operation, boolean catalog) {}
    public record Body(float health, float food, float air, float hurt, float grounded, float speed) {}
    public record Frame(Snapshot state, byte[] rgb, byte[] preview, Body body, byte[] events,
                        byte[] knowledge) {}
    public interface Controller {
        CompletableFuture<Frame> submit(Action action);
        void release();
    }
    private final Controller controller;
    private final byte[] token;

    public Bridge(Supplier<CompletableFuture<Snapshot>> source) {
        this(source, null, null);
    }

    public Bridge(Supplier<CompletableFuture<Snapshot>> source, Controller controller, byte[] token) {
        this.source = source;
        this.controller = controller;
        this.token = token;
    }

    public void serve(ServerSocket listener) throws IOException {
        while (!listener.isClosed()) {
            try (Socket socket = listener.accept()) {
                socket.setSoTimeout(5000);
                socket.setTcpNoDelay(true);
                var in = new DataInputStream(socket.getInputStream());
                var out = new DataOutputStream(new BufferedOutputStream(socket.getOutputStream()));
                long previous = -1;
                boolean catalogSent = false;
                while (in.readInt() == MAGIC && in.readUnsignedByte() == 1) {
                    int kind = in.readUnsignedByte();
                    int size = in.readUnsignedShort();
                    long step = in.readLong();
                    if (step <= previous) break;
                    previous = step;
                    Snapshot state;
                    byte[] rgb = null;
                    byte[] preview = null;
                    Body body = null;
                    byte[] events = null;
                    byte[] knowledge = null;
                    if (kind == 1 && size == 0) {
                        state = source.get().get(2, TimeUnit.SECONDS);
                    } else if (controller != null && (((kind == 4 || kind == 6) && size == 36)
                            || ((kind == 8 || kind == 10) && size == 38)
                            || (kind == 12 && size == 40))) {
                        if (!MessageDigest.isEqual(token, in.readNBytes(32))) break;
                        var action = new Action(in.readUnsignedByte(), in.readByte(),
                                in.readByte(), in.readUnsignedByte(),
                                kind >= 8 ? in.readUnsignedByte() : 0,
                                kind >= 8 ? in.readUnsignedByte() : 0,
                                kind == 12 ? in.readUnsignedShort() : -1, !catalogSent);
                        if (action.buttons() > 127 || Math.abs(action.yaw()) > 30
                                || Math.abs(action.pitch()) > 30 || action.ticks() < 1
                                || action.ticks() > 8 || action.posture() > 2 || action.command() > 11) break;
                        Frame frame = controller.submit(action).get(3, TimeUnit.SECONDS);
                        state = frame == null ? null : frame.state();
                        if (frame != null) rgb = frame.rgb();
                        if (frame != null && kind >= 6) preview = frame.preview();
                        if (frame != null && kind >= 8) body = frame.body();
                        if (frame != null && kind >= 10) events = frame.events();
                        if (frame != null && kind == 12) knowledge = frame.knowledge();
                    } else break;
                    out.writeInt(MAGIC);
                    out.writeByte(1);
                    out.writeByte(state == null ? 3 : kind == 12 ? 13 : kind == 10 ? 11 : rgb == null ? 2 : body != null ? 9 : preview == null ? 5 : 7);
                    out.writeShort(state == null ? 0 : 41 + (rgb == null ? 0 : rgb.length)
                            + (preview == null ? 0 : preview.length) + (body == null ? 0 : 24)
                            + (events == null ? 0 : events.length));
                    out.writeLong(step);
                    if (state != null) {
                        out.writeLong(state.tick());
                        out.writeFloat(state.health());
                        out.writeInt(state.hunger());
                        out.writeBoolean(state.dead());
                        out.writeDouble(state.x());
                        out.writeDouble(state.y());
                        out.writeDouble(state.z());
                        if (rgb != null) out.write(rgb);
                        if (preview != null) out.write(preview);
                        if (body != null) {
                            out.writeFloat(body.health());
                            out.writeFloat(body.food());
                            out.writeFloat(body.air());
                            out.writeFloat(body.hurt());
                            out.writeFloat(body.grounded());
                            out.writeFloat(body.speed());
                        }
                        if (events != null) out.write(events);
                        if (knowledge != null) {
                            if (knowledge.length > 4194304) throw new IOException("제작 정보 크기 초과");
                            out.writeInt(knowledge.length);
                            out.write(knowledge);
                            catalogSent = true;
                        }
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
            } finally {
                if (controller != null) controller.release();
            }
        }
    }
}
